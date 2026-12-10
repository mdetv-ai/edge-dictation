"""Oven floor platform - construction plan set (floor only).
Generates to-scale SVG sheets, an A3 print HTML, a cutting-list CSV and JSON for the web page.
All dimensions in mm. x = along the oven from the door line (outside face of the front wall panel),
y = across from the oven centreline, z = up from the slab (top of shims).
"""
import json, math, os, sys, csv

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- geometry (rev B: ladder frame + purlin frame)
X0, X1 = -700, 11300            # I-beams
XT = -200                       # front edge of the insulated box
EDGE = 2175                     # half platform width (4350)
BEAM_C = 2112.5                 # I-beam centres (4225), flush with platform edge
PFC_HALF = 2045                 # PFC cross member half length (4090)
PFCX = [X0 + 600 * k for k in range(21)]
VR, FR = [-1200, -200, 200, 1200], []
RAILS = sorted(VR + FR)
Z_B, Z_S = 125, 126             # top of beams/PFC, top of 1.2 sheet
PD, PB, PL = 203, 76, 20        # C200 purlin depth, flange, lip
Z_P = Z_S + PD                  # 329 top of purlins / rockwool
Z_PAN, Z_PLB, Z_PLT = Z_P + 3, Z_P + 4, Z_P + 14
Z_V, Z_F = Z_PLT + 35, Z_PLT + 25
# lengthwise purlins: (web y, flange direction, x0, x1, name, gauge)
LONG = [(-EDGE, 1, XT, X1, "edge", "1.9"), (-1950, 1, XT, X1, "wall", "1.9"), (-1200, -1, X0, X1, "rail", "2.4"), (-200, -1, X0, X1, "rail", "2.4"),
        (200, 1, X0, X1, "rail", "2.4"), (1200, 1, X0, X1, "rail", "2.4"), (1950, -1, XT, X1, "wall", "1.9"), (EDGE, -1, XT, X1, "edge", "1.9")]
WEBS = [l[0] for l in LONG]
# cross noggins: (web x, flange direction, first/last web index, name)
NOG = [(X0, 1, 2, 5, "apron front"), (-450, 1, 2, 5, "apron middle"), (XT, 1, 0, 7, "front closer"), (0, 1, 1, 6, "under front wall"), (11100, -1, 1, 6, "under rear wall"), (X1, -1, 0, 7, "rear closer")]
HOT0, HOT1, COLD1 = 12, 10900, -3
PANX0, PANX1 = -100, 11046
PANS = [(-1897, -1242.5), (-1157.5, -242.5), (-157.5, 157.5), (242.5, 1157.5), (1242.5, 1897)]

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
        s.e.append(f'<text x="{x:.1f}" y="{y:.1f}" class="{c}" font-size="{s.f(mm):.1f}" text-anchor="{a}"{r}>{txt}</text>')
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


def plan_frame():
    d = D(40)
    plan_base(d)
    for c in (-BEAM_C, BEAM_C):
        d.rect(X0, -(c - 62.5), X1, -(c + 62.5), "steel"); d.line(X0, -c, X1, -c, "o n")
    for i, x in enumerate(PFCX):
        a, b = (x, x + 65) if i < 20 else (x - 65, x)
        d.rect(a, -PFC_HALF, b, PFC_HALF, "pur")
        for sg in (-1, 1):
            d.rect(a - 8 if i < 20 else b, -sg * (PFC_HALF - 90), a if i < 20 else b + 8, -sg * (PFC_HALF + 62), "rail n")
        d.text((a + b) / 2, EDGE + d.f(3.2 if i % 2 else 5.6), f"C{i+1}", 1.9, "tb", "middle")
    for c in (-BEAM_C, BEAM_C):
        for k in range(7):
            d.circ(X0 + 300 + k * 1900, -(c + 45 * (1 if k % 2 else -1)), 14, "rail n")
    for i, x in enumerate(PFCX):
        d.circ(x + (32 if i < 20 else -32), 0, 14, "rail n")
    top = -EDGE - d.f(6)
    d.hdim(X0, PFCX[1], top, "600", ext=-EDGE); d.hdim(PFCX[1], X1, top, "19 MORE SPACES AT 600 = 11400")
    d.hdim(X0, X1, top - d.f(6), "12000 I-BEAMS")
    r = X1 + d.f(7)
    d.vdim(r, -PFC_HALF, PFC_HALF, "4090 PFC CUT LENGTH", ext=X1)
    d.vdim(r + d.f(6), -EDGE, EDGE, "4350 OUT TO OUT OF BEAMS", ext=X1)
    d.vdim(X0 - d.f(5), -BEAM_C, BEAM_C, "4225 BEAM CENTRES", ext=X0)
    d.text(X0 - d.f(11), 0, "DOOR END", 2.6, "tb", "middle", rot=-90)
    d.lead(PFCX[7] + 32, 900, PFCX[7] + 300, 1300, "125 PFC cross member, toes to the rear, 21 off (C1-C21).|C21 turned round so its back is flush with the beam ends", 2.2)
    d.lead(PFCX[4], -(PFC_HALF - 20), PFCX[4] + 300, -1500, "End cleat each end: 150 x 90 x 8 angle, 2 x M12 to PFC web, 2 x M12 to beam web (or weld)", 2.2)
    d.lead(X0 + 300 + 3 * 1900, -BEAM_C + 45, 6300, -EDGE - d.f(3), "M12 chemical anchor: 7 per beam, 1 per PFC at mid-length", 2.2)
    d.lead(9000, BEAM_C, 8200, 1700, "125 x 125 I-beam (existing)", 2.2, "end")
    return d.svg((X0 - d.f(16), -EDGE - d.f(16), (X1 - X0) + d.f(34), 2 * EDGE + d.f(26)), "Base frame plan")


