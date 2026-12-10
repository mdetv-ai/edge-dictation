"""Oven floor platform - construction plan set (floor only).
Generates to-scale SVG sheets, an A3 print HTML, a cutting-list CSV and JSON for the web page.
All dimensions in mm. x = along the oven from the door line (outside face of the front wall panel),
y = across from the oven centreline, z = up from the slab (top of shims).
"""
import json, math, os, sys, csv

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- geometry
X0, X1 = -700, 11300            # beams / bearers
XT = -200                       # front edge of tray / insulated box
EDGE = 2175                     # half purlin length (4350)
WALL_C = 1925                   # H-beam centres (wall line)
VR, FR = [-200, 200], [-1200, 1200]
RAILS = sorted(VR + FR)
BLKX = [round(110 + (10790 - 110) / 19 * k) for k in range(20)]
PUR = [(-675, "apron"), (-175, "apron"), (-82.5, "front"), (-31.5, "front")] + [(x, "reg") for x in BLKX] + \
      [(11017.5, "rear"), (11068.5, "rear"), (11274, "end")]
Z_BEAM, Z_PUR, Z_TRAY = 125, 225, 227
Z_BLKB, Z_BLKT, Z_RHS = 230, 374, 377      # block bottom/top, RHS underside
Z_INS = 427                                 # top of insulation / RHS / underside of pans
Z_PAN, Z_PLB, Z_PLT = 430, 431, 441         # pan top, base plate bottom/top
Z_V, Z_F = 476, 466                         # rail running surfaces
SW0, SW1, FB0 = 1836, 1950, 1800            # wall strip and flat bar (each side)
HOT0, HOT1 = 12, 10900                      # hot rail + RHS
COLD_RHS1, COLD_RAIL1 = -126, -3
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
def plan_base(d, outline=True):
    if outline:
        d.rect(0, -1950, 11100, 1950, "gh")                 # oven panel outline
        d.rect(XT, -2150, X1, 2150, "gh")                   # outer insulation face
    d.line(X0 - 300, 0, X1 + 300, 0, "cl n")


def plan_frame():
    d = D(40)
    plan_base(d)
    for c in (-WALL_C, WALL_C):
        d.rect(X0, -(c - 62.5), X1, -(c + 62.5), "steel")
    for c in RAILS:
        d.rect(X0, -(c - 32.5), X1, -(c + 32.5), "steel")
    for i, (x, kind) in enumerate(PUR):
        d.rect(x - 25.5, -EDGE, x + 25.5, EDGE, "pur")
        if kind in ("reg", "apron"):
            for c in RAILS:
                d.rect(x - 20, -(c - 20), x + 20, -(c + 20), "steel n")
        d.text(x, EDGE + d.f(3.2 if i % 2 else 5.6), f"P{i+1}", 1.9, "tb", "middle")
    # anchors: 7 per member at 2 m c/c, alternating sides
    for c in [-WALL_C, WALL_C] + RAILS:
        for k in range(7):
            d.circ(X0 + 150 + k * 1950, -(c + (45 if abs(c) == WALL_C else 20) * (1 if k % 2 else -1)), 14, "rail n")
    top = -EDGE - d.f(6)
    d.hdim(X0, 0, top, "700", ext=-EDGE); d.hdim(0, 11100, top, "11100 OVEN (PANEL FACE TO PANEL FACE)"); d.hdim(11100, X1, top, "200", ext=-EDGE)
    d.hdim(X0, X1, top - d.f(6), "12000 BEAMS AND BEARERS")
    r = X1 + d.f(7)
    d.vdim(r, -EDGE, EDGE, "4350 PURLINS", ext=X1)
    d.vdim(r + d.f(6), -WALL_C, WALL_C, "3850 BEAM CENTRES", ext=X1)
    l = X0 - d.f(5)
    d.vdim(l, -1200, -200, "1000", ext=X0); d.vdim(l, -200, 200, "400", ext=X0); d.vdim(l, 200, 1200, "1000", ext=X0)
    d.text(l - d.f(5), 0, "BEARER / RAIL LINES - HOLD POINT, SEE NOTE 2", 2.1, "ta", "middle", rot=-90)
    d.text(-350, -40, "DOOR END", 2.6, "tb", "middle", rot=-90)
    d.lead(X0 + 150 + 3 * 1950, -WALL_C + 45, 6500, -EDGE - d.f(3), "M12 chemical anchor, 7 per member, alternate sides", 2.2)
    d.lead(BLKX[6], -1200, BLKX[6] + 250, 1650, "40 SHS web block inside purlin at each rail line (P1, P2, P5-P24)", 2.2)
    d.lead(5731, WALL_C, 4300, 1560, "125 x 125 H-beam (existing)", 2.2, "end")
    d.lead(3483 + 280, 200, 2700, 700, "125 PFC bearer x 4", 2.2, "end")
    return d.svg((X0 - d.f(22), -EDGE - d.f(16), (X1 - X0) + d.f(40), 2 * EDGE + d.f(26)), "Frame plan")


