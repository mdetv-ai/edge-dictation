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
        s.e.append(f'<text x="{x:.1f}" y="{y:.1f}" class="{c}" font-size="{s.f(mm):.1f}" text-anchor="{a}" stroke="var(--card)" stroke-width="{s.f(0.3):.1f}" stroke-linejoin="round" paint-order="stroke"{r}>{str(txt).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")}</text>')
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


def vrail(c, base, zf):
    """V rail outline, apex up, square-cut toes standing on the inner toe corners.  zf(h) maps a height above
    the plate (mm) to drawing units; c is the rail line."""
    h, o, i_ = Z_V - Z_PLT, V_TOE_OUT, V_TOE_IN
    return [(c - o, zf(h - o)), (c, zf(h)), (c + o, zf(h - o)), (c + i_, zf(0)), (c, zf(h - 6 * 2 ** 0.5)), (c - i_, zf(0))]


def _studs():
    """(x, y) of every purlin stud, read from the parts database."""
    return [(p["c"][0][1], p["c"][0][2]) for p in _DB.parts if _DB.types[p["t"]]["key"] == "stud"]


def _pan_pieces():
    out, a = [], PANX0
    while True:
        b = min(a + PAN_L, PANX1)
        out.append((a, b))
        if b >= PANX1:
            return out
        a = b - PAN_LAP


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
    for p in _DB.parts:                       # steel packs (F7): under the beams at every PFC and under each PFC at every stud line
        if _DB.types[p["t"]]["key"] == "shim":
            b = p["b"][0]
            d.rect(b[0], -b[2], b[1], -b[3], "o n")
    for x, y in _studs():
        d.circ(x, -y, 14, "rail")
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
    d.lead(PFCX[4] + 40, -(web_in - 60), PFCX[4] + 300, -1500, f"End cleat inside the channel: 150 x 90 x 8 angle, {CLEAT['L']} long,|slid in after the bare PFC is down. 2 x M12 to the PFC web,|2 x M12 to the beam web", 2.2)
    d.lead(PFCX[12] + 32.5, -238, PFCX[12] + 300, -760, f"Purlin studs (red dots, {len(_studs())} off): M12 x 35 class 4.6 PLAIN,|low-carbon (certificate), welded under the PFC top flange in the shop.|Rail purlin lines y = +/-238 and +/-1238 on C1-C21;|wall purlin lines y = +/-1912 on C2-C21", 2.2)
    xm, tip, s = _anchor_tabs()[3]
    d.lead(xm, -(tip - s * 40), 6300, -EDGE - d.f(4.4), "Anchor tab 100 x 80 x 10 butt welded to the beam's inner flange tip, on a slotted pack:|7 per beam, M12 chemical anchor through the 16 hole", 2.2)
    d.lead(9000, BEAM_C, 8200, 1700, "125 x 125 I-beam (existing) on steel packs at every PFC", 2.2, "end")
    npk = sum(1 for p in _DB.parts if _DB.types[p["t"]]["key"] in ("shim", "apack"))
    d.lead(PFCX[12] + 32.5, -sum(BEAM_PACK_Y) / 2, 6400, -1800, "Steel packs 75 x 75 (squares): under each beam at every PFC, outer edge 5 past the|"
           f"flange tip and tacked there; under each PFC at every stud line. Take levels at all|{npk} pack spots (with the anchor packs) before the beams go down (note 4)", 2.2)
    return d.svg((X0 - d.f(16), -EDGE - d.f(16), (X1 - X0) + d.f(34), 2 * EDGE + d.f(26)), "Base frame plan")


def plan_sheet():
    d = D(40)
    plan_base(d, False)
    for j, (ya, yb) in enumerate(SHEET_ROWS):
        d.rect(SHEET_FILL[0], -ya, SHEET_FILL[1], -yb, "pur")
        for (xa, xe) in SHEET_COLS:
            d.rect(xa, -ya, xe, -yb, "galv")
    for x, dd in zip(PFCX, PFC_DIR):
        d.line(x + dd * 32.5, -EDGE, x + dd * 32.5, EDGE, "hid n")
    for w, dr, xa, xb, nm, g in LONG:
        a, b = sorted((w, w + dr * PB))
        d.rect(xa, -a, xb, -b, "hid")
    for x, y in _studs():
        d.circ(x, -y, SHEET_HOLE / 2 + 4, "o k")
    top = -EDGE - d.f(6)
    d.hdim(X0, SHEET_COLS[0][0], top - d.f(6), f"{SHEET_COLS[0][0]-X0:g}", ext=-EDGE)
    for (xa, xe) in SHEET_COLS:
        d.hdim(xa, xe, top, f"{xe - xa:g}", ext=-EDGE)
    r = X1 + d.f(6)
    for (ya, yb) in SHEET_ROWS:
        w = yb - ya
        d.vdim(r, -ya, -yb, f"{w:g}" + ("" if w == 1250 else " CUT"), 2.0, ext=X1)
    d.lead(SHEET_COLS[1][0], 600, SHEET_COLS[1][0] + 400, 640, "End joints on the middle of the C1, C6, C11, C16 flanges, a screw row 16 each side.|R12 half notches round the studs at a joint (22 places)", 2.2)
    for (a0, a1), (b0, b1) in zip(SHEET_ROWS[:-1], SHEET_ROWS[1:]):
        for xx in sorted(xb + o for xb in PFCX[:-1] for o in LAP_STITCH):
            d.circ(xx, -(b0 + a1) / 2, 6.5, "o n")
    d.lead(5000, -(SHEET_ROWS[0][1] - 20), 5400, -560, f"Side laps 40, all clear of the purlin strips (dashed).|Stitch two per bay at PFC back + {LAP_STITCH[0]} and + {LAP_STITCH[1]} (circles), off the PFC flanges", 2.2)
    d.lead(8000, -1800, 7700, -1560, f"1.2 galv sheet 1250 x 3000: {_SCHED['ORDERD']['1.2 galv sheet 1250 x 3000']} sheets, 6 full,|the rest cut. The four rear sheets are 2967.5", 2.2)
    d.lead(X0 + 16, 0, X0 + 600, 420, "Filler strips S2a (the rear-sheet offcuts) on the front half of C1.|The first sheets start on the C1 flange centre", 2.2)
    xs, ys = [(x, y) for x, y in _studs() if x > 3000][0]
    d.lead(xs, -ys, xs + 500, -ys - 330, f"{SHEET_HOLE} hole at every stud, drilled from the measured stud positions;|trim each sheet's rear end to its joint stud line", 2.2)
    return d.svg((X0 - d.f(8), -EDGE - d.f(16), (X1 - X0) + d.f(26), 2 * EDGE + d.f(22)), "Sheet layout plan")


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
    for x, y in _studs():
        d.circ(x, -y, 9, "o k")
    fd0 = [r[1] for r in NOG if r[0] == 0][0]
    for y, sig in _parts.stiffeners():
        d.rect(fd0 * PFC["tw"], -(y - 1.5), fd0 * (STIFF["leg"] + 2), -(y + 1.5), "rail")
    top = -EDGE - d.f(6)
    d.hdim(X0, XT, top, "500", ext=-EDGE); d.hdim(XT, 0, top, "200"); d.hdim(0, 11100, top, "11100 WALL NOGGIN TO WALL NOGGIN (WEB TO WEB)"); d.hdim(11100, X1, top, "200", ext=-EDGE)
    d.hdim(X0, X1, top - d.f(6), "12000 RAIL PURLINS")
    r = X1 + d.f(7)
    for a, b in zip(WEBS[:-1], WEBS[1:]):
        d.vdim(r, -a, -b, None, 2.0, ext=X1)
    d.text(r + d.f(4), 0, "WEB TO WEB. RAIL LINES ARE A HOLD POINT (NOTE 2)", 2.1, "ta", "middle", rot=-90)
    d.lead(3000, 1200, 3300, 1560, "Rail purlin C20024, web on the rail line, 12 000 long (4 off)", 2.2)
    d.lead(6000, 1950, 6300, 2330, "Wall purlin C20019, web under the outside face of the wall (2 off)", 2.2)
    d.lead(8500, -EDGE, 8200, -2330, "Edge purlin C20019, web flush with the platform edge, M10 x 30 to the beam flange in each bay (2 off)", 2.2, "end")
    d.lead(40, -700, 500, -640, "Noggins C20019 between webs, coped where they meet an open C, cleated each end: 2 screws per leg, 32 from the heel", 2.2)
    d.lead(PFCX[1] + 32, -1238, 900, -1560, "Purlins drop over the welded studs; 30 OD washer + lock nut from above, inside the C.|Round 16 holes at C1 and C2, nuts tight (the fixed point);|16 x 46 slots at C3-C21, 36 toward the door and 10 toward the rear of the stud", 2.2)
    d.lead(25, -1500, 700, -1060, "Door-post stiffeners A12 inside the x = 0 noggin at y = +/-1400, 1500, 1600 (6 off)", 2.2)
    d.lead(X1 - 40, -700, X1 - 900, -980, "Rear closer rides free on the sheet over C21:|not screwed down, no cleat at the edge purlins", 2.2, "end")
    return d.svg((X0 - d.f(8), -EDGE - d.f(16), (X1 - X0) + d.f(30), 2 * EDGE + d.f(28)), "Purlin frame plan")