def plan_sheet():
    d = D(40)
    plan_base(d, False)
    rows = [(-EDGE, -925), (-965, 285), (245, 1495), (1455, EDGE)]
    for j, (ya, yb) in enumerate(rows):
        for k in range(4):
            d.rect(X0 + 3000 * k, -ya, X0 + 3000 * (k + 1), -yb, "galv")
    for x in PFCX:
        d.line(x + 32, -EDGE, x + 32, EDGE, "hid n")
    top = -EDGE - d.f(6)
    for k in range(4):
        d.hdim(X0 + 3000 * k, X0 + 3000 * (k + 1), top, "3000", ext=-EDGE)
    r = X1 + d.f(6)
    for (ya, yb), nm in zip(rows, ["1250", "1250", "1250", "720 CUT"]):
        d.vdim(r, -ya, -yb, nm, 2.0, ext=X1)
    d.lead(X0 + 3000, 600, X0 + 3400, 880, "End joints butt on a PFC (C6, C11, C16)", 2.2)
    d.lead(5000, -265, 5400, -560, "Side laps 40, upper sheet toward the rear, screws at 300", 2.2)
    d.lead(8000, -1800, 8300, -1560, "1.2 galv sheet 1250 x 3000: 12 full + 4 cut to 720 wide", 2.2)
    return d.svg((X0 - d.f(8), -EDGE - d.f(10), (X1 - X0) + d.f(26), 2 * EDGE + d.f(16)), "Sheet layout plan")


def plan_purlins():
    d = D(40)
    plan_base(d, True)
    d.rect(X0, -EDGE, X1, EDGE, "galv n")
    for x in PFCX:
        d.line(x + 32, -EDGE, x + 32, EDGE, "hid n")
    for w, dr, xa, xb, nm, g in LONG:
        d.rect(xa, -w, xb, -(w + dr * PB), "pur"); d.line(xa, -w, xb, -w, "o k")
    for x, dr, i0, i1, nm in NOG:
        for a, b in zip(WEBS[i0:i1], WEBS[i0 + 1:i1 + 1]):
            d.rect(x, -(a + 3), x + dr * PB, -(b - 3), "steel"); d.line(x, -(a + 3), x, -(b - 3), "o k")
    top = -EDGE - d.f(6)
    d.hdim(X0, XT, top, "500", ext=-EDGE); d.hdim(XT, 0, top, "200"); d.hdim(0, 11100, top, "11100 WALL NOGGIN TO WALL NOGGIN (WEB TO WEB)"); d.hdim(11100, X1, top, "200", ext=-EDGE)
    d.hdim(X0, X1, top - d.f(6), "12000 RAIL PURLINS")
    r = X1 + d.f(7)
    ys = WEBS
    for a, b in zip(ys[:-1], ys[1:]):
        d.vdim(r, -a, -b, None, 2.0, ext=X1)
    d.text(r + d.f(4), 0, "WEB TO WEB. RAIL LINES ARE A HOLD POINT (NOTE 2)", 2.1, "ta", "middle", rot=-90)
    d.lead(3000, 1200, 3300, 1560, "Rail purlin C200-24, web on the rail line, 12 000 long (4 off)", 2.2)
    d.lead(6000, 1950, 6300, 2330, "Wall purlin C200-19, web under the outside face of the wall (2 off)", 2.2)
    d.lead(8500, -EDGE, 8200, -2330, "Edge purlin C200-19, web flush with the platform edge (2 off)", 2.2, "end")
    d.lead(40, -700, 500, -640, "Noggins C200-19 between webs, cleated each end", 2.2)
    d.lead(PFCX[1] + 32, -1200, 900, -1560, "Rail purlins: tight M12 at C2 only.|Slotted holes at every other PFC", 2.2)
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
    for ya, yb in ((-1140, -260), (-140, 140), (260, 1140)):
        d.rect(X0, -ya, XT, -yb, "pur")
    d.lead(-450, 700, -200, 1560, "6 mm chequer plate infill on the apron (S9)", 2.2)
    for c in RAILS:
        d.rect(HOT0, -(c - 60), HOT1, -(c + 60), "steel"); d.rect(X0, -(c - 60), COLD1, -(c + 60), "steel")
        w = 12 if c in VR else 25
        d.rect(HOT0, -(c - w), HOT1, -(c + w), "rail"); d.rect(X0, -(c - w), COLD1, -(c + w), "rail")
        d.rect(HOT1 - 110, -(c - 50), HOT1 - 10, -(c + 50), "o k")
    top = -EDGE - d.f(6)
    for a, b_ in zip(joints[:-1], joints[1:]):
        d.hdim(a, b_, top, f"{b_ - a + (0 if a == PANX0 else 50):.0f} SHEET", ext=-EDGE)
    d.hdim(HOT0, HOT1, top - d.f(6), "10888 HOT RAIL AND BASE PLATE"); d.hdim(X0, COLD1, top - d.f(6), "697")
    r = X1 + d.f(6)
    for (y0, y1), nm in zip(PANS, ["OUTER 655 + 80 UP", "915", "315", "915", "OUTER 655 + 80 UP"]):
        d.vdim(r, -y0, -y1, nm, 1.9, ext=PANX1)
    d.lead(600, -200, 1500, -640, "V rail (50 x 50 x 6 angle, apex up) on all four rail lines: y = +/-200 and +/-1200", 2.2)
    d.lead(4, 200, 420, 700, "15 gap at the door line. Rails and base plates cut 45 deg in plan, set cold", 2.2)
    d.lead(HOT1 - 60, 1200, HOT1 - 500, 1620, "End stop bolted to rail", 2.2, "end")
    d.lead(PANX0 + 2975, 700, PANX0 + 3300, 430, "End laps 50, door-end sheet on top, not fixed together", 2.2)
    return d.svg((X0 - d.f(8), -EDGE - d.f(16), (X1 - X0) + d.f(30), 2 * EDGE + d.f(22)), "Floor pans and rails plan")