def plan_supports():
    d = D(40)
    plan_base(d, False)
    for x, kind in PUR:
        d.rect(x - 25.5, -EDGE, x + 25.5, EDGE, "hid n")
    d.rect(XT, -EDGE, X1, EDGE, "galv")
    # flat bars + strip
    for sg in (-1, 1):
        d.rect(-114, -sg * FB0, 11100, -sg * SW1, "steel")
        d.rect(-114, -sg * SW0, 11100, -sg * SW1, "blk")
    for xa, xb in ((-132, 18), (10968, 11118)):
        d.rect(xa, -FB0, xb, FB0, "steel")
    d.rect(-114, -SW0, 0, SW0, "blk"); d.rect(10986, -SW0, 11100, SW0, "blk")
    for c in RAILS:
        d.rect(HOT0, -(c - 37.5), HOT1, -(c + 37.5), "steel")
        d.rect(X0, -(c - 37.5), COLD_RHS1, -(c + 37.5), "steel")
        for x in BLKX:
            d.rect(x - 78, -(c - 78), x + 78, -(c + 78), "blk k")
        for x in (-675, -175):
            d.rect(x - 37.5, -(c - 50), x + 37.5, -(c + 50), "rail n")
    for z in (-1550, 1550):
        d.rect(-100, -(z - 50), 0, -(z + 50), "rail")
    top = -EDGE - d.f(6)
    d.hdim(XT, X1, top - d.f(6), "11500 TRAY", ext=-EDGE)
    d.hdim(0, BLKX[0], top, "110", ext=-EDGE); d.hdim(BLKX[0], BLKX[1], top, "562"); d.hdim(BLKX[1], BLKX[19], top, "18 SPACES AT 562 = 10118 (SEE TABLE)"); d.hdim(BLKX[19], HOT1, top, "110", ext=-EDGE)
    b = EDGE + d.f(7)
    d.hdim(-114, 11100, b, "11214 WALL STRIP AND FLAT BAR, EACH SIDE", ext=EDGE)
    r = X1 + d.f(7)
    d.vdim(r, -SW1, SW1, "3900 OUT TO OUT OF STRIP", ext=X1)
    d.vdim(r + d.f(6), -SW0, SW0, "3672 FRONT AND REAR STRIP", ext=X1)
    d.lead(BLKX[4], 1200 - 78, BLKX[4] + 300, 800, "Rail block 150 x 150 x 144 in steel cup,|one on every purlin P5-P24 (80 off)", 2.2)
    d.lead(BLKX[9] + 281, -200, BLKX[9] + 600, -700, "75 x 50 RHS rail support,|loose between saddle lugs, pinned at P5 only", 2.2)
    d.lead(7000, -(SW0 + 57), 7300, -1450, "Insulating strip 114 wide x 192 high|on 150 x 10 flat bar", 2.2)
    d.lead(-175, 1200, -520, 1700, "Apron stool x 8", 2.2, "end")
    d.lead(-50, -1550, -520, -1700, "Door post base - position by RDM (HOLD)", 2.2, "end", "ta")
    d.lead(-57, 600, 900, 520, "Strip runs across the doorway", 2.2)
    return d.svg((X0 - d.f(26), -EDGE - d.f(16), (X1 - X0) + d.f(44), 2 * EDGE + d.f(28)), "Tray, wall strip and rail supports plan")


def plan_pans():
    d = D(40)
    plan_base(d)
    d.rect(XT, -EDGE, X1, EDGE, "wool n")
    d.rect(-114, -SW1, 11100, SW1, "blk n")
    joints = [PANX0, PANX0 + 3000, PANX0 + 5950, PANX0 + 8900, PANX1]
    for y0, y1 in PANS:
        d.rect(PANX0, -y0, PANX1, -y1, "galv")
        for j in joints[1:-1]:
            d.line(j, -y0, j, -y1, "o"); d.line(j - 50, -y0, j - 50, -y1, "hid n")
    for c in RAILS:
        d.rect(HOT0, -(c - 50), HOT1, -(c + 50), "steel")
        d.rect(X0, -(c - 50), COLD_RAIL1, -(c + 50), "steel")
        w = 12 if c in VR else 25
        d.rect(HOT0, -(c - w), HOT1, -(c + w), "rail"); d.rect(X0, -(c - w), COLD_RAIL1, -(c + w), "rail")
        d.rect(HOT1 - 110, -(c - 50), HOT1 - 10, -(c + 50), "o k")
    top = -EDGE - d.f(6)
    for a, b_ in zip(joints[:-1], joints[1:]):
        d.hdim(a, b_, top, f"{b_ - a + (0 if a == PANX0 else 50):.0f} SHEET", ext=-EDGE)
    d.hdim(HOT0, HOT1, top - d.f(6), "10888 HOT RAIL, BASE PLATE AND RHS")
    d.hdim(X0, COLD_RAIL1, top - d.f(6), "697")
    r = X1 + d.f(6)
    names = ["OUTER 655 + 80 UP", "915", "315", "915", "OUTER 655 + 80 UP"]
    for (y0, y1), nm in zip(PANS, names):
        d.vdim(r, -y0, -y1, nm, 1.9, ext=PANX1)
    d.lead(600, -200, 1500, -640, "V rail (50 x 50 x 6 angle, apex up) on y = +200 and -200", 2.2)
    d.lead(900, -1200, 1500, -1560, "Flat rail (50 x 25 flat) on y = +1200 and -1200", 2.2)
    d.lead(4, 200, 420, 700, "15 gap at the door line. Rails and base plates cut 45 deg in plan, set cold. See sheet 07", 2.2)
    d.lead(HOT1 - 60, 1200, HOT1 - 500, 1620, "End stop bolted to rail", 2.2, "end")
    d.lead(PANX0 + 2975, 700, PANX0 + 3300, 430, "End laps 50, door-end sheet on top, not fixed together", 2.2)
    d.lead(6000, -1900, 6300, -2060, "Outer pans turn up 80 against the wall", 2.2)
    return d.svg((X0 - d.f(18), -EDGE - d.f(16), (X1 - X0) + d.f(40), 2 * EDGE + d.f(22)), "Floor pans and rails plan")