def plan_pans():
    d = D(40)
    plan_base(d)
    d.rect(XT, -EDGE, X1, EDGE, "wool n")
    for w, dr, xa, xb, nm, g in LONG:
        d.rect(xa, -w, xb, -(w + dr * PB), "pur n")
    pieces = _pan_pieces()
    for ri, (y0, y1) in enumerate(PANS):
        if ri in (0, len(PANS) - 1):
            so = -1 if ri == 0 else 1
            yi, yo, yn = (y1, y0, -PAN_NOTCH["y"]) if so < 0 else (y0, y1, PAN_NOTCH["y"])
            pts = [(PANX0, yi), (PANX0, yn), (PAN_NOTCH["x"], yn), (PAN_NOTCH["x"], yo), (PANX1, yo), (PANX1, yi)]
            d.poly([(x, -y) for x, y in pts], "galv")
            d.line(PAN_NOTCH["x"], -(yo - so * PAN_T), PANX1, -(yo - so * PAN_T), "o n")
        else:
            d.rect(PANX0, -y0, PANX1, -y1, "galv")
        for (a, b) in pieces[:-1]:
            d.line(b, -y0, b, -y1, "o"); d.line(b - PAN_LAP, -y0, b - PAN_LAP, -y1, "hid n")
    for ya, yb in CHQ:
        d.rect(CHQ_X[0], -ya, CHQ_X[1], -yb, "pur")
    d.lead(-450, 700, -200, 1560, "6 mm chequer plate infill on the apron (S9)", 2.2)
    for c in RAILS:
        h = BASE_W / 2
        for (p0, p1) in ((HOT0, HOT_SPLICE[0]), (HOT_SPLICE[1], HOT1), (COLD0, COLD1)):
            d.rect(p0, -(c - h), p1, -(c + h), "steel")
            d.rect(p0, -(c - 12), HOT_RAIL1 if p1 == HOT1 else p1, -(c + 12), "rail")
        d.rect(STOP["x"], -(c - STOP["L"] / 2), STOP["x"] + STOP["leg"], -(c + STOP["L"] / 2), "o k")
    top = -EDGE - d.f(6)
    for k, (a, b_) in enumerate(pieces):
        d.hdim(a, b_, top - (d.f(5) if k % 2 else 0), f"{b_ - a:.0f} PIECE", ext=-EDGE)
    t2 = top - d.f(12)
    d.hdim(HOT0, HOT_SPLICE[0], t2, f"{HOT_SPLICE[0] - HOT0:.0f} HOT PLATE + RAIL"); d.hdim(HOT_SPLICE[1], HOT1, t2, f"{HOT1 - HOT_SPLICE[1]:.0f} HOT PLATE (RAIL {HOT_RAIL1 - HOT_SPLICE[1]:.0f})")
    d.hdim(COLD0, COLD1, t2, f"{COLD1 - COLD0:.0f}")
    r = X1 + d.f(6)
    for (y0, y1) in PANS:
        w = y1 - y0
        nm = f"{w:.0f} + {PAN_UP} UP" if abs(y0) > 1800 or abs(y1) > 1800 else f"{w:.0f}"
        d.vdim(r, -y0, -y1, nm, 1.9, ext=PANX1)
    d.lead(600, -200, 1500, -640, f"V rail (50 x 50 x 6 angle, apex up) on a {BASE_W} x {BASE_T} base plate with a 30 x 8 runner under it, all four rail lines: y = +/-200 and +/-1200", 2.2)
    d.lead(4, 200, 420, 700, "15 gap at the door line, square cut, rail-head edges chamfered 2 x 45", 2.2)
    d.lead(HOT_SPLICE[0] + 6, -1200, HOT_SPLICE[0] + 300, -880, f"{HOT_SPLICE[1] - HOT_SPLICE[0]} gap in base plate and rail at x = {HOT_SPLICE[0]}", 2.2)
    d.lead(STOP["x"] + 50, 1200, HOT1 - 600, 1620, "End stop welded across the base plate", 2.2, "end")
    a1, b1 = pieces[0]
    d.lead(b1 - 25, 700, b1 + 300, 430, f"End laps 50, door-end piece on top, loose. Outer runs: the upper piece's last 50|notched {PAN_LAP_TRIM} in from the upstand face, so it lies inside the lower upstand", 2.2)
    tg = PAN_NOTCH["y"] - (VR[-1] + PAN_GAP_B)
    d.lead(PANX0 + 30, -1400, 450, -1700, f"S5a: outer pans notched x < {PAN_NOTCH['x']} beyond y = +/-{PAN_NOTCH['y']} ({PAN_NOTCH['x'] - PANX0:g} along x,|{tg:g} tongue), so the front wall stands on the x = 0 noggin. Pans start at x = {PANX0:g}", 2.2)
    return d.svg((X0 - d.f(8), -EDGE - d.f(22), (X1 - X0) + d.f(30), 2 * EDGE + d.f(28)), "Floor pans and rails plan")


# ---------------------------------------------------------------- section across (y right, z up)
def Zs(z):
    return -z