# ---------------------------------------------------------------- section across (y right, z up)
def Zs(z):
    return -z


def sect(d, ghost=True, fix=False):
    d.rect(-2450, Zs(0), 2450, Zs(-160), "slab")
    d.rect(-PFC_HALF, Zs(0), PFC_HALF, Zs(Z_B), "pur")
    d.line(-PFC_HALF, Zs(7.5), PFC_HALF, Zs(7.5), "o n"); d.line(-PFC_HALF, Zs(117.5), PFC_HALF, Zs(117.5), "o n")
    for c in (-BEAM_C, BEAM_C):
        d.poly([(c - 62.5, Zs(0)), (c + 62.5, Zs(0)), (c + 62.5, Zs(9)), (c + 3.25, Zs(9)), (c + 3.25, Zs(116)), (c + 62.5, Zs(116)),
                (c + 62.5, Zs(125)), (c - 62.5, Zs(125)), (c - 62.5, Zs(116)), (c - 3.25, Zs(116)), (c - 3.25, Zs(9)), (c - 62.5, Zs(9))], "steel")
        s_ = 1 if c > 0 else -1
        d.rect(c - s_ * 3.25, Zs(12), c - s_ * 160, Zs(112), "hid")
    d.rect(-EDGE, Zs(Z_B), EDGE, Zs(Z_S + 1), "galv k")
    d.rect(-EDGE + 3, Zs(Z_S + 1), EDGE - 3, Zs(Z_P), "wool")
    for w, dr, xa, xb, nm, g in LONG:
        d.poly([(w + py, Zs(Z_S + 1 + pz)) for py, pz in cpts(PB, PD - 1, 3, PL, dr)], "steel")
        if fix:
            a = w + dr * 38
            d.rect(a - 6, Zs(Z_B - 14), a + 6, Zs(Z_S + 14), "steel n")
    for y0, y1 in PANS:
        d.rect(y0, Zs(Z_P), y1, Zs(Z_PAN), "galv k")
    for sg in (-1, 1):
        a, b = sorted((sg * 1894, sg * 1897)); d.rect(a, Zs(Z_PAN), b, Zs(Z_P + 80), "galv")
    for c in RAILS:
        d.rect(c - 60, Zs(Z_PLB), c + 60, Zs(Z_PLT), "steel")
        if c in VR:
            d.poly([(c - 35.4, Zs(Z_PLT)), (c, Zs(Z_V)), (c + 35.4, Zs(Z_PLT)), (c + 27, Zs(Z_PLT)), (c, Zs(Z_V - 8.5)), (c - 27, Zs(Z_PLT))], "rail")
        else:
            d.rect(c - 25, Zs(Z_PLT), c + 25, Zs(Z_F), "rail")
        if fix:
            dr = [l[1] for l in LONG if l[0] == c][0]
            a = c + dr * 32
            d.rect(a - 5, Zs(Z_P - 14), a + 5, Zs(Z_PLT + 7), "steel n"); d.rect(a - 15, Zs(Z_P), a + 15, Zs(Z_PLB), "steel n")
    if ghost:
        for sg in (-1, 1):
            a, b = sorted((sg * 1900, sg * 1950)); d.rect(a, Zs(Z_P), b, Zs(820), "gh")
            a, b = sorted((sg * 1950, sg * 2150)); d.rect(a, Zs(Z_P), b, Zs(820), "gh")
    if fix:
        for sg in (-1, 1):
            for o in (-45, 45):
                d.rect(sg * BEAM_C + o - 6, Zs(-110), sg * BEAM_C + o + 6, Zs(18), "steel n")