# ---------------------------------------------------------------- section across (y right, z up -> svg y = -z)
def Zs(z):
    return -z


def sect(d, ghost=True, fixings=False):
    d.rect(-2450, Zs(0), 2450, Zs(-160), "slab")
    for c in (-WALL_C, WALL_C):
        d.poly([(c - 62.5, Zs(0)), (c + 62.5, Zs(0)), (c + 62.5, Zs(9)), (c + 3.25, Zs(9)), (c + 3.25, Zs(116)), (c + 62.5, Zs(116)),
                (c + 62.5, Zs(125)), (c - 62.5, Zs(125)), (c - 62.5, Zs(116)), (c - 3.25, Zs(116)), (c - 3.25, Zs(9)), (c - 62.5, Zs(9))], "steel")
    for c in RAILS:
        s_ = 1 if c > 0 else -1
        a, b = c - 32.5 * s_, c + 32.5 * s_
        d.poly([(a, Zs(0)), (b, Zs(0)), (b, Zs(125)), (a, Zs(125)), (a, Zs(117.5)), (b - 4.7 * s_, Zs(117.5)), (b - 4.7 * s_, Zs(7.5)), (a, Zs(7.5))], "steel")
    d.rect(-EDGE, Zs(Z_BEAM), EDGE, Zs(Z_PUR), "pur")
    d.line(-EDGE, Zs(Z_BEAM + 1.9), EDGE, Zs(Z_BEAM + 1.9), "o n"); d.line(-EDGE, Zs(Z_PUR - 1.9), EDGE, Zs(Z_PUR - 1.9), "o n")
    for c in RAILS:
        d.rect(c - 20, Zs(Z_BEAM + 2), c + 20, Zs(Z_PUR - 2), "hid")
    d.rect(-EDGE, Zs(Z_PUR), EDGE, Zs(Z_TRAY), "galv k")
    d.rect(-EDGE + 2, Zs(Z_TRAY), EDGE - 2, Zs(Z_INS), "wool")
    for sg in (-1, 1):
        a, b = sorted((sg * FB0, sg * SW1)); d.rect(a, Zs(Z_TRAY), b, Zs(Z_TRAY + 10), "steel")
        a, b = sorted((sg * SW0, sg * SW1)); d.rect(a, Zs(Z_TRAY + 10), b, Zs(Z_INS + 2), "blk")
        for k in (1, 2):
            d.line(a, Zs(Z_TRAY + 10 + 64 * k), b, Zs(Z_TRAY + 10 + 64 * k), "o n")
    for c in RAILS:
        # cup, block, saddle with guide lugs, RHS
        d.poly([(c - 81, Zs(Z_TRAY + 43)), (c - 81, Zs(Z_TRAY)), (c + 81, Zs(Z_TRAY)), (c + 81, Zs(Z_TRAY + 43)), (c + 78, Zs(Z_TRAY + 43)),
                (c + 78, Zs(Z_BLKB)), (c - 78, Zs(Z_BLKB)), (c - 78, Zs(Z_TRAY + 43))], "steel")
        d.rect(c - 75, Zs(Z_BLKB), c + 75, Zs(Z_BLKT), "blk")
        d.poly([(c - 81, Zs(Z_RHS - 43)), (c - 81, Zs(Z_RHS)), (c + 81, Zs(Z_RHS)), (c + 81, Zs(Z_RHS - 43)), (c + 78, Zs(Z_RHS - 43)),
                (c + 78, Zs(Z_BLKT)), (c - 78, Zs(Z_BLKT)), (c - 78, Zs(Z_RHS - 43))], "steel")
        for sg in (-1, 1):
            a = c + sg * 39.5
            d.poly([(a, Zs(Z_RHS)), (a + sg * 40, Zs(Z_RHS)), (a + sg * 40, Zs(Z_RHS + 3)), (a + sg * 3, Zs(Z_RHS + 3)), (a + sg * 3, Zs(Z_RHS + 40)), (a, Zs(Z_RHS + 40))], "steel")
        d.rect(c - 37.5, Zs(Z_RHS), c + 37.5, Zs(Z_INS), "steel"); d.rect(c - 34.5, Zs(Z_RHS + 3), c + 34.5, Zs(Z_INS - 3), "bg n")
    for y0, y1 in PANS:
        d.rect(y0, Zs(Z_INS), y1, Zs(Z_PAN), "galv k")
    for sg in (-1, 1):
        a, b = sorted((sg * 1894, sg * 1897)); d.rect(a, Zs(Z_PAN), b, Zs(Z_INS + 80), "galv")
    for c in RAILS:
        d.rect(c - 50, Zs(Z_PLB), c + 50, Zs(Z_PLT), "steel")
        if c in VR:
            d.poly([(c - 35.4, Zs(Z_PLT)), (c, Zs(Z_V)), (c + 35.4, Zs(Z_PLT)), (c + 27, Zs(Z_PLT)), (c, Zs(Z_V - 8.5)), (c - 27, Zs(Z_PLT))], "rail")
        else:
            d.rect(c - 25, Zs(Z_PLT), c + 25, Zs(Z_F), "rail")
        if fixings:
            for o in (-30,):
                d.rect(c + o - 5, Zs(Z_INS - 12), c + o + 5, Zs(Z_PLT + 7), "steel n")
                d.rect(c + o - 15, Zs(Z_INS), c + o + 15, Zs(Z_PLB), "steel n")
    if ghost:
        for sg in (-1, 1):
            a, b = sorted((sg * 1900, sg * 1950)); d.rect(a, Zs(Z_INS + 2), b, Zs(900), "gh")
            a, b = sorted((sg * 1950, sg * 2150)); d.rect(a, Zs(Z_INS), b, Zs(900), "gh")
            fx = sg * (EDGE + 3)
            d.poly([(fx, Zs(Z_BEAM + 5)), (fx, Zs(Z_INS + 30)), (sg * 2153, Zs(Z_INS + 30))], "o k", False)
    if fixings:
        for sg in (-1, 1):
            d.rect(sg * 1893 - 5, Zs(Z_PUR - 12), sg * 1893 + 5, Zs(Z_INS + 40), "hid")
            d.rect(sg * 1820 - 5, Zs(Z_PUR - 12), sg * 1820 + 5, Zs(Z_TRAY + 16), "steel n")
            for o in (-45, 45):
                d.rect(sg * WALL_C + o - 6, Zs(-110), sg * WALL_C + o + 6, Zs(18), "steel n")
            d.rect(sg * WALL_C - 34, Zs(Z_BEAM - 14), sg * WALL_C - 22, Zs(Z_BEAM + 8), "steel n")
        for c in RAILS:
            d.rect(c + 14, Zs(Z_BEAM - 12), c + 26, Zs(Z_BEAM + 8), "steel n")