def sect(d, ghost=True, fix=False):
    d.rect(-2450, Zs(-SHIM), 2450, Zs(-160), "slab")
    for c in (-BEAM_C, BEAM_C):
        d.rect(c - 37.5, Zs(-SHIM), c + 37.5, Zs(0), "pur n")
    for w, dr, xa, xb, nm, t in LONG:
        if nm in ("rail", "wall"):
            a = w + dr * PB_BOLT_Y
            d.rect(a - 37.5, Zs(-SHIM), a + 37.5, Zs(0), "pur n")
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
    zf = Z_B - PFC["tf"]
    for w, dr, xa, xb, nm, t in LONG:
        d.poly([(w + py, Zs(Z_S + pz)) for py, pz in cpts(PB, PD, max(t, 2), PL, dr)], "steel")
        if fix and nm in ("rail", "wall"):
            a, z = w + dr * PB_BOLT_Y, Z_S + t
            d.rect(a - 10.4, Zs(zf - 7.5), a + 10.4, Zs(zf), "steel n")
            for s_ in (-1, 1):
                d.poly([(a + s_ * 10.4, Zs(zf)), (a + s_ * 14.4, Zs(zf)), (a + s_ * 10.4, Zs(zf - 4))], "steel k")
            d.rect(a - 6, Zs(zf), a + 6, Zs(zf + STUD["L"]), "steel n")
            d.rect(a - 15, Zs(z), a + 15, Zs(z + 3), "steel n"); d.rect(a - 10.4, Zs(z + 3), a + 10.4, Zs(z + 16), "steel n")
        if fix and nm == "edge":
            a, z, zb = w + dr * EDGE_BOLT_Y, Z_S + t, Z_B - HB["tf"]
            d.rect(a - 10, Zs(z), a + 10, Zs(z + 2), "steel n"); d.rect(a - 9.2, Zs(z + 2), a + 9.2, Zs(z + 8.4), "steel n")
            d.rect(a - 10, Zs(zb - 2), a + 10, Zs(zb), "steel n"); d.rect(a - 9.2, Zs(zb - 10.4), a + 9.2, Zs(zb - 2), "steel n")
            d.rect(a - 5, Zs(z + 2 - EDGE_BOLT_L), a + 5, Zs(z + 2), "steel n")
    for y0, y1 in PANS:
        d.rect(y0, Zs(Z_P), y1, Zs(Z_PAN), "galv k")
    for sg in (-1, 1):
        a, b = sorted((sg * (PAN_OUT - PAN_T), sg * PAN_OUT)); d.rect(a, Zs(Z_PAN), b, Zs(Z_P + PAN_UP), "galv")
    for c in RAILS:
        h = BASE_W / 2
        dr = [l[1] for l in LONG if l[0] == c][0]
        d.rect(c - h, Zs(Z_PLB), c + h, Zs(Z_PLT), "steel")
        d.rect(c, Zs(Z_P), c + dr * RUNNER["w"], Zs(Z_PLB), "steel")
        d.poly(vrail(c, Z_PLT, lambda h: Zs(Z_PLT + h)), "rail")
        if fix:
            a = c + dr * BASE_BOLT_Y
            top = Z_P + RIVNUT_HEAD + SPACER + SLEEVE["L"]
            d.rect(a - 6.5, Zs(Z_P - 18), a + 6.5, Zs(Z_P), "steel n"); d.rect(a - 9.5, Zs(Z_P), a + 9.5, Zs(Z_P + RIVNUT_HEAD), "steel n")
            d.rect(a - 12, Zs(Z_P + RIVNUT_HEAD), a + 12, Zs(Z_P + RIVNUT_HEAD + SPACER), "steel n")
            d.rect(a - 8, Zs(Z_P + RIVNUT_HEAD + SPACER), a + 8, Zs(top), "steel n")
            d.rect(a - 15, Zs(top), a + 15, Zs(top + 3), "steel n"); d.rect(a - 9.2, Zs(top + 3), a + 9.2, Zs(top + 9.4), "steel n")
            d.rect(a - 5, Zs(top + 3 - 40), a + 5, Zs(top + 3), "steel n")
    if ghost:
        fl, tt, lg = FLASH, TRACK["t"], TRACK["leg"]
        for sg in (-1, 1):
            o0, o1 = sorted((sg * _parts.TRK_O0, sg * _parts.TRK_O1)); i0, i1 = sorted((sg * _parts.TRK_I0, sg * _parts.TRK_I1))
            d.rect(o0, Zs(Z_P), o1, Zs(Z_P + tt), "steel n"); d.rect(o0, Zs(Z_P), i0, Zs(Z_P + lg), "steel n"); d.rect(i1, Zs(Z_P), o1, Zs(Z_P + lg), "steel n")
            a, b = sorted((sg * WALL["side"][0], sg * WALL["side"][1]))
            d.rect(a, Zs(Z_P + tt), b, Zs(Z_WALL), "wool n"); d.rect(a, Zs(Z_WALL), b, Zs(820), "gh")
            a, b = sorted((sg * _parts.TRK_O1, sg * (2150 - fl["t"]))); d.rect(a, Zs(Z_P), b, Zs(820), "gh")
            yu, ye = 2150 - fl["t"] / 2, EDGE + fl["t"] / 2
            pts = [(yu, Z_P + fl["up"]), (yu, Z_P + fl["t"] / 2), (ye, Z_P + fl["t"] / 2), (ye, Z_P - fl["down"]), (ye + fl["t"], Z_P - fl["down"]), (ye + fl["t"], Z_P - fl["down"] + fl["hem"])]
            d.poly([(sg * y, Zs(z)) for y, z in pts], "o k", closed=False)


def section_aa():
    d = D(20)
    sect(d)
    b = Zs(-160) + d.f(7)
    d.hdim(-EDGE, EDGE, b + d.f(6), "4350 PLATFORM", ext=Zs(0))
    for a, c in zip(WEBS[:-1], WEBS[1:]):
        d.hdim(a, c, b, None, ext=Zs(-160))
    d.text(0, b + d.f(3.2), "PURLIN WEBS", 2.0, "dt", "middle")
    u = PAN_OUT - PAN_T
    d.hdim(-u, u, Zs(700), f"{2 * u:.0f} BETWEEN PAN UPSTANDS (3800 INTERNAL)", ext=Zs(Z_P + 90))
    lv = [(0, "0 UNDERSIDE OF BEAMS AND PFCS"), (Z_B, f"{Z_B:.0f} TOP OF BEAMS AND PFC"), (Z_P, f"{Z_P:.1f} TOP OF PURLINS"),
          (Z_PAN, f"{Z_PAN:.1f} FLOOR (TOP OF PANS)"), (Z_V, f"ABOUT {Z_V:.0f} TOP OF V RAILS (MEASURE)")]
    x = 2450 + d.f(4)
    for i, (z, t) in enumerate(lv):
        ty = Zs(-60 + i * 120)
        d.line(2200 if z <= Z_B else (2180 if z < Z_PAN + 5 and z > Z_B else 1260), Zs(z), x, Zs(z), "dim n"); d.line(x, Zs(z), x + d.f(3), ty, "dim n")
        d.text(x + d.f(4), ty + d.f(0.8), t, 2.2, "dt")
    d.lead(-1200, Zs(Z_V), -1500, Zs(560), "V rail|y = -1200", 2.3, "end"); d.lead(-200, Zs(Z_V), -520, Zs(560), "V rail|y = -200", 2.3, "end")
    d.lead(200, Zs(Z_V), 330, Zs(560), "V rail|y = +200", 2.3); d.lead(1200, Zs(Z_V), 1330, Zs(560), "V rail|y = +1200", 2.3)
    d.lead(700, Zs(230), 620, Zs(-520), "Rockwool 2 x 100 between purlins", 2.3, "end"); d.lead(-1060, Zs(Z_PAN), -1000, Zs(440), "Loose floor pan|3.0 galv", 2.3)
    d.lead(-1500, Zs(60), -1560, Zs(-520), "125 PFC cross member (section on a PFC)", 2.3)
    d.lead(1975, Zs(600), 2120, Zs(790), "Oven wall in its base track on a gasket;|outer insulation (later, dashed)", 2.3)
    return d.svg((-2450 - d.f(8), Zs(820) - d.f(4), 4900 + d.f(68), 820 + 160 + d.f(26)), "Section A-A across the floor")