def section_aa():
    d = D(20)
    sect(d)
    b = Zs(-160) + d.f(7)
    d.hdim(-EDGE, EDGE, b + d.f(6), "4350 PLATFORM", ext=Zs(0))
    for a, c in zip(WEBS[:-1], WEBS[1:]):
        d.hdim(a, c, b, None, ext=Zs(-160))
    d.text(0, b + d.f(3.2), "PURLIN WEBS", 2.0, "dt", "middle")
    d.hdim(-1897, 1897, Zs(700), "3794 BETWEEN PAN UPSTANDS (3800 INTERNAL)", ext=Zs(Z_P + 90))
    lv = [(0, "0 SLAB / SHIMS"), (Z_B, "125 TOP OF BEAMS AND PFC"), (Z_P, "329 TOP OF PURLINS"), (Z_PAN, "332 FLOOR (TOP OF PANS)"),
          (Z_V, f"{Z_V} TOP OF V RAILS")]
    x = 2450 + d.f(4)
    for i, (z, t) in enumerate(lv):
        ty = Zs(-60 + i * 120)
        d.line(2200 if z <= Z_B else (2180 if z < Z_PAN + 5 and z > Z_B else 1260), Zs(z), x, Zs(z), "dim n"); d.line(x, Zs(z), x + d.f(3), ty, "dim n")
        d.text(x + d.f(4), ty + d.f(0.8), t, 2.2, "dt")
    d.lead(-1200, Zs(Z_V), -1500, Zs(560), "V rail|y = -1200", 2.3, "end"); d.lead(-200, Zs(Z_V), -520, Zs(560), "V rail|y = -200", 2.3, "end")
    d.lead(200, Zs(Z_V), 330, Zs(560), "V rail|y = +200", 2.3); d.lead(1200, Zs(Z_V), 1330, Zs(560), "V rail|y = +1200", 2.3)
    d.lead(700, Zs(230), 620, Zs(-520), "Rockwool 2 x 100 between purlins", 2.3, "end"); d.lead(-700, Zs(Z_PAN), -760, Zs(480), "Loose floor pan 3.0 galv", 2.3, "end")
    d.lead(-1500, Zs(60), -1560, Zs(-520), "125 PFC cross member (section on a PFC)", 2.3)
    d.lead(1950, Zs(640), 1700, Zs(760), "Oven wall and outer insulation (later, shown dashed)", 2.3, "end")
    return d.svg((-2450 - d.f(8), Zs(820) - d.f(4), 4900 + d.f(62), 820 + 160 + d.f(26)), "Section A-A across the floor")


def detail_wall():
    d = D(5)
    sect(d, True, True)
    d.vdim(1700, Zs(Z_S), Zs(Z_P), "203 PURLIN", ext=1780); d.vdim(1700, Zs(0), Zs(Z_B), "125", ext=1780)
    d.hdim(1950, EDGE, Zs(430), "225"); d.hdim(1874, 1950, Zs(470), "76")
    R = 2230
    d.lead(1948, Zs(250), R, Zs(290), "Wall purlin C200-19, web under the|outside face of the wall panel", 2.4)
    d.lead(EDGE - 2, Zs(220), R, Zs(215), "Edge purlin C200-19 closes the box", 2.4)
    d.lead(2060, Zs(250), R, Zs(160), "Rockwool under the outer insulation", 2.4)
    d.lead(1950 - 40, Zs(200), 1700, Zs(300), "Soft wool roll inside each C", 2.4, "end")
    d.lead(EDGE - 38, Zs(Z_S + 6), R, Zs(105), "Edge purlin screwed to beam flange at 600", 2.4)
    d.lead(BEAM_C + 45, Zs(-60), R, Zs(-80), "M12 chemical anchor", 2.4)
    d.lead(1950 - 38, Zs(Z_S + 6), 1700, Zs(60), "M12 into PFC flange,|slot in purlin", 2.4, "end")
    d.lead(BEAM_C - 80, Zs(60), 1700, Zs(-60), "End cleat, PFC to beam web", 2.4, "end")
    d.lead(1895, Zs(Z_P + 60), 1700, Zs(520), "Pan upstand 80", 2.4, "end")
    d.lead(1600, Zs(Z_PAN), 1700, Zs(420), "Loose pan", 2.4, "end")
    d.lead(1500, Zs(Z_S), 1700, Zs(180), "1.2 sheet", 2.4, "end")
    return d.svg((1480, Zs(560), 1240, 560 + 170), "Detail 1 - wall base and platform edge")