def section_aa():
    d = D(20)
    sect(d)
    b = Zs(-160) + d.f(7)
    d.hdim(-EDGE, EDGE, b + d.f(12), "4350 PURLIN", ext=Zs(Z_BEAM))
    d.hdim(-WALL_C, WALL_C, b + d.f(6), "3850 BEAM CENTRES", ext=Zs(0))
    xs = [-WALL_C, -1200, -200, 200, 1200, WALL_C]
    for a, c in zip(xs[:-1], xs[1:]):
        d.hdim(a, c, b, None, ext=Zs(-160))
    d.hdim(-1897, 1897, Zs(760), "3794 BETWEEN PAN UPSTANDS (3800 INTERNAL)", ext=Zs(Z_INS + 90))
    lv = [(0, "0 SLAB / SHIMS"), (Z_BEAM, "125 TOP OF BEAMS"), (Z_PUR, "225 TOP OF PURLINS"), (Z_INS, "427 TOP OF RHS / ROCKWOOL"),
          (Z_PAN, "430 FLOOR (TOP OF PANS)"), (Z_F, "466 TOP OF FLAT RAIL"), (Z_V, "476 TOP OF V RAIL")]
    x = 2450 + d.f(4)
    for i, (z, t) in enumerate(lv):
        ty = Zs(-60 + i * 130)
        d.line(2300 if z < Z_INS else 1260, Zs(z), x, Zs(z), "dim n"); d.line(x, Zs(z), x + d.f(3), ty, "dim n")
        d.text(x + d.f(4), ty + d.f(0.8), t, 2.2, "dt")
    d.lead(-1200, Zs(Z_F), -1500, Zs(640), "Flat rail|y = -1200", 2.3, "end"); d.lead(-200, Zs(Z_V), -520, Zs(640), "V rail|y = -200", 2.3, "end")
    d.lead(200, Zs(Z_V), 330, Zs(640), "V rail|y = +200", 2.3); d.lead(1200, Zs(Z_F), 1330, Zs(640), "Flat rail|y = +1200", 2.3)
    d.lead(700, Zs(330), 620, Zs(-330), "Rockwool 2 x 100", 2.3, "end"); d.lead(-700, Zs(Z_PAN), -760, Zs(560), "Loose floor pan 3.0 galv", 2.3, "end")
    d.lead(-1500, Zs(175), -1560, Zs(-330), "C100 purlin (section on a purlin with rail blocks)", 2.3)
    d.lead(1950, Zs(700), 1700, Zs(840), "Oven wall and outer insulation (later, shown dashed)", 2.3, "end")
    return d.svg((-2450 - d.f(8), Zs(900) - d.f(4), 4900 + d.f(60), 900 + 160 + d.f(28)), "Section A-A across the floor")


def detail_wall():
    d = D(5)
    sect(d, True, True)
    d.vdim(1700, Zs(Z_TRAY), Zs(Z_INS), "200", ext=1780); d.vdim(1700, Zs(Z_BEAM), Zs(Z_PUR), "100", ext=1780); d.vdim(1700, Zs(0), Zs(Z_BEAM), "125", ext=1780)
    d.hdim(SW0, SW1, Zs(520), "114"); d.hdim(FB0, SW1, Zs(560), "150 FLAT BAR"); d.hdim(SW1, EDGE, Zs(520), "225")
    R = 2230
    d.lead(1890, Zs(330), R, Zs(360), "Insulating firebrick 230 x 114 x 64,|3 courses, laid dry or refractory mortar", 2.4)
    d.lead(1810, Zs(Z_TRAY + 5), R, Zs(275), "150 x 10 flat bar, M10 bolt to|every purlin top flange", 2.4)
    d.lead(1893, Zs(Z_INS + 30), R, Zs(470), "M10 stud through a brick joint at 1000 c/c,|welded to flat bar (holds wall base later)", 2.4)
    d.lead(2060, Zs(330), R, Zs(200), "Rockwool runs to the platform edge", 2.4)
    d.lead(EDGE + 3, Zs(200), R, Zs(140), "Edge flashing 1.2 galv, screwed to purlin ends", 2.4)
    d.lead(WALL_C + 45, Zs(-60), R, Zs(-80), "M12 chemical anchor", 2.4)
    d.lead(WALL_C - 28, Zs(Z_BEAM), 1700, Zs(60), "M12 x 40, purlin to beam", 2.4, "end")
    d.lead(1895, Zs(Z_INS + 60), 1700, Zs(600), "Pan upstand 80", 2.4, "end")
    d.lead(1500, Zs(Z_PAN), 1700, Zs(470), "Loose pan", 2.4, "end")
    return d.svg((1480, Zs(640), 1240, 640 + 170), "Detail 1 - wall base")