def detail_wall():
    d = D(5)
    sect(d, True, True)
    tip = BEAM_C - HB["b"] / 2
    ya = tip - ANCHOR_TAB["hole_in"]
    d.rect(tip - ANCHOR_TAB["y"], Zs(0), tip, Zs(ANCHOR_TAB["t"]), "hid")
    d.rect(tip - ANCHOR_TAB["y"] + 2.5, Zs(-SHIM), BEAM_C + 10, Zs(0), "hid")
    d.rect(ya - 6, Zs(-SHIM - 110), ya + 6, Zs(-SHIM - 110 + 160), "hid")
    d.rect(ya - 15, Zs(ANCHOR_TAB["t"]), ya + 15, Zs(ANCHOR_TAB["t"] + 3), "hid"); d.rect(ya - 10.4, Zs(ANCHOR_TAB["t"] + 3), ya + 10.4, Zs(ANCHOR_TAB["t"] + 13.8), "hid")
    d.vdim(1700, Zs(Z_S), Zs(Z_P), "203 PURLIN", ext=1780); d.vdim(1700, Zs(0), Zs(Z_B), "125", ext=1780)
    d.hdim(1950, EDGE, Zs(445), "225"); d.hdim(1874, 1950, Zs(470), "76")
    R = 2230
    d.lead(2150, Zs(Z_P + 70), R, Zs(530), "Side flashing S10: 100 up behind the cladding|(loose), screwed to the edge purlin web only", 2.4)
    d.lead(1925, Zs(Z_P + 22), R, Zs(400), "Wall base track S12 screwed to the wall purlin|at y = 1925, 600 max (wafer heads). The panel|stands loose in it on the 550 C gasket, so the|floor and the wall can slide either way", 2.4)
    d.lead(1948, Zs(250), R, Zs(290), "Wall purlin C20019, web under the|outside face of the wall panel", 2.4)
    d.lead(EDGE - 2, Zs(220), R, Zs(225), "Edge purlin C20019 closes the box", 2.4)
    d.lead(2060, Zs(250), R, Zs(170), "Rockwool under the outer insulation", 2.4)
    d.lead(1950 - 40, Zs(200), 1700, Zs(300), "Soft wool roll inside each C", 2.4, "end")
    d.lead(EDGE - EDGE_BOLT_Y, Zs(Z_S + 4), R, Zs(115), f"M10 x {EDGE_BOLT_L}, edge purlin to beam flange,|one per bay, nut from outside", 2.4)
    d.lead(ya, Zs(-60), 1700, Zs(-80), "Anchor tab on its slotted pack, M12 anchor|(between PFCs, dashed): drill before sheeting", 2.4, "end")
    d.lead(1950 - PB_BOLT_Y, Zs(Z_S + 10), 1700, Zs(85), f"M12 x {STUD['L']} stud welded under the PFC|flange; 30 OD washer + lock nut, 16 x 46 slot", 2.4, "end")
    d.lead(BEAM_C - 70, Zs(50), 1700, Zs(38), "End cleat inside the PFC (dashed)", 2.4, "end")
    d.lead(PAN_OUT - 1, Zs(Z_P + 60), 1700, Zs(520), "Pan upstand 80, 6 clear of the track", 2.4, "end")
    d.lead(1600, Zs(Z_PAN), 1700, Zs(420), "Loose pan", 2.4, "end")
    d.lead(1500, Zs(Z_S), 1700, Zs(180), "1.2 sheet", 2.4, "end")
    return d.svg((1330, Zs(565), 1390, 565 + 175), "Detail 1 - wall base and platform edge")


def detail_rail(c, name):
    d = D(3)
    sect(d, False, True)
    dr = [l[1] for l in LONG if l[0] == c][0]
    h = BASE_W / 2
    d.hdim(c - h, c + h, Zs(430), f"{BASE_W} BASE PLATE")
    d.hdim(c, c + dr * BASE_BOLT_Y, Zs(400), f"{BASE_BOLT_Y}")
    d.vdim(c - 190, Zs(Z_S), Zs(Z_P), "203", ext=c - 10)
    R = c + 215
    d.lead(c + 5, Zs(Z_V - 6), R, Zs(482), f"50 x 50 x 6 angle, apex up, standing on its|inner toe corners: top {Z_V - Z_PLT:.1f} above the plate", 2.4)
    d.lead(c - 60, Zs(Z_PLT - 5), R, Zs(455), f"{BASE_W} x {BASE_T} base plate, centred on the purlin web", 2.4)
    d.lead(c + dr * 15, Zs(Z_P + 4), R, Zs(436), f"{RUNNER['w']} x {RUNNER['t']} runner welded under the plate,|right over the purlin web: the wheel load path", 2.4)
    d.lead(c + dr * BASE_BOLT_Y, Zs(Z_P + RIVNUT_HEAD + SPACER + 5), R, Zs(405), f"M10 x 40 into a steel rivnut, {BASE_BOLT_Y} off the rail line,|flange side: {SPACER} spacer, sleeve in a 17 x 30 slot, 30 OD|washer. Middle bolt of each hot plate in a round 13|hole, tight. 50 from each plate end, then 500 max;|the last A8b bolt at x = {STOP['x'] - 30:g}, clear of the end stop", 2.4)
    d.lead(c + 1, Zs(230), R, Zs(300), "Rail purlin C20024. Wheel load goes|straight down the web", 2.4)
    d.lead(c + dr * PB_BOLT_Y, Zs(Z_S + 10), R, Zs(250), f"M12 x {STUD['L']} stud welded under the PFC flange;|30 OD washer + lock nut inside the C.|16 x 46 slot (round 16 at C1 and C2, tight)", 2.4)
    d.lead(c + 100, Zs(60), R, Zs(75), "125 PFC cross member every 600", 2.4)
    d.lead(c - 120, Zs(Z_PAN), c - 150, Zs(460), f"Loose pan: tucked {BASE_W / 2 - PAN_GAP:g} under the|plate (web side), {BASE_W / 2 - PAN_GAP_B:g} on the bolt|side; slides in the 8 slot", 2.4, "end")
    d.lead(c + dr * 40, Zs(180), R, Zs(20), "Soft wool roll packed inside the C", 2.4)
    d.lead(c + 150, Zs(150), R, Zs(-35), "Rigid rockwool slab 2 x 100, cut square to the lips", 2.4)
    return d.svg((c - 330, Zs(520), 940, 520 + 110), name)