def detail_rail(c, name):
    d = D(5)
    sect(d, False, True)
    dr = [l[1] for l in LONG if l[0] == c][0]
    d.hdim(c - 60, c + 60, Zs(420), "120 BASE PLATE")
    d.vdim(c - 190, Zs(Z_S), Zs(Z_P), "203", ext=c - 10)
    R = c + 215
    top = Z_V if c in VR else Z_F
    d.lead(c + 5, Zs(top - 6), R, Zs(430), ("50 x 50 x 6 angle, apex up," if c in VR else "50 x 25 flat bar,") + "|stitch welded to base plate", 2.4)
    d.lead(c + 45, Zs(Z_PLT - 5), R, Zs(365), "120 x 10 base plate, centred on the purlin web", 2.4)
    d.lead(c + dr * 32, Zs(Z_PLB - 2), R, Zs(315), "M10 into rivnut in the purlin flange at 500 c/c,|4 mm spacer: pan edge slides in the slot", 2.4)
    d.lead(c + 1, Zs(230), R, Zs(240), "Rail purlin C200-24. Wheel load goes|straight down the web", 2.4)
    d.lead(c + dr * 38, Zs(Z_S + 6), R, Zs(175), "M12 to PFC flange through the sheet.|Slotted hole in the purlin (tight at C2 only)", 2.4)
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
    d.rect(xa, Zs(Z_B), xb, Zs(Z_S + 1), "galv k")
    d.rect(XT, Zs(Z_S + 1), xb, Zs(Z_P), "wool")
    d.rect(xa, Zs(Z_S + 1), xb, Zs(Z_P), "pur"); d.line(xa, Zs(Z_S + 4), xb, Zs(Z_S + 4), "o n"); d.line(xa, Zs(Z_P - 3), xb, Zs(Z_P - 3), "o n")
    for x, dr in ((XT, 1), (0, 1)):
        d.poly([(x + px, Zs(Z_S + 1 + pz)) for px, pz in cpts(PB, PD - 1, 3, PL, dr)], "hid")
    d.rect(HOT0, Zs(Z_PLB), xb, Zs(Z_PLT), "steel"); d.rect(HOT0, Zs(Z_PLT), xb, Zs(Z_V), "rail")
    d.rect(xa, Zs(Z_PLB), COLD1, Zs(Z_PLT), "steel"); d.rect(xa, Zs(Z_PLT), COLD1, Zs(Z_V), "rail")
    for x, tight in ((-68, True), (532, False)):
        d.rect(x - 6, Zs(Z_B - 14), x + 6, Zs(Z_S + 14), "steel n")
    d.rect(-200, Zs(Z_V + 15), 50, Zs(800), "gh"); d.line(0, Zs(Z_V + 15), 0, Zs(800), "gh")
    d.text(-190, Zs(730), "DOOR (CLOSED), 50 PANEL + 200 ADDED", 2.3)
    d.text(-700, Zs(620), "OUTSIDE (COLD)", 3, "tb"); d.text(300, Zs(620), "INSIDE OVEN (HOT)", 3, "tb")
    d.hdim(COLD1, HOT0, Zs(Z_V + 50), "15", ext=Zs(Z_V))
    b = Zs(-140) + d.f(6)
    d.hdim(-700, -100, b, "600", ext=Zs(0)); d.hdim(-100, 500, b, "600", ext=Zs(0)); d.hdim(-100, 0, b + d.f(5), "100 TO DOOR LINE", ext=Zs(0))
    d.lead(-450, Zs(230), -760, Zs(520), "Rail purlin runs straight through the door line,|12 000 in one length", 2.3)
    d.lead(-68, Zs(Z_S + 8), -330, Zs(-250), "Tight M12 at C2: the fixed point.|Purlin grows toward the rear from here", 2.3, "end")
    d.lead(532, Zs(Z_S + 8), 380, Zs(-250), "Slotted hole, nut snug, at every other PFC", 2.3)
    d.lead(-170, Zs(250), -330, Zs(450), "Front closer noggin (dashed, behind)", 2.3, "end")
    d.lead(40, Zs(280), 250, Zs(520), "Noggin under the front wall and doorway", 2.3)
    d.lead(300, Zs(Z_PLT + 10), 420, Zs(450), "Hot rail starts 12 inside the door line", 2.3)
    return d.svg((xa - d.f(4), Zs(800) - d.f(3), xb - xa + d.f(10), 800 + 140 + d.f(32)), "Detail 3 - door threshold, long section on a rail purlin")