def detail_rail(c, name):
    d = D(5)
    sect(d, False, True)
    d.hdim(c - 75, c + 75, Zs(-40), "150 BLOCK"); d.hdim(c - 50, c + 50, Zs(520), "100 BASE PLATE")
    d.vdim(c - 190, Zs(Z_BLKB), Zs(Z_BLKT), "144", ext=c - 80); d.vdim(c - 190, Zs(Z_RHS), Zs(Z_INS), "50", ext=c - 40)
    d.vdim(c - 230, Zs(Z_TRAY), Zs(Z_INS), "200")
    R = c + 215
    top = Z_V if c in VR else Z_F
    d.lead(c + 5, Zs(top - 6), R, Zs(520), ("50 x 50 x 6 angle, apex up," if c in VR else "50 x 25 flat bar,") + "|stitch welded to base plate", 2.4)
    d.lead(c + 45, Zs(Z_PLT - 5), R, Zs(455), "100 x 10 base plate", 2.4)
    d.lead(c - 30, Zs(Z_PLB - 2), R, Zs(400), "M10 into rivnut at 500 c/c with 4 mm|spacer: pan edge slides in the slot", 2.4)
    d.lead(c + 30, Zs(Z_RHS + 25), R, Zs(330), "75 x 50 x 3 RHS, loose between lugs", 2.4)
    d.lead(c + 60, Zs(Z_RHS + 20), R, Zs(280), "Saddle: folded tray + 2 guide lugs", 2.4)
    d.lead(c + 40, Zs(300), R, Zs(212), "Block 150 x 150 x 144, loose", 2.4)
    d.lead(c + 79, Zs(Z_TRAY + 20), R, Zs(160), "Cup: folded tray, 2 screws to purlin", 2.4)
    d.lead(c + 10, Zs(175), R, Zs(110), "40 SHS web block in purlin", 2.4)
    d.lead(c + 20, Zs(60), R, Zs(50), "125 PFC bearer, M12 to purlin", 2.4)
    d.lead(c + 120, Zs(Z_PAN), c + 150, Zs(560), "Loose pan", 2.4)
    return d.svg((c - 270, Zs(600), 860, 600 + 90), name)