def detail_door():
    d = D(6)
    xa, xb = -800, 800
    d.rect(xa, Zs(-SHIM), xb, Zs(-140), "slab")
    for x in PFCX:
        if xa <= x < xb:
            d.poly([(x + px, Zs(pz)) for px, pz in [(0, 0), (65, 0), (65, 7.5), (4.7, 7.5), (4.7, 117.5), (65, 117.5), (65, 125), (0, 125)]], "steel")
            d.rect(x + 32.5 - 37.5, Zs(-SHIM), x + 32.5 + 37.5, Zs(0), "pur n")
    d.rect(xa, Zs(Z_B), xb, Zs(Z_S), "galv k"); d.line(SHEET_X0, Zs(Z_B), SHEET_X0, Zs(Z_S), "o n")
    d.rect(XT, Zs(Z_S), xb, Zs(Z_S + 200), "wool")
    d.rect(xa, Zs(Z_S), xb, Zs(Z_P), "pur"); d.line(xa, Zs(Z_S + 3), xb, Zs(Z_S + 3), "o n"); d.line(xa, Zs(Z_P - 3), xb, Zs(Z_P - 3), "o n")
    for x, dr in ((X0, 1), (XT, 1), (0, 1), (-450, 1)):
        d.poly([(x + px, Zs(Z_S + pz)) for px, pz in cpts(PB, PD, 2, PL, dr)], "hid")
    zf = Z_B - PFC["tf"]
    for x in (PFCX[0] + 32.5, PFCX[1] + 32.5, PFCX[2] + 32.5):
        d.rect(x - 10.4, Zs(zf - 7.5), x + 10.4, Zs(zf), "steel n"); d.rect(x - 6, Zs(zf), x + 6, Zs(zf + STUD["L"]), "steel n")
        d.rect(x - 15, Zs(Z_S + T_RAIL), x + 15, Zs(Z_S + T_RAIL + 3), "steel n"); d.rect(x - 10.4, Zs(Z_S + T_RAIL + 3), x + 10.4, Zs(Z_S + T_RAIL + 16), "steel n")
    d.rect(HOT0 + RUNNER["end"], Zs(Z_P), xb, Zs(Z_PLB), "steel n"); d.rect(COLD0 + RUNNER["end"], Zs(Z_P), COLD1 - RUNNER["end"], Zs(Z_PLB), "steel n")
    d.rect(HOT0, Zs(Z_PLB), xb, Zs(Z_PLT), "steel"); d.rect(HOT0, Zs(Z_PLT), xb, Zs(Z_V), "rail")
    d.rect(COLD0, Zs(Z_PLB), COLD1, Zs(Z_PLT), "steel"); d.rect(COLD0, Zs(Z_PLT), COLD1, Zs(Z_V), "rail")
    d.rect(CHQ_X[0], Zs(Z_P), CHQ_X[1], Zs(Z_P + 6), "hid")
    d.rect(PANX0, Zs(Z_P), xb, Zs(Z_PAN), "hid")
    d.rect(-200, Zs(Z_V + 15), 50, Zs(800), "gh"); d.line(0, Zs(Z_V + 15), 0, Zs(800), "gh")
    d.text(-190, Zs(730), "DOOR (CLOSED), 50 PANEL + 200 ADDED", 2.3)
    d.text(-700, Zs(620), "OUTSIDE (COLD)", 3, "tb"); d.text(300, Zs(620), "INSIDE OVEN (HOT)", 3, "tb")
    d.hdim(COLD1, HOT0, Zs(Z_V + 50), "15", ext=Zs(Z_V))
    b = Zs(-140) + d.f(6)
    d.hdim(-700, -100, b, "600", ext=Zs(0)); d.hdim(-100, 500, b, "600", ext=Zs(0)); d.hdim(-100, 0, b + d.f(5), "100 TO DOOR LINE", ext=Zs(0))
    d.lead(-560, Zs(230), -760, Zs(520), "Rail purlin runs straight through the door line,|12 000 in one length", 2.3)
    d.lead(PFCX[1] + 32.5, Zs(Z_S + 8), -330, Zs(-250), "Studs at C1 and C2: round holes, nuts tight -|the fixed point. Purlins grow rearward", 2.3, "end")
    d.lead(PFCX[2] + 32.5, Zs(Z_S + 8), 380, Zs(-250), "Studs in 16 x 46 slots from C3 back,|nuts snug, backed off 1/4 turn", 2.3)
    d.lead(-170, Zs(250), -330, Zs(450), "Front closer noggin (dashed, behind)", 2.3, "end")
    d.lead(40, Zs(280), 250, Zs(520), "Noggin under the front wall and doorway", 2.3)
    d.lead(300, Zs(Z_PLT + 10), 420, Zs(450), "Hot rail starts 12 inside the|door line, on its runner", 2.3)
    d.lead(-400, Zs(Z_P + 3), -770, Zs(395), "Chequer plate on the apron (dashed)", 2.3)
    return d.svg((xa - d.f(4), Zs(800) - d.f(3), xb - xa + d.f(10), 800 + 140 + d.f(32)), "Detail 3 - door threshold, long section on a rail purlin")