def fab():
    d = D(6)
    # PFC end cleat (plan view)
    x = 0
    d.rect(x, 0, x + 6.5, 260, "steel"); d.rect(x + 6.5, 60, x + 62.5, 69, "steel n"); d.rect(x + 6.5, 251, x + 62.5, 260, "hid")
    d.poly([(x + 6.5, 100), (x + 156.5, 100), (x + 156.5, 108), (x + 14.5, 108), (x + 14.5, 190), (x + 6.5, 190)], "rail")
    d.rect(x + 67, 108, x + 330, 113, "pur"); d.rect(x + 67, 108, x + 330, 173, "o")
    for bx in (x + 95, x + 135):
        d.circ(bx, 104, 5, "o k")
    d.text(x + 180, 150, "PFC", 2.2, "tb"); d.text(x - 10, 40, "BEAM WEB", 2.0, "t")
    d.hdim(x + 6.5, x + 67, 230, "60")
    d.text(x - 20, 330, "PFC END CLEAT - 42 off", 2.6, "tb")
    d.text(x - 20, 370, "150 x 90 x 8 angle, 100 long.", 2.2); d.text(x - 20, 400, "150 leg to the PFC web (2 x M12),", 2.2); d.text(x - 20, 430, "90 leg to the beam web (2 x M12).", 2.2)
    # slotted hole
    x = 520
    d.rect(x, 80, x + 300, 156, "pur")
    d.e.append(f'<rect x="{x+130:.1f}" y="111" width="40" height="14" rx="7" class="o k"/>')
    d.hdim(x + 130, x + 170, 60, "40"); d.vdim(x - 30, 111, 125, "14")
    d.text(x, 330, "SLOT IN PURLIN BOTTOM FLANGE", 2.6, "tb")
    d.text(x, 370, "14 x 40 slots, long way along the purlin,", 2.2); d.text(x, 400, "at every PFC crossing except C2.", 2.2); d.text(x, 430, "Round 14 hole at C2. 30 OD washers, nut snug.", 2.2)
    # noggin end cope (side view of noggin end meeting the open side of a purlin)
    x = 1000
    d.rect(x, 0, x + 3, 203, "steel")
    d.rect(x + 3, 0, x + 79, 2.4, "steel"); d.rect(x + 3, 200.6, x + 79, 203, "steel")
    d.rect(x + 76.6, 2.4, x + 79, 20, "steel"); d.rect(x + 76.6, 183, x + 79, 200.6, "steel")
    d.poly([(x + 5, 24), (x + 85, 24), (x + 85, 0), (x + 330, 0), (x + 330, 203), (x + 85, 203), (x + 85, 179), (x + 5, 179)], "pur")
    d.line(x + 85, 0, x + 85, 203, "hid")
    d.hdim(x + 5, x + 85, -30, "80 COPE"); d.vdim(x + 360, 24, 179, "155")
    d.text(x + 140, 110, "NOGGIN", 2.2, "tb")
    d.text(x - 20, 330, "NOGGIN END COPE", 2.6, "tb")
    d.text(x - 20, 370, "Where a noggin meets the open side of a", 2.2); d.text(x - 20, 400, "purlin, cut its flanges off 80 back and trim", 2.2); d.text(x - 20, 430, "the web to 155 high so it slides past the lips.", 2.2)
    d.text(x - 20, 460, "Fix with a 50x50x3 cleat, 4 screws each leg.", 2.2)
    # rail joint plan
    x = 1500
    d.poly([(x, 0), (x + 150, 0), (x + 250, 100), (x, 100)], "steel"); d.poly([(x + 171, 0), (x + 420, 0), (x + 420, 100), (x + 271, 100)], "steel")
    d.poly([(x, 38), (x + 188, 38), (x + 212, 62), (x, 62)], "rail"); d.poly([(x + 209, 38), (x + 420, 38), (x + 420, 62), (x + 233, 62)], "rail")
    d.text(x + 20, -20, "COLD", 2.2, "tb"); d.text(x + 330, -20, "HOT", 2.2, "tb")
    d.hdim(x + 150, x + 171, 130, "15 SQUARE")
    d.text(x, 330, "RAIL JOINT AT THE DOOR - plan", 2.6, "tb")
    d.text(x, 370, "Cut both rails and base plates at 45 deg.", 2.2); d.text(x, 400, "Set the 15 gap with everything cold.", 2.2); d.text(x, 430, "It closes to about 14 when hot.", 2.2)
    return d.svg((-120, -90, 2200, 560), "Fabricated parts and fixing details")


# ---------------------------------------------------------------- schedules
def setting_table():
    rows = []
    for i, (w, dr, xa, xb, nm, g) in enumerate(LONG):
        rows.append((f"L{i+1}", f"{w:g}", "toward +y" if dr > 0 else "toward -y", f"C200-{g.replace('.', '')}", f"{xb - xa:g}", f"{xa:g} to {xb:g}",
                     {"edge": "edge of platform", "wall": "under side wall", "rail": "under V rail"}[nm]))
    return rows


def nog_lengths():
    out = {}
    for x, dr, i0, i1, nm in NOG:
        for a, b in zip(WEBS[i0:i1], WEBS[i0 + 1:i1 + 1]):
            L = round(b - a - 6)
            out[L] = out.get(L, 0) + 1
    return out