def detail_door():
    """Long section on a rail line at the door (x right, z up)."""
    d = D(6)
    xa, xb = -800, 800
    d.rect(xa, Zs(0), xb, Zs(-140), "slab")
    d.rect(xa, Zs(0), xb, Zs(125), "pur"); d.line(xa, Zs(7.5), xb, Zs(7.5), "o n"); d.line(xa, Zs(117.5), xb, Zs(117.5), "o n")
    def cp(x, flip=False):
        s_ = -1 if flip else 1
        x0 = x - 25.5 * s_
        pts = [(0, 0), (51, 0), (51, 15), (49, 15), (49, 2), (2, 2), (2, 98), (49, 98), (49, 85), (51, 85), (51, 100), (0, 100)]
        d.poly([(x0 + px * s_, Zs(Z_BEAM + pz)) for px, pz in pts], "steel")
    for x, kind in PUR:
        if xa < x < xb:
            cp(x, flip=(x == -82.5))
    d.rect(XT, Zs(Z_PUR), xb, Zs(Z_TRAY), "galv k")
    d.rect(XT + 2, Zs(Z_TRAY), -114, Zs(Z_INS), "wool")
    d.rect(-132, Zs(Z_TRAY), 18, Zs(Z_TRAY + 10), "steel"); d.rect(-114, Zs(Z_TRAY + 10), 0, Zs(Z_INS + 2), "blk")
    for k in (1, 2):
        d.line(-114, Zs(Z_TRAY + 10 + 64 * k), 0, Zs(Z_TRAY + 10 + 64 * k), "o n")
    d.rect(0, Zs(Z_TRAY), xb, Zs(Z_RHS), "wool")
    for x in (110, 672):
        d.rect(x - 81, Zs(Z_TRAY), x + 81, Zs(Z_BLKB), "steel"); d.rect(x - 75, Zs(Z_BLKB), x + 75, Zs(Z_BLKT), "blk"); d.rect(x - 81, Zs(Z_BLKT), x + 81, Zs(Z_RHS), "steel")
    d.rect(HOT0, Zs(Z_RHS), xb, Zs(Z_INS), "steel"); d.rect(HOT0 + 3, Zs(Z_RHS + 3), xb, Zs(Z_INS - 3), "bg n")
    d.rect(HOT0, Zs(Z_PLB), xb, Zs(Z_PLT), "steel"); d.rect(HOT0, Zs(Z_PLT), xb, Zs(Z_V), "rail")
    # cold side
    for x in (-675, -175):
        d.rect(x - 37.5, Zs(Z_PUR), x + 37.5, Zs(Z_RHS), "steel")
    d.rect(xa, Zs(Z_RHS), COLD_RHS1, Zs(Z_INS), "steel"); d.rect(xa, Zs(Z_RHS + 3), COLD_RHS1 - 3, Zs(Z_INS - 3), "bg n")
    d.rect(xa, Zs(Z_PLB), COLD_RAIL1, Zs(Z_PLT), "steel"); d.rect(xa, Zs(Z_PLT), COLD_RAIL1, Zs(Z_V), "rail")
    d.rect(-80, Zs(Z_INS + 2), -30, Zs(Z_PLB), "steel n")
    d.rect(-200, Zs(Z_V + 15), 50, Zs(900), "gh"); d.line(0, Zs(Z_V + 15), 0, Zs(900), "gh")
    d.text(-190, Zs(820), "DOOR (CLOSED), 50 PANEL + 200 ADDED", 2.3)
    d.text(-640, Zs(700), "OUTSIDE (COLD)", 3, "tb"); d.text(300, Zs(700), "INSIDE OVEN (HOT)", 3, "tb")
    d.hdim(COLD_RAIL1, HOT0, Zs(Z_V + 60), "15", ext=Zs(Z_V))
    b = Zs(-140) + d.f(6)
    d.hdim(-675, -175, b, "500", ext=Zs(0)); d.hdim(-175, -57, b, "118"); d.hdim(-57, 110, b, "167", ext=Zs(0)); d.hdim(110, 672, b, "562", ext=Zs(0))
    d.hdim(-114, 0, Zs(Z_INS + 130), "114 STRIP")
    d.lead(-450, Zs(Z_RHS + 25), -790, Zs(620), "Cold RHS on steel stools,|stops 12 short of the strip", 2.3)
    d.lead(-60, Zs(Z_PLB - 1), -250, Zs(570), "3 mm steel shim on the strip|under the cold rail end", 2.3, "end")
    d.lead(110, Zs(300), 250, Zs(600), "First hot block at x = 110. RHS pinned|to this saddle with one M10 bolt;|free to slide everywhere else", 2.3)
    d.lead(-57, Zs(175), -330, Zs(-230), "Back-to-back purlins under the strip", 2.3, "end")
    d.lead(400, Zs(330), 300, Zs(-230), "Rockwool packed under the RHS between blocks", 2.3)
    return d.svg((xa - d.f(4), Zs(900) - d.f(3), xb - xa + d.f(10), 900 + 140 + d.f(22)), "Detail 5 - door threshold, long section on a rail")


def fab():
    d = D(6)
    # cup blank
    x, y = 0, 0
    n = 40
    pts = [(n, 0), (236 - n, 0), (236 - n, n), (236, n), (236, 236 - n), (236 - n, 236 - n), (236 - n, 236), (n, 236), (n, 236 - n), (0, 236 - n), (0, n), (n, n)]
    d.poly([(x + px, y + py) for px, py in pts], "galv k")
    d.rect(x + n, y + n, x + 236 - n, y + 236 - n, "hid")
    d.hdim(x, x + 236, y - 30, "236"); d.hdim(x + n, x + 236 - n, y + 270, "156 INSIDE AFTER FOLDING")
    d.vdim(x - 30, y, y + n, "40")
    d.text(x, y + 330, "CUP / SADDLE BLANK - 3 mm steel, 160 off", 2.6, "tb")
    d.text(x, y + 370, "Fold 4 lips 90 deg on the dashed lines.", 2.2)
    d.text(x, y + 400, "Cup: lips up, 2 screws into the purlin.", 2.2)
    d.text(x, y + 430, "Saddle: lips down over the block.", 2.2)
    # saddle elevation
    x = 470
    d.poly([(x, 80), (x, 37), (x + 162, 37), (x + 162, 80), (x + 159, 80), (x + 159, 40), (x + 3, 40), (x + 3, 80)], "steel")
    for sg, a in ((-1, x + 81 - 39.5), (1, x + 81 + 39.5)):
        d.poly([(a, 37), (a + sg * 40, 37), (a + sg * 40, 34), (a + sg * 3, 34), (a + sg * 3, -3), (a, -3)], "steel")
    d.rect(x + 81 - 37.5, -13, x + 81 + 37.5, 37, "gh")
    d.hdim(x + 81 - 39.5, x + 81 + 39.5, -40, "79 CLEAR"); d.hdim(x, x + 162, 110, "162")
    d.text(x, 330, "SADDLE - 80 off", 2.6, "tb")
    d.text(x, 370, "Weld on 2 lugs: 40 x 40 x 3 angle,", 2.2); d.text(x, 400, "100 long, 79 apart. RHS slides between.", 2.2)
    d.text(x, 430, "Drill 4 of them (at P5) for the M10 pin.", 2.2)
    # web block
    x = 930
    d.rect(x, 0, x + 40, 95, "steel"); d.rect(x + 3, 0, x + 37, 95, "bg n")
    d.hdim(x, x + 40, -30, "40"); d.vdim(x - 30, 0, 95, "95")
    d.text(x - 40, 330, "WEB BLOCK - 88 off", 2.6, "tb")
    d.text(x - 40, 370, "40 x 40 x 3 SHS. Measure the purlin's", 2.2); d.text(x - 40, 400, "inside height, cut 1 mm under. Stand", 2.2); d.text(x - 40, 430, "on end in the purlin, 1 screw in web.", 2.2)
    # stool
    x = 1390
    d.rect(x, 0, x + 75, 152, "steel"); d.rect(x + 5, 0, x + 70, 152, "bg n"); d.rect(x - 37.5, 152, x + 112.5, 158, "steel")
    d.hdim(x, x + 75, -30, "75"); d.vdim(x - 60, 0, 152, "146 + 6 PLATE"); d.hdim(x - 37.5, x + 112.5, 190, "150")
    d.text(x - 60, 330, "APRON STOOL - 8 off", 2.6, "tb")
    d.text(x - 60, 370, "75 x 75 x 5 SHS on 150 x 75 x 6 plate.", 2.2); d.text(x - 60, 400, "Weld top to the cold RHS. 2 x M12", 2.2); d.text(x - 60, 430, "through the plate into the purlin.", 2.2)
    # rail joint plan
    x = 1790
    d.poly([(x, 0), (x + 150, 0), (x + 250, 100), (x, 100)], "steel"); d.poly([(x + 171, 0), (x + 420, 0), (x + 420, 100), (x + 271, 100)], "steel")
    d.poly([(x, 38), (x + 188, 38), (x + 212, 62), (x, 62)], "rail"); d.poly([(x + 209, 38), (x + 420, 38), (x + 420, 62), (x + 233, 62)], "rail")
    d.text(x + 20, -20, "COLD", 2.2, "tb"); d.text(x + 330, -20, "HOT", 2.2, "tb")
    d.hdim(x + 150, x + 171, 130, "15 SQUARE")
    d.text(x, 330, "RAIL JOINT AT THE DOOR - plan", 2.6, "tb")
    d.text(x, 370, "Cut both rails and base plates at 45 deg.", 2.2); d.text(x, 400, "Set the 15 gap with everything cold.", 2.2); d.text(x, 430, "It closes to about 14 when hot.", 2.2)
    return d.svg((-120, -90, 2400, 560), "Fabricated parts")