def fab():
    d = D(6)
    nc = lambda k: _DB.types[_DB.tix[k]]["count"]
    # PFC end cleat (plan view)
    x = 0
    L = CLEAT["L"]
    d.rect(x, 0, x + 6.5, 260, "steel")
    d.poly([(x + 6.5, 100), (x + 156.5, 100), (x + 156.5, 108), (x + 14.5, 108), (x + 14.5, 190), (x + 6.5, 190)], "rail")
    d.rect(x + 70.5, 100 - PFC["tw"], x + 330, 100, "pur")          # PFC web on the heel side of the 150 leg: the cleat sits inside the channel
    for bx_ in (x + 6.5 + CLEAT_PFC_BOLTS[0], x + 6.5 + CLEAT_PFC_BOLTS[1]):
        d.circ(bx_, 104, 6, "o k")
    d.circ(x + 10.5, 100 + CLEAT_BEAM_GAUGE, 6, "hid")
    d.vdim(x - 25, 100, 100 + CLEAT_BEAM_GAUGE, f"{CLEAT_BEAM_GAUGE}")
    d.lead(x + 16, 100 + CLEAT_BEAM_GAUGE, x + 60, 215, "drilled on site|through the beam web", 1.8)
    d.text(x + 180, 150, "PFC", 2.2, "tb"); d.text(x + 14, 40, "BEAM WEB", 2.0, "t")
    d.hdim(x + 6.5, x + 70.5, 252, "64")
    d.text(x - 20, 330, f"PFC END CLEAT - {nc('cleat')} off, {L} long", 2.6, "tb")
    d.text(x - 20, 370, f"150 x 90 x 8 angle, slid into the channel after", 2.2); d.text(x - 20, 400, f"the bare PFC is down. 2 x M12 in the 150 leg at {CLEAT_PFC_BOLTS[0]}", 2.2)
    d.text(x - 20, 430, f"and {CLEAT_PFC_BOLTS[1]} from the beam web; 2 x M12 in the 90 leg", 2.2)
    d.text(x - 20, 460, f"at gauge {CLEAT_BEAM_GAUGE} from the heel, 40 apart, drilled on site with the", 2.2)
    d.text(x - 20, 490, "cleat on a 13.5 packer and clamped (no mag drill).", 2.2)
    # slot in the purlin bottom flange
    x = 560
    d.rect(x, 80, x + 300, 156, "pur")
    s0 = x + 120
    d.e.append(f'<rect x="{s0:.1f}" y="110" width="{SLOT["front"] + SLOT["rear"]:.1f}" height="{SLOT["w"]:.1f}" rx="{SLOT["w"] / 2:.1f}" class="o k"/>')
    d.circ(s0 + SLOT["front"], 118, 6, "rail")
    d.hdim(s0, s0 + SLOT["front"], 60, f"{SLOT['front']}"); d.hdim(s0 + SLOT["front"], s0 + SLOT["front"] + SLOT["rear"], 60, f"{SLOT['rear']}")
    d.vdim(x - 30, 110, 126, f"{SLOT['w']}")
    d.text(x + 10, 145, "DOOR", 1.9, "t"); d.text(x + 290, 145, "REAR", 1.9, "t", "end")
    d.text(x, 330, "SLOT IN PURLIN BOTTOM FLANGE", 2.6, "tb")
    d.text(x, 370, f"16 x 46 at C3-C21, {PB_BOLT_Y} in from the web: {SLOT['front']} toward", 2.2); d.text(x, 400, f"the door and {SLOT['rear']} toward the rear of the stud.", 2.2)
    d.text(x, 430, "C1 and C2: round 16, nuts tight (fixed point).", 2.2); d.text(x, 460, "Mark from the studs, cut on the bench.", 2.2)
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
    d.text(x - 20, 460, f"50x50x3 cleat, 150 long, 2 screws per leg, {NOG_CLEAT['gauge']} from the heel.", 2.2)
    # second row
    d.e.append('<g transform="translate(-1600,640)">')
    # end stop (side view)
    x = 1600
    d.rect(x, 120, x + 330, 130, "steel")
    vt = 120 - (Z_V - Z_PLT)                    # rail apex
    d.poly([(x, 120), (x + 200, 120), (x + 200, vt), (x, vt)], "rail")
    d.rect(x + 210, 20, x + 220, 120, "pur"); d.rect(x + 220, 110, x + 310, 120, "pur")
    ax_ = vt - 50                                # axle of a wheel with a 50 groove-root radius: the largest this stop suits
    d.circ(x + 140, ax_, 65, "gh"); d.circ(x + 140, ax_, 6, "gh")
    d.vdim(x + 350, 20, 120, f"{STOP['leg']}"); d.hdim(x + 200, x + 210, 160, "10"); d.vdim(x + 250, 20, ax_, "10 MIN")
    d.lead(x + 146, ax_, x - 60, -40, "wheel axle = rail top + groove-root radius", 1.8)
    d.text(x, 330, f"REAR END STOP - {nc('stop')} off", 2.6, "tb")
    d.text(x, 370, f"{STOP['leg']} x {STOP['leg']} x {STOP['t']} angle, {STOP['L']} long, face at x = {STOP['x']:g}:", 2.2); d.text(x, 400, f"6 fillet across the heel and both sides of the foot.", 2.2)
    d.text(x, 430, f"Top {Z_PLT + STOP['leg']:.0f}: 10+ above the axle (groove-root radius", 2.2); d.text(x, 460, f"50 or less). Bigger: 150 x 100 x 10, 150 leg up", 2.2); d.text(x, 490, f"(top {Z_PLT + 150:.0f}): check the rack frame clears it.", 2.2)
    # anchor tab (plan)
    x = 2130
    d.rect(x, 0, x + 300, 125, "steel"); d.rect(x + 100, 125, x + 200, 205, "rail"); d.circ(x + 150, 165, ANCHOR_TAB["hole"] / 2, "o k")
    d.hdim(x + 100, x + 200, 240, "100"); d.vdim(x + 230, 125, 205, "80")
    d.text(x + 20, 60, "BEAM BOTTOM FLANGE", 1.9, "t")
    d.text(x, 330, f"ANCHOR TAB - {nc('tab')} off", 2.6, "tb")
    d.text(x, 370, "100 x 80 x 10, edge bevelled, butt welded both", 2.2); d.text(x, 400, f"sides to the inner flange tip, ground flush under.", 2.2)
    d.text(x, 430, f"Hole {ANCHOR_TAB['hole']}, {ANCHOR_TAB['hole_in']} in. Slotted pack under it; drill 14.", 2.2)
    # purlin stud (section across the PFC)
    x, y0 = 2700, 210
    zf = Z_B - PFC["tf"]
    d.poly([(x, y0), (x + 65, y0), (x + 65, y0 - 7.5), (x + 4.7, y0 - 7.5), (x + 4.7, y0 - zf), (x + 65, y0 - zf), (x + 65, y0 - Z_B), (x, y0 - Z_B)], "steel")
    xs = x + 32.5
    d.rect(x - 50, y0 - Z_S, x + 120, y0 - Z_B, "galv"); d.rect(x - 50, y0 - Z_S - T_RAIL, x + 120, y0 - Z_S, "pur")
    d.rect(xs - 10.4, y0 - zf, xs + 10.4, y0 - zf + 7.5, "steel")
    d.rect(xs - STUD["weld"][1] / 2, y0 - zf, xs + STUD["weld"][1] / 2, y0 - zf + STUD["weld"][0], "rail")     # fillet on the near flat (flats face along the PFC)
    d.rect(xs - 6, y0 - zf - STUD["L"], xs + 6, y0 - zf, "bg k")
    zt = Z_S + T_RAIL
    d.rect(xs - 15, y0 - zt - 3, xs + 15, y0 - zt, "steel"); d.rect(xs - 10.4, y0 - zt - 16, xs + 10.4, y0 - zt - 3, "steel")
    d.lead(xs + 6, y0 - zf - 30, x + 150, y0 - 175, f"M12 x {STUD['L']} set screw, class 4.6,|PLAIN, low-carbon (certificate)", 2.0)
    d.lead(xs + 7, y0 - zf + 2, x + 150, y0 - 95, f"{STUD['weld'][0]} fillet on the two flats facing|along the PFC, wrapped, ~{STUD['weld'][1]} each", 2.0)
    d.text(x - 20, 330, f"PURLIN STUD - {nc('stud')} off, shop work", 2.6, "tb")
    d.text(x - 20, 370, f"{STUD['hole']} hole from a jig. Set screw up from inside,", 2.2); d.text(x - 20, 400, "two flats along the PFC, weld those. Cold galv", 2.2)
    d.text(x - 20, 430, "head and weld only. Torque-test each to 30 Nm.", 2.2); d.text(x - 20, 460, "Never weld galv or plated bolts.", 2.2)
    d.e.append('</g>')
    # base plate drilling (plan of one end)
    x = 1620
    d.rect(x, 0, x + 430, BASE_W, "steel")
    d.line(x - 20, BASE_W / 2, x + 470, BASE_W / 2, "cl")
    d.rect(x + RUNNER["end"], BASE_W / 2, x + 430, BASE_W / 2 + RUNNER["w"], "hid")
    d.rect(x, BASE_W / 2 - 35.4, x + 430, BASE_W / 2 + 35.4, "rail")
    yb_ = BASE_W / 2 + BASE_BOLT_Y
    d.e.append(f'<rect x="{x + 50 - HOT_SLOT[0] / 2:.1f}" y="{yb_ - HOT_SLOT[1] / 2:.1f}" width="{HOT_SLOT[0]:.1f}" height="{HOT_SLOT[1]:.1f}" rx="{HOT_SLOT[1] / 2:.1f}" class="bg k"/>')
    d.circ(x + 50, yb_, 5, "o n")
    d.line(x + 400, -10, x + 420, BASE_W + 10, "o"); d.line(x + 412, -10, x + 432, BASE_W + 10, "o")
    d.hdim(x, x + 50, -25, "50"); d.vdim(x + 470, BASE_W / 2, yb_, f"{BASE_BOLT_Y}"); d.vdim(x - 40, 0, BASE_W, f"{BASE_W}")
    d.text(x + 75, yb_ + 4, "17 x 30 slot, 500 max", 1.9, "t")
    d.text(x + 150, BASE_W / 2 + 6, "V RAIL ON TOP", 1.9, "tb")
    d.text(x - 20, 330, f"RAIL BASE PLATE A8 - {nc('bp')} off, A8c {nc('bpc')} off", 2.6, "tb")
    d.text(x - 20, 370, f"{BASE_W} x {BASE_T} flat on a {RUNNER['w']} x {RUNNER['t']} runner (dashed). M10", 2.2)
    d.text(x - 20, 400, f"bolts {BASE_BOLT_Y} off the rail line, flange side, 50 from each", 2.2)
    d.text(x - 20, 430, "end, 500 max. Hot: middle hole round 13, the rest", 2.2)
    d.text(x - 20, 460, "17 x 30 slots. Cold: all 13. Mark the rivnuts from it.", 2.2)
    d.text(x - 20, 490, f"A8b: last bolt at x = {STOP['x'] - 30:g}, clear of the end stop.", 2.2)
    # rail and runner welds (section)
    y0 = 640
    cx, pt = x + 200, y0 + 120
    d.rect(cx - BASE_W / 2, pt, cx + BASE_W / 2, pt + BASE_T, "steel")
    d.rect(cx, pt + BASE_T, cx + RUNNER["w"], pt + BASE_T + RUNNER["t"], "steel")
    for yy in (cx, cx + RUNNER["w"]):
        s_ = -1 if yy == cx else 1
        d.poly([(yy, pt + BASE_T), (yy + s_ * 4, pt + BASE_T), (yy, pt + BASE_T + 4)], "steel k")
    d.poly(vrail(cx, pt, lambda h: pt - h), "rail")
    for s_ in (-1, 1):
        d.poly([(cx + s_ * V_TOE_IN, pt), (cx + s_ * (V_TOE_OUT + 5), pt), (cx + s_ * V_TOE_OUT, pt - (Z_V - Z_PLT - V_TOE_OUT))], "steel k")
    d.hdim(cx - BASE_W / 2, cx + BASE_W / 2, pt + 60, f"{BASE_W}"); d.vdim(cx - BASE_W / 2 - 30, pt - (Z_V - Z_PLT), pt, f"{Z_V - Z_PLT:.0f}, MEASURE")
    d.lead(cx + 37, pt - 2, cx + 140, pt - 75, "fillet filling|the 45 groove at|each toe, 50 long|at 200, staggered", 2.0)
    d.lead(cx + RUNNER["w"] + 2, pt + BASE_T + 2, cx + 140, pt + 40, "runner: 4 fillet 40|at 250, both edges", 2.0)
    d.text(x - 20, y0 + 330, "RUNNER AND V RAIL - shop welds", 2.6, "tb")
    d.text(x - 20, y0 + 370, "Runner first, 10 short of each plate end; check", 2.2); d.text(x - 20, y0 + 400, "the plate is straight. Then the rail, centred: one", 2.2)
    d.text(x - 20, y0 + 430, "weld within 10 of every rail end. Weld the end", 2.2); d.text(x - 20, y0 + 460, "stop at the same time. Zinc-rich paint after.", 2.2)
    return d.svg((-120, -90, 2260, 1262), "Fabricated parts and fixing details")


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
LEVELS = [("Underside of beams and PFCs (top of the steel packs)", "0"), ("Top of I-beams and PFC cross members", f"{Z_B:.0f}"), ("Top of 1.2 sheet", f"{Z_S:.1f}"),
          ("Top of purlins", f"{Z_P:.1f}"), ("Floor (top of pans)", f"{Z_PAN:.1f}"), ("Base of the oven wall panels (track + gasket)", f"{Z_WALL:.1f}"),
          ("Underside / top of rail base plates", f"{Z_PLB:.1f} / {Z_PLT:.1f}"), ("Top of V rails (385 to 387 with the toe radius: measure the first one)", f"about {Z_V:.0f}")]