NL = nog_lengths()
CUT = [
    ("A1", "125 x 125 I-beam", 12000, 2, "Side beams (existing, no cut)", "have"),
    ("A2", "125 PFC (125 x 65)", 4090, 21, "Cross members C1-C21", "8 x 12 m (cut 2 per length... see note) or 21 cut to length"),
    ("A3", "150 x 90 x 8 angle", 100, 42, "PFC end cleats", "1 x 6 m"),
    ("A4", "C200-24 purlin", 12000, 4, "Rail purlins L3-L6", "4 x 12 m"),
    ("A5", "C200-19 purlin", 11500, 4, "Wall purlins L2, L7 and edge purlins L1, L8", "4 x 11.5 m"),
] + [(f"A6{chr(97+i)}", "C200-19 purlin", L, q, "Noggins, web to web less 6. Cope the ends that meet an open C", "") for i, (L, q) in enumerate(sorted(NL.items(), reverse=True))] + [
    ("A7", "50 x 50 x 3 angle", 150, 60, "Noggin cleats, 2 per noggin", "2 x 6 m"),
    ("A8a", "120 x 10 flat", 6000, 4, "Hot rail base plate, door end", "8 x 6 m"),
    ("A8b", "120 x 10 flat", 4888, 4, "Hot rail base plate, rear end", ""),
    ("A8c", "120 x 10 flat", 697, 4, "Cold rail base plate", ""),
    ("A9a", "50 x 50 x 6 angle", 6000, 4, "Hot V rail, door end", "8 x 6 m"),
    ("A9b", "50 x 50 x 6 angle", 4888, 4, "Hot V rail, rear end", ""),
    ("A9c", "50 x 50 x 6 angle", 697, 4, "Cold V rail", ""),
    ("A10", "75 x 75 x 8 angle", 100, 4, "Rail end stops", "1 x 0.5 m"),
]
CUT[1] = ("A2", "125 PFC (125 x 65)", 4090, 21, "Cross members C1-C21", "21 cut to length (or 11 x 9 m, 2 per length)")
SHEET = [
    ("S1", "1.2 mm galv sheet", "1250 x 3000 (full)", 12, "Sheet over the base frame"),
    ("S2", "1.2 mm galv sheet", "720 x 3000 (cut from 1250 x 3000)", 4, "Last row of the sheet layout"),
    ("S3", "3.0 mm galv sheet", "735 girth x 3000 (655 flat + 80 upstand)", 6, "Outer floor pans"),
    ("S4", "3.0 mm galv sheet", "735 girth x 2296", 2, "Outer floor pans, rear end"),
    ("S5", "3.0 mm galv sheet", "915 x 3000", 6, "Middle floor pans"),
    ("S6", "3.0 mm galv sheet", "915 x 2296", 2, "Middle floor pans, rear end"),
    ("S7", "3.0 mm galv sheet", "315 x 3000", 3, "Centre floor pans"),
    ("S8", "3.0 mm galv sheet", "315 x 2296", 1, "Centre floor pan, rear end"),
    ("S9", "6 mm chequer plate", "880 x 495 (2 off), 280 x 495 (1 off)", 3, "Apron infill between the rail purlins, drops onto the apron noggins"),
]
INSUL = [
    ("N1", "Rockwool slab 100 mm, 140 kg/m3 or denser", "100 m2", "Two layers over about 49 m2, joints staggered. Cut square to fit between purlins: web to web on the closed side, lip to web on the open side"),
    ("N2", "Soft stone-wool roll, unfaced, 50 mm, about 40 kg/m3", "35 m2", "Fill for inside the C of every purlin and noggin (about 108 m). Cut 200 wide strips, fold double and push in past the lips before the slab goes down"),
]
FIX = [
    ("F1", "M12 x 40 bolt, grade 8.8 galv, nut, 2 washers", 300, "PFC end cleats (168), rail and wall purlins to PFCs (124). 14 mm holes"),
    ("F1a", "M12 heavy flat washer, 30 OD x 3", 130, "Under every purlin-to-PFC bolt head, over the slot"),
    ("F1b", "M12 all-metal lock nut (prevailing torque)", 130, "Every purlin-to-PFC bolt: snug, back off a quarter turn, lock"),
    ("F2", "M12 x 160 chemical anchor stud, nut, washer + resin", 36, "7 per I-beam, 1 per PFC at mid-length"),
    ("F3a", "12-24 x 25 wafer-head self-drilling screw, heavy-section point (drills to 12 mm steel), class 4 galv", 650, "1.2 sheet to PFC flanges at 300 c/c. Low head (about 2.5 mm) so purlins and rockwool sit flat. Keep out of the 80 mm strip where each purlin lands"),
    ("F3b", "10g-16 x 16 wafer-head self-drilling stitching screw, class 4 galv", 300, "1.2 sheet side laps at 300 c/c"),
    ("F3c", "12g-14 x 20 hex self-drilling screw, class 4", 500, "Noggin cleats (8 per noggin), chequer plate corners"),
    ("F4", "12-24 x 32 Series 500 self-drilling screw", 50, "Edge purlins to I-beam top flange at 600 c/c"),
    ("F5", "M10 x 35 bolt + M10 steel rivnut + 4 mm spacer washer", 100, "Rail base plates to purlin top flange at 500 c/c"),
    ("F6", "M10 x 30 bolt, nut, washers", 8, "Rail end stops"),
    ("F7", "Steel shim packs 75 x 75 (1, 2, 5 mm) + non-shrink grout", "as needed", "Under beams and PFCs at anchors"),
    ("F8", "High-temp silicone, 260 C+", "8 tubes", "Pan upstands, sheet joints at the platform edge"),
]
ORDER = [("125 PFC, cut 4090", 21), ("150 x 90 x 8 angle x 6 m", 1), ("C200-24 purlin x 12 m", 4), ("C200-19 purlin x 11.5 m", 4), ("C200-19 purlin x 6 m (noggins)", 4),
         ("50 x 50 x 3 angle x 6 m", 2), ("120 x 10 flat x 6 m", 8), ("50 x 50 x 6 angle x 6 m", 8),
         ("1.2 galv sheet 1250 x 3000", 16), ("3.0 galv sheet 1500 x 3000", 8), ("3.0 galv sheet 1200 x 3000", 4), ("6 mm chequer plate 1200 x 2400", 1), ("Rockwool 100 mm slab, m2", 100), ("Soft stone-wool roll 50 mm, unfaced, m2", 35)]