# ---------------------------------------------------------------- schedules
def purlin_table():
    rows = []
    for i, (x, kind) in enumerate(PUR):
        note = {"apron": "apron, stools on top", "front": "under front strip, back-to-back pair", "reg": "rail blocks on top",
                "rear": "under rear strip, back-to-back pair", "end": "under rear outer insulation"}[kind]
        rows.append((f"P{i+1}", f"{x:g}", f"{x - X0:g}", note))
    return rows


CUT = [  # mark, section, length, qty, where, stock note
    ("A1", "125 x 125 H-beam", 12000, 2, "Side beams (existing, no cut)", "have"),
    ("A2", "125 PFC (125 x 65)", 12000, 4, "Bearers under rail lines", "4 x 12 m"),
    ("A3", "C100-19 purlin (C10019)", 4350, 27, "P1-P27", "27 cut to length"),
    ("A4", "40 x 40 x 3 SHS", 95, 88, "Web blocks", "2 x 6.5 m"),
    ("A5a", "150 x 10 flat", 6000, 2, "Wall flat bar, sides (door end)", "6 x 6 m"),
    ("A5b", "150 x 10 flat", 5214, 2, "Wall flat bar, sides (rear end)", ""),
    ("A5c", "150 x 10 flat", 3600, 2, "Wall flat bar, front and rear", ""),
    ("A6a", "75 x 50 x 3 RHS", 8000, 4, "Hot rail support, door end", "6 x 8 m"),
    ("A6b", "75 x 50 x 3 RHS", 2888, 4, "Hot rail support, rear end (butt joint over a block)", ""),
    ("A6c", "75 x 50 x 3 RHS", 574, 4, "Cold rail support, apron", ""),
    ("A7", "75 x 75 x 5 SHS", 146, 8, "Apron stools", "1 x 1.5 m"),
    ("A8", "75 x 6 flat", 150, 8, "Stool base plates", "1 x 1.5 m"),
    ("A9a", "100 x 10 flat", 6000, 4, "Hot rail base plate, door end", "8 x 6 m"),
    ("A9b", "100 x 10 flat", 4888, 4, "Hot rail base plate, rear end", ""),
    ("A9c", "100 x 10 flat", 697, 4, "Cold rail base plate", ""),
    ("A10a", "50 x 50 x 6 angle", 6000, 2, "Hot V rail, door end", "4 x 6 m"),
    ("A10b", "50 x 50 x 6 angle", 4888, 2, "Hot V rail, rear end", ""),
    ("A10c", "50 x 50 x 6 angle", 697, 2, "Cold V rail", ""),
    ("A11a", "50 x 25 flat", 6000, 2, "Hot flat rail, door end", "4 x 6 m"),
    ("A11b", "50 x 25 flat", 4888, 2, "Hot flat rail, rear end", ""),
    ("A11c", "50 x 25 flat", 697, 2, "Cold flat rail", ""),
    ("A12", "3 mm plate, 236 x 236 blank", 236, 160, "Cups (80) and saddles (80), laser cut and folded", "160 blanks"),
    ("A13", "40 x 40 x 3 angle", 100, 160, "Saddle guide lugs", "3 x 6 m"),
    ("A14", "75 x 75 x 8 angle", 100, 4, "Rail end stops", "1 x 0.5 m"),
    ("A15", "100 x 100 x 5 SHS", 165, 2, "Door post bases (HOLD: confirm with RDM)", "1 x 0.5 m"),
]
SHEET = [
    ("S1", "2.0 mm galv sheet", "1200 x 4350", 10, "Bottom tray strips, laid across, 40 side laps"),
    ("S2", "3.0 mm galv sheet", "735 girth x 3000 (655 flat + 80 upstand)", 6, "Outer floor pans"),
    ("S3", "3.0 mm galv sheet", "735 girth x 2296", 2, "Outer floor pans, rear end"),
    ("S4", "3.0 mm galv sheet", "915 x 3000", 6, "Middle floor pans"),
    ("S5", "3.0 mm galv sheet", "915 x 2296", 2, "Middle floor pans, rear end"),
    ("S6", "3.0 mm galv sheet", "315 x 3000", 3, "Centre floor pans"),
    ("S7", "3.0 mm galv sheet", "315 x 2296", 1, "Centre floor pan, rear end"),
    ("S8", "1.2 mm galv flashing", "330 + 30 return x 3000", 11, "Edge flashing, all four sides"),
]
INSUL = [
    ("N1", "Rockwool slab 100 mm, 140 kg/m3 or denser", "96 m2", "Two layers over about 47 m2, joints staggered"),
    ("N2", "Insulating firebrick 230 x 114 x 64, grade 26", "410", "Wall strip: 3 courses x 29.8 m, plus 5% spare"),
    ("N3", "Rail block 150 x 150 x 144", "80 (+4 spare)", "Calcium silicate or glass-mica board. At least 5 MPa crushing strength at 200 C, rated 250 C+"),
]
FIX = [
    ("F1", "M12 x 40 bolt, grade 8.8 galv, nut, 2 washers", 200, "Purlin to beams and bearers (162), stools (16), door post bases (8). 14 mm holes"),
    ("F2", "M12 x 160 chemical anchor stud, nut, washer + resin", 42, "Beams and bearers to slab, 7 per member"),
    ("F3", "12g-14 x 20 hex self-drilling screw, class 4", 1000, "Tray to purlins at 300 c/c, tray laps, cups, web blocks, flashing"),
    ("F4", "M10 x 30 bolt, grade 8.8 galv, nut, 2 washers", 70, "Flat bar to purlin top flange"),
    ("F5", "M10 threaded rod x 260 + 2 nuts", 30, "Wall hold-down studs through the strip at 1000 c/c"),
    ("F6", "M10 x 35 bolt + M10 steel rivnut + 4 mm spacer washer", 100, "Rail base plate to RHS at 500 c/c"),
    ("F7", "M10 x 70 bolt, nut, washers", 4, "Pins the RHS to the saddle at P5, one per rail"),
    ("F8", "M10 x 30 bolt, nut, washers", 8, "Rail end stops"),
    ("F9", "Steel shim packs 75 x 75 (1, 2, 5 mm) + non-shrink grout", "as needed", "Under beams and bearers at anchors"),
    ("F10", "High-temp silicone, 260 C+", "8 tubes", "Pan upstands, flashing"),
]
NOTES = [
    "Concept design, not checked by a structural engineer. Have the layout checked against your real rack loads before loading it. Rough checks allow about 1 t per wheel.",
    "HOLD POINT - rail lines. Bearers, web blocks, cups and rails are drawn on y = +/-200 (V rails) and +/-1200 (flat rails). Confirm your rack wheel spacing before anchoring the bearers. Nothing else in the frame depends on it.",
    "HOLD POINT - door posts. The two door post bases (A15) are placed by RDM's door frame. Leave them until RDM confirms the post positions and door weight.",
    "Datum for levels is the underside of the beams and bearers after shimming. Shim every line level to +/-2 mm over the full 12 m before fixing purlins.",
    "x is measured from the door line: the outside face of the oven's front wall panel. The beams start 700 in front of it.",
    "The frame, tray and flat bars are cold. Blocks, RHS, pans and rails inside the oven run at 180 C. Never bolt a hot part to a cold part except the one M10 pin per rail at P5.",
    "The RHS rail supports and the floor pans must be free to slide. Do not screw the pans down. Do not clamp the pan edges under the rail base plates.",
    "Weld rails to base plates in the shop: 50 mm stitch welds at 200 centres, both sides, staggered. Touch up cut and welded galvanising with zinc-rich paint.",
    "Check one purlin's inside height before cutting the web blocks. Check the brick course height before ordering: the strip must finish within 2 mm of the rockwool top.",
    "The apron deck and the runway outside are not in this set. They depend on how you load the racks.",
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
        w.writerow(["Purlin", "x from door line", "from beam end", "note"])
        for r in purlin_table():
            w.writerow(r)


if __name__ == "__main__":
    drawings = {
        "frame": plan_frame(), "supports": plan_supports(), "pans": plan_pans(), "section": section_aa(),
        "wall": detail_wall(), "vrail": detail_rail(200, "Detail 2 - V rail"), "frail": detail_rail(1200, "Detail 3 - flat rail"),
        "door": detail_door(), "fab": fab(),
    }
    json.dump({"style": STYLE, "print_vars": PRINT_VARS, "drawings": drawings, "purlins": purlin_table(), "cut": CUT, "sheet": SHEET,
               "insul": INSUL, "fix": FIX, "notes": NOTES}, open(os.path.join(OUT, "plans.json"), "w"))
    csv_out(os.path.join(OUT, "oven-floor-cutting-list.csv"))
    for k, v in drawings.items():
        print(k, f'1:{v["sc"]}', f'{v["wmm"]:.0f} x {v["hmm"]:.0f} mm')