_n = lambda k: _DB.types[_DB.tix[k]]["count"]
NOTES = [
    "Concept design, not checked by a structural engineer. HOLD POINT 5 - engineer sign-off before loading racks: your real rack loads (rough checks allow about 1 t per wheel on the C20024 rail purlins); the purlins' fixed point (note 11): friction 0.3 x (dead load + all wheel loads on one rail purlin) against the C1 and C2 studs, about 15 kN each, plus the apron-noggin cleats and the F3d screws into C1; and the rail end stops (note 13): at least 10 kN per stop at axle height.",
    "HOLD POINT 1 - before the PFC shop work. Rail lines: the four rail purlins have their webs on y = +/-200 and +/-1200, all four with V rails. Side wall line: the wall purlins (webs at y = +/-1950) sit under the outside face of RDM's side walls (|y| 1900 to 1950). The studs welded under the PFCs fix all of these, so confirm your rack wheel spacing and RDM's side wall line first, and get the wheel loads, wheel OD and groove-root diameter, rack mass and push speed before ordering the rail purlins.",
    f"HOLD POINT 2 - RDM, before phase 5: door posts centred between |y| 1350 and 1650 (the x = 0 noggin has {_n('stf')} stiffeners at 1400, 1500, 1600) and the door weight; the door seal and sill; whether they supply their own floor channel (it replaces S12); OK to screw into their panel skins; the front and rear wall positions; and that the front panels can take about 5 to 8 kN along the oven through the 8 track-leg screws (F3f), or give the front wall its own restraint. HOLD POINT 3 - RDM, before the first heat-up: the oven rated for 180 C, and its fume exhaust. HOLD POINT 4 - when ordering: gasket rated 550 C or more, base-plate threadlocker 230 C or more, the stud certificate (note 8), F3c with a #4 point (note 16), N1 with its thickness tolerance (note 15) and the pack plates from the slab survey (note 4).",
    "Levels and packs: datum is the underside of the I-beams and PFCs on their steel packs. Before the beams go down, mark the PFC lines on the slab and take levels at all 182 pack spots (42 beam, 14 anchor, 126 PFC). The 6 pack goes on the highest beam or anchor spot; grind any PFC spot more than 4 above it. Packs: at most 3 plates of 1, 2, 5 and 10 (every size 2 to 17), thickest on top; order the plates from the survey. Beam packs stand 5 past the outer flange tip and PFC packs 5 past each flange edge: tack them there. F7a packs are clamped by the anchor nut. Level to +/-2; no grout.",
    "x is measured from the door line: the outside face of the oven's front wall panel. The beams start 700 in front of it. y is measured from the oven centreline.",
    "Anchors: each beam is held down through 7 tabs (A11) butt welded to the inner tip of its bottom flange, each on a slotted pack (F7a). Drill 14 through the 16 tab hole and the pack slot until the hole is 110 into the concrete: depth stop at 120 + pack below the tab top (126 for a 6 pack). Set the M12 x 160 stud in resin and torque it once cured. Do this before the sheet goes on.",
    "PFC end cleats are 80 long: the flat web between the beam's root fillets is only about 87 high. Lower the bare PFC between the beam flange tips, slide each cleat in under the beam top flange and along into the channel, stand it on a 13.5 packer on the beam bottom flange and G-clamp it to the PFC web. Drill web and leg together from outside the beam (pistol drill on its side or right-angle drill; a mag drill does not fit), 6 pilot then 14, and bolt: 2 x M12 to the beam web, 2 x M12 to the PFC web.",
    f"Purlin studs: {_n('stud')} M12 x 35 set screws, class 4.6 PLAIN, cold-forged low-carbon steel with a certificate (C 0.25 % max, S 0.05 % max, no lead), welded under the PFC top flanges in the shop: 13 hole, head turned so two flats face along the PFC, those two flats welded (4 fillet wrapped round the corners, about 15 each). Cold galv the head and weld only, then torque-test every stud to 30 Nm with a plain nut. Never weld galvanised or zinc-plated bolts. Nothing is ever needed under the sheet.",
    f"Sheet: the four rear sheets are cut to 2967.5 and their 32.5 offcuts fill the front half of the C1 flange (S2a), so every end joint lands on the middle of a PFC flange with a wafer screw row 16 each side. Tape each stud line from its joint stud, trim each sheet's rear end to finish on its joint stud line, and drill a {SHEET_HOLE} hole at every stud from the measured positions; R12 half notches at the joints. Side laps 40, none under a purlin, stitched two per bay at PFC back + {LAP_STITCH[0]} and + {LAP_STITCH[1]}.",
    "Sheet screws are low-profile wafer heads (F3a, F3b), not hex heads, so the purlins and rockwool sit flat on the sheet. Keep sheet screws out of the 80 mm strip under each purlin: the studs clamp the sheet there.",
    "Expansion: each rail purlin is fixed at C1 and C2, the two studs in front of the door line (round 16 holes, nuts tight); the wall purlins at C2. Every other stud goes through a 16 x 46 slot (36 toward the door, 10 toward the rear) under a 30 OD washer and an all-metal lock nut, snugged then backed off a quarter turn: the purlin slides, held down with about 0.5 play, and may lift up to about 1 mm near the first and last three studs when hot, which is normal. Never tighten the slotted nuts or fit bigger washers. The purlins grow toward the rear only, about 22 at C21 at 180 C; the rear closer rides free with them.",
    f"Edge purlins (L1, L8) are bolted to the beam top flange with one M10 x {EDGE_BOLT_L} per bay through the outer half of the flange. Drill the purlin 13 on the bench, lay it and mark the sheet through it, lift it off, drill 11 through the sheet and beam flange, then bolt. The nut goes on from outside the platform.",
    f"Rails: all four are V rails, two per rack, each on a 180 x 10 base plate with a 30 x 8 runner welded under it, right over the purlin web. The square-cut angle stands on its inner toe corners: rail top about {Z_V:.0f}, 385 to 387 with the toe radius (measure the first one). Shop welds: runner first, then the rail (50 at 200 filling the groove at both toes, one within 10 of every rail end), then the end stops (6 fillet). End stop top {Z_PLT + STOP['leg']:.0f} must be at least 10 above the wheel axle (groove-root radius 50 or less), else use 150 x 100 x 10, 150 leg up (top {Z_PLT + 150:.0f}), and check the rack frame clears {Z_PLT + 150:.0f}; design force at least 10 kN per stop at axle height, for the engineer to confirm. Give the V wheels on one side of each rack 3 mm of side float.",
    f"Base plates: M10 x 40 bolts into steel rivnuts in the purlin top flange, with a 30 OD washer and a {SPACER} mm spacer, {BASE_BOLT_Y} off the rail line on the flange side, 50 from each plate end (A8b: the last at x = {STOP['x'] - 30:g}, clear of the end stop), at most 500 apart, threadlocker rated 230 C or more. Hot plates: middle bolt in a round 13 hole (fixed), the rest in 17 x 30 slots with a sleeve. Gaps: 12 at x = 6000, 15 at the door line. Mark the rivnuts from the finished plate, level on 8 packers and clamped: 13 transfer punch in the round holes, a centring slug in the slots. Set the rivnuts before the soft roll; at bolting every sleeve within +/-1 of its slot centre.",
    "Insulation: the rigid slab will not go past the purlin lips. Fill the inside of each C with soft unfaced stone-wool roll first (N2), then cut the rigid slab (N1, thickness tolerance -1/+3 or tighter) square to fit against the lips. Slab top never proud of the purlin tops, 0 to 5 below is fine: check with a straightedge and shave proud spots.",
    "Noggins: where a noggin meets the open side of a C purlin, cope that end (sheet 08) and cleat it to the purlin web: 2 screws per leg (F3c, 12-24 x 22 #4 point) on one line 32 from the heel. Fit the x = -200 row before the x = 0 row. Where two cleats sit back to back on one web, clamp them and drive 2 long screws (F3e) through all three from the wider bay (the 740 side at L2 and L7). On outside faces the cleat screws go in from outside (wafer heads).",
    "Heat: the purlin webs cross the insulation, so this floor loses a few kW more than one on insulating blocks (roughly 4 to 6 kW at 180 C). The bottom of each purlin runs warm and so will the slab under the frame. That is fine for concrete.",
    f"The floor pans are loose: never screw or seal them down. Their long edges tuck under the rail base plates in the 8 mm slot beside the runner: {BASE_W / 2 - PAN_GAP:g} on the web side, {BASE_W / 2 - PAN_GAP_B:g} on the bolt side (6 clear of the spacers). They start at x = {PANX0:g}, 14 onto the front closer's flat: lay each run's front piece to a line. Outer runs: the first piece is notched at the front wall (S5a) and each upper piece's last 50 is notched {PAN_LAP_TRIM} in from the upstand face. Do not walk on the 1.2 sheet between PFCs.",
    f"Walls: the side walls stand loose in a 1.2 galv base track (S12) screwed to the wall purlins, on a 550 C glass-fibre gasket. The side tracks and gasket run 50 past the rear wall (to x = {TRACK['side_x1']}), in two {TRACK['joint']} lengths butted at x = {TRACK['joint']}: at the rear wall the oven and floor move up to about 10 to 20 relative to each other, either way. The front wall beside the doors is screwed to the floor and the track: the oven's fixed point. The rear track is screwed to the rear panel only. Notch the rear outer insulation round the side-track ends; keep the rear cladding 25 clear of the floor's rear end.",
    "Apron: two rows of noggins and 6 mm chequer plate between the rail purlins in front of the doors. Outside the outer rail purlins the apron drops 200 to the sheet: your runway or a guard goes there. Touch up cut and welded galvanising with zinc-rich paint.",
]


def conn_rows():
    rows = []
    for c in _parts.CONNS:
        qty = _parts.conn_qty(_DB, c)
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
        w.writerow(["", "Stock to order", "", "Qty", "", ""])
        for item, q in ORDER:
            w.writerow(["", item, "", q, "", ""])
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