LEVELS = [("Top of I-beams and PFC cross members", Z_B), ("Top of 1.2 sheet", "126"), ("Top of purlins and rockwool", Z_P), ("Floor (top of pans)", Z_PAN),
          ("Top of V rails", Z_V)]
NOTES = [
    "Concept design, not checked by a structural engineer. Have the layout checked against your real rack loads before loading it. Rough checks allow about 1 t per wheel on the C200-24 rail purlins.",
    "HOLD POINT - rail lines. The four rail purlins are drawn with their webs on y = +/-200 and +/-1200. All four rails are V rails. Confirm your rack wheel spacing before drilling the PFCs for them. The base frame and sheet do not depend on it.",
    "HOLD POINT - door posts. RDM's door posts land on the front wall noggin. Confirm their positions and the door weight with RDM, then add a short C200 stiffener under each post.",
    "Datum for levels is the underside of the I-beams and PFCs after shimming. Everything sits on the slab. Shim the whole frame level to +/-2 mm before fixing the sheet.",
    "x is measured from the door line: the outside face of the oven's front wall panel. The beams start 700 in front of it. y is measured from the oven centreline.",
    "Heat: the purlins cross the insulation, so this build loses roughly 4 to 6 kW more than a floor on insulating blocks. The bottom of each purlin runs warm and so will the slab under the frame. That is fine for concrete.",
    "Expansion: each rail purlin has one tight bolt, at C2 next to the door line. Every other purlin-to-PFC bolt goes through a 14 x 40 slot with a 30 OD washer and the nut snug, so the purlins can grow toward the rear. Hot on top and cooler underneath, the purlins also try to bow upward: these bolts hold them flat, the end two bolts on each purlin hardest. Use bolts everywhere on the purlins, never screws.",
    "Rails: all four are V rails, two per rack, as instructed. A hot rack grows about 2 mm across a 1 m wheel spacing while the rails stay put, so give the V wheels on one side of each rack 3 mm of side float on their axles.",
    "Insulation: the rigid slab will not go past the purlin lips. Fill the inside of each C with soft unfaced stone-wool roll first (N2), then cut the rigid slab square to fit up against the lips.",
    "Noggins: where a noggin meets the open side of a C purlin, its flanges and full-height web will not pass the lips. Cope that end (sheet 07) and cleat it to the purlin web.",
    "Apron: two rows of noggins and 6 mm chequer plate fill between the rail purlins in front of the doors. Outside the outer rail purlins the apron drops 200 to the sheet: your runway or a guard goes there.",
    "Do not walk on the 1.2 sheet between PFCs. It dents. Walk on the PFC lines or lay boards.",
    "Sheet screws are low-profile wafer heads (F3a, F3b), not hex heads, so the purlins and rockwool sit flat on the sheet. Keep sheet screws out of the 80 mm strip under each purlin: the purlin bolts clamp the sheet there.",
    "The floor pans are loose. Do not screw them down. Their long edges sit in the 4 mm slot under the rail base plates.",
    "Weld rails to base plates in the shop: 50 mm stitch welds at 200 centres, both sides, staggered. Touch up cut and welded galvanising with zinc-rich paint.",
    "Drill the rail base plates first, then use them as templates to fit the M10 rivnuts in the purlin top flanges. Measure and cut the noggins on site after the long purlins are bolted down.",
]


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
               "insul": INSUL, "fix": FIX, "notes": NOTES, "order": ORDER, "levels": LEVELS}, open(os.path.join(OUT, "plans.json"), "w"))
    csv_out(os.path.join(OUT, "oven-floor-cutting-list.csv"))
    for k, v in drawings.items():
        print(k, f'1:{v["sc"]}', f'{v["wmm"]:.0f} x {v["hmm"]:.0f} mm')
