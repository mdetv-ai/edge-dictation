"""Full part database for the oven floor: every plate, section, cleat, stud, bolt, washer, nut, screw,
rivnut, sleeve, slot, weld, pack, track, flashing and insulation piece, placed in 3D.  The 3D model, the
cutting-list counts and the clash check all come from here.

Primitives (plan coordinates, mm):
  box:  (x0, x1, y0, y1, z0, z1, mat or 0)
  cyl:  (axis 'x'|'y'|'z', cx, cy, cz, r, length, segments 6|18, mat or 0, 0)
  prism:{x0, x1, poly: [(y, z), ...], m}
"""
import json, math, os, sys
from geom import *

MATS = {
    "slab":  dict(token="--slab", fallback="#dcdcd6", rough=1, edges=False),
    "beam":  dict(token="--steel", fallback="#6f7d88", metal=.35, rough=.5, edges=True),
    "pfc":   dict(token="--steel2", fallback="#b7c1c8", metal=.3, rough=.5, edges=True),
    "cleat": dict(token="--dim", fallback="#2a6a8a", metal=.3, rough=.5, edges=True),
    "sheet": dict(token="--galv", fallback="#d8dee2", metal=.35, rough=.45, edges=True),
    "purl":  dict(token="--steel", fallback="#6f7d88", metal=.35, rough=.5, edges=True),
    "nog":   dict(token="--steel2", fallback="#b7c1c8", metal=.3, rough=.5, edges=True),
    "bolt":  dict(token="--ink", fallback="#1c2731", metal=.4, rough=.4, edges=False),
    "wash":  dict(token="--muted", fallback="#566571", metal=.4, rough=.4, edges=False),
    "screw": dict(token="--pad", fallback="#9a6440", metal=.3, rough=.5, edges=False),
    "hole":  dict(token="--ink", fallback="#1c2731", rough=1, edges=False),
    "rivnut": dict(token="--dim", fallback="#2a6a8a", metal=.4, rough=.4, edges=False),
    "shim":  dict(token="--pad", fallback="#9a6440", rough=.8, edges=True),
    "wool":  dict(token="--wool", fallback="#e2c46b", rough=.95, edges=False),
    "soft":  dict(token="--woolline", fallback="#a3812a", rough=1, edges=False),
    "pan":   dict(token="--galv", fallback="#d8dee2", metal=.35, rough=.45, edges=True),
    "plate": dict(token="--steel", fallback="#6f7d88", metal=.35, rough=.5, edges=True),
    "rail":  dict(token="--accent", fallback="#c4361b", rough=.5, edges=True),
    "weld":  dict(token="--ink", fallback="#1c2731", rough=.8, edges=False),
    "chq":   dict(token="--steel2", fallback="#b7c1c8", metal=.35, rough=.6, edges=True),
    "oven":  dict(token="--galv", fallback="#d8dee2", transparent=True, opacity=.22),
    "outer": dict(token="--wool", fallback="#e2c46b", transparent=True, opacity=.18),
    "rack":  dict(token="--ink", fallback="#1c2731", rough=.6, edges=False),
}
PHASES = ["Set out and place the I-beams", "Fit the PFC cross members", "Lay the 1.2 mm sheet", "Rail purlins",
          "Wall purlins, edge purlins and noggins", "Insulate", "Floor pans and V rails", "Apron, rail joint and roll test",
          "Hand over to the oven install"]


class DB:
    def __init__(self):
        self.types, self.tix, self.parts = [], {}, []

    def T(self, key, mk, name, note, ph, mat, unit="each"):
        if key not in self.tix:
            self.tix[key] = len(self.types)
            self.types.append(dict(key=key, mk=mk, n=name, note=note, ph=ph, mat=mat, unit=unit, count=0, len=0.0))
        return self.tix[key]

    def add(self, key, label, boxes=(), cyls=(), prisms=(), length=None, through=(), meta=None):
        t = self.tix[key]
        self.types[t]["count"] += 1
        if length:
            self.types[t]["len"] += length
        self.parts.append(dict(t=t, l=label, b=[list(b) + ([0] * (7 - len(b))) for b in boxes],
                               c=[list(c) + ([0] * (9 - len(c))) for c in cyls], p=list(prisms), through=list(through),
                               meta=meta or {}))
        return len(self.parts) - 1


def th(v):
    """A number in the documents' style: a space as the thousands separator and a real minus sign."""
    return f"{v:,.6g}".replace(",", " ").replace("-", "\u2212") if abs(v) < 1000 else f"{v:,.0f}".replace(",", " ").replace("-", "\u2212")


def bx(x0, x1, y0, y1, z0, z1, m=0):
    return (min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1), m)


# ---------------------------------------------------------------- fasteners
M12 = dict(r=6, head_r=10.39, head_h=7.5, nut_h=10.8, lock_h=13, w_r=12, w_t=2.5, hw_r=15, hw_t=3)
M10 = dict(r=5, head_r=9.24, head_h=6.4, nut_h=8.4, lock_h=10, w_r=10, w_t=2, hw_r=12, hw_t=4)


def bolt_stack(axis, at, sign, L, grip, F, head_washer="w", nut_washer="w", nut="nut", mat_b="bolt"):
    """Cylinders for a bolt. `at` = point on the axis at the face the head side bears on (plan coords),
    sign = +1/-1 direction from head toward tip along the axis.  grip = plies thickness from that face."""
    ax = "xyz".index(axis)
    out = []

    def c(s0, s1, r, seg, m):
        mid = list(at)
        mid[ax] = at[ax] + sign * (s0 + s1) / 2
        out.append((axis, mid[0], mid[1], mid[2], r, abs(s1 - s0), seg, m, 0))
    hw = {"w": (F["w_r"], F["w_t"]), "hw": (F["hw_r"], F["hw_t"]), None: (0, 0)}
    r1, t1 = hw[head_washer]
    if t1:
        c(-t1, 0, r1, 18, "wash")
    c(-t1 - F["head_h"], -t1, F["head_r"], 6, mat_b)
    c(-t1, L - t1, F["r"], 18, mat_b)
    r2, t2 = hw[nut_washer]
    if t2:
        c(grip, grip + t2, r2, 18, "wash")
    if nut:
        h = F["lock_h"] if nut == "lock" else F["nut_h"]
        c(grip + t2, grip + t2 + h, F["head_r"], 6, mat_b)
    return out


def screw(axis, at, sign, L, head_r, head_h, shank_r, hexhead=False, m="screw"):
    ax = "xyz".index(axis)
    hp, sp = list(at), list(at)
    hp[ax] = at[ax] - sign * head_h / 2
    sp[ax] = at[ax] + sign * L / 2
    return [(axis, hp[0], hp[1], hp[2], head_r, head_h, 6 if hexhead else 18, m, 0),
            (axis, sp[0], sp[1], sp[2], shank_r, L, 18, m, 0)]


WAFER = (7.5, 2.5, 2.7)          # 12-24 wafer head: head r, head h, shank r
NS_L = 22                        # F3c: 12-24 x 22 hex, #4 point (stacks 4.9 and 5.4)
BEND_DED = 5.4                   # 3 mm pan, 90 degree bend, inside radius 3
HEX12 = (4.6, 5, 2.7)            # 12-24 hex head
WAFER10 = (6.5, 2.0, 2.4)        # 10g wafer head
HEX10 = (4.6, 4, 2.4)            # 10g hex head


def c_section(w, d, xa, xb, z0, t, depth=PD, flange=PB, lip=PL):
    """Boxes for a C purlin running along x. w = y of the web's outer face, d = flange direction (+1/-1 in y)."""
    def Y(a, b):
        return (w + d * a, w + d * b)
    y0, y1 = Y(0, t); B = [bx(xa, xb, y0, y1, z0, z0 + depth)]
    y0, y1 = Y(t, flange); B += [bx(xa, xb, y0, y1, z0, z0 + t), bx(xa, xb, y0, y1, z0 + depth - t, z0 + depth)]
    y0, y1 = Y(flange - t, flange); B += [bx(xa, xb, y0, y1, z0 + t, z0 + lip), bx(xa, xb, y0, y1, z0 + depth - lip, z0 + depth - t)]
    return B


def c_section_y(xw, d, ya, yb, z0, t, cope_a=False, cope_b=False, depth=PD, flange=PB, lip=PL):
    """Noggin running along y between ya and yb.  xw = x of the web's outer face, d = flange direction in x.
    A coped end has its flanges and lips cut back COPE['back'] and the web trimmed to COPE['web'] high."""
    def X(a, b):
        return (xw + d * a, xw + d * b)
    cb, cw = COPE["back"], COPE["web"]
    fa = ya + (cb if cope_a else 0)
    fb = yb - (cb if cope_b else 0)
    B = []
    x0, x1 = X(0, t)
    zc0, zc1 = z0 + (depth - cw) / 2, z0 + (depth + cw) / 2
    B.append(bx(x0, x1, fa, fb, z0, z0 + depth))
    if cope_a:
        B.append(bx(x0, x1, ya, fa, zc0, zc1))
    if cope_b:
        B.append(bx(x0, x1, fb, yb, zc0, zc1))
    x0, x1 = X(t, flange)
    B += [bx(x0, x1, fa, fb, z0, z0 + t), bx(x0, x1, fa, fb, z0 + depth - t, z0 + depth)]
    x0, x1 = X(flange - t, flange)
    B += [bx(x0, x1, fa, fb, z0 + t, z0 + lip), bx(x0, x1, fa, fb, z0 + depth - lip, z0 + depth - t)]
    return B


def plate_bolts(p0, p1):
    """Base plate bolts: one 50 in from each plate end (the last hot one kept clear of the welded end stop),
    the rest evenly spaced at no more than 500."""
    a = p0 + 50
    e = min(p1 - 50, STOP["x"] - 30) if p1 > STOP["x"] else p1 - 50
    n = max(1, math.ceil((e - a) / 500 - 1e-9))
    return [round(a + (e - a) * i / n, 1) for i in range(n + 1)]


def stitch(a, b, L=50, pitch=200, off=0, end=10):
    """Stitch welds along a..b: one L long within `end` of each end, the rest at `pitch`, the first
    intermediate one `off` past the start weld (0 = one pitch), so two lines can be staggered."""
    xs = [a + end]
    x = a + end + (off if off else pitch)
    last = b - end - L
    while x + L <= last - 25:
        xs.append(x)
        x += pitch
    if last > xs[-1] + L:
        xs.append(last)
    return [(round(x, 1), round(x + L, 1)) for x in xs]


def nog_pieces():
    """Every noggin piece: row, purlin webs either side, faces, ends and copes."""
    dirs = [l[1] for l in LONG]
    for (xw, fd, i0, i1, nm) in NOG:
        for j in range(i0, i1):
            wa, wb = WEBS[j], WEBS[j + 1]
            da, dbb = dirs[j], dirs[j + 1]
            ta, tb = LONG[j][5], LONG[j + 1][5]
            fa = wa + (ta if da > 0 else 0)          # face of web j that faces the gap
            fb = wb - (tb if dbb < 0 else 0)         # face of web j+1 that faces the gap
            yield dict(xw=xw, fd=fd, i0=i0, i1=i1, nm=nm, j=j, wa=wa, wb=wb, fa=fa, fb=fb, ya=fa + 3, yb=fb - 3,
                       ca=da > 0, cb=dbb < 0)


def stiffeners():
    """Door-post stiffeners in the x = 0 noggins: (y of the bearing leg, direction leg A runs)."""
    return [(sg * ys, -sg) for sg in (-1, 1) for ys in STIFF["y"]]


TRK_I0, TRK_I1 = WALL["side"][0] - 1, WALL["side"][1] + 1      # track inside faces, side walls (1 899 / 1 951)
TRK_O0, TRK_O1 = TRK_I0 - TRACK["t"], TRK_I1 + TRACK["t"]      # outside faces (1 897.8 / 1 952.2)
FL_OFF = WAFER[1]                                              # rear flashing stands off the closer by the wafer heads


def build():
    db = DB()
    # ------------------------------------------------------------ context
    db.T("slab", None, "Concrete slab", "Existing floor. Shown 6 mm below the steel for the steel packs.", 0, "slab")
    db.add("slab", "", boxes=[bx(-1600, 12100, -3000, 3000, -160, -SHIM)])

    # ------------------------------------------------------------ phase 1: I-beams, anchor tabs, packs, anchors
    db.T("hb", "A1", "125 × 125 I-beam (yours)", "Along each long side, outer flange edge flush with the platform edge at y = ±2 175. Full 12 000.", 1, "beam")
    db.T("tab", "A11", "Anchor tab 100 × 80 × 10 plate",
         "Butt welded to the inner bottom-flange tip of the beam, between two PFCs, so the anchor can be drilled straight down: edge bevelled both faces, welded both sides with the beam upside down, underside ground flush. Hole 16, 40 in from the flange tip.", 1, "cleat")
    db.T("apack", "F7a", "Slotted steel pack 75 × 150",
         "Under each anchor tab and the beam flange beside it, slotted 18 wide to the anchor so the bit and the stud pass. Permanent: at most 3 plates of 1, 2, 5 and 10. Not tacked: the anchor nut clamps it.", 1, "shim")
    db.T("anc", "F2", "M12 × 160 chemical anchor stud, 30 OD washer, nut",
         "Drilled 14 through the 16 tab hole and the pack slot until the hole is 110 into the concrete: depth stop at 120 + pack below the tab top (126 for a 6 pack). Torque about 40 Nm once the resin has cured, against a tight pack.", 1, "bolt")
    db.T("shim", "F7", "Steel pack 75 × 75",
         "Under the beams at every PFC (outer edge 5 past the outer flange tip, tacked on that tip), and under each PFC at every purlin stud line (5 past the flange each side, tacked). Permanent: at most 3 plates of 1, 2, 5 and 10, thickest on top. No grout.", 1, "shim")
    hb = HB
    for side, c in (("left (y −)", -BEAM_C), ("right (y +)", BEAM_C)):
        a = hb["b"] / 2
        db.add("hb", f"Beam {side}", boxes=[bx(X0, X1, c - a, c + a, 0, hb["tf"]), bx(X0, X1, c - hb["tw"] / 2, c + hb["tw"] / 2, hb["tf"], hb["h"] - hb["tf"]),
                                            bx(X0, X1, c - a, c + a, hb["h"] - hb["tf"], hb["h"])], length=X1 - X0)
        s = 1 if c > 0 else -1
        inner_tip = c - s * a
        t = ANCHOR_TAB
        for i in ANCHOR_BAYS:
            xm = PFCX[i] + PFC["b"] + (PFCX[i + 1] - PFCX[i] - PFC["b"]) / 2
            y0, y1 = inner_tip - s * t["y"], inner_tip
            db.add("tab", f"Anchor tab, bay {i + 1}, {side}", boxes=[bx(xm - t["x"] / 2, xm + t["x"] / 2, y0, y1, 0, t["t"])])
            ya = inner_tip - s * t["hole_in"]
            cyl = [("z", xm, ya, -SHIM - 110 + 80, 6, 160, 18, "bolt", 0),
                   ("z", xm, ya, t["t"] + 1.5, M12["hw_r"], 3, 18, "wash", 0), ("z", xm, ya, t["t"] + 3 + 5.4, M12["head_r"], 10.8, 6, "bolt", 0)]
            db.add("anc", f"Anchor, bay {i + 1}, {side}", cyls=cyl, through=["tab", "slab", "apack"])
            ap, h = ANCHOR_PACK, ANCHOR_PACK["slot"] / 2
            p0, p1 = inner_tip - s * (t["y"] - 2.5), c + s * 10
            db.add("apack", f"Anchor pack, bay {i + 1}, {side}",
                   boxes=[bx(xm - ap["x"] / 2, xm - h, p0, p1, -SHIM, 0), bx(xm + h, xm + ap["x"] / 2, p0, p1, -SHIM, 0),
                          bx(xm - h, xm + h, ya + s * h, p1, -SHIM, 0)])

    # ------------------------------------------------------------ phase 2: PFC cross members, studs, cleats
    db.T("pfc", "A2", "125 PFC cross member, cut 4 090",
         "Between the beams every 600, toes to the rear. C21 is turned round, back flush with the beam ends. The purlin studs are shop welded under its top flange before it goes in.", 2, "pfc")
    db.T("stud", "F1s", "Purlin stud: M12 × 35 set screw, class 4.6, plain, low-carbon (certificate)",
         "Shop work: 13 hole in the PFC top flange, set screw pushed up from inside the channel, head turned so two flats face along the PFC, those two flats welded with a 4 fillet wrapped round the corners (about 15 each). Cold galv the head and weld only. Every stud torque-tested to 30 Nm before the PFC leaves the shop. The sheet and the purlin drop over it.", 2, "bolt")
    db.T("cleat", "A3", "PFC end cleat, 150 × 90 × 8 angle, 80 long",
         "Fitted after the PFC is down: lowered into the bay, pushed out under the beam top flange and slid along into the channel. The 150 leg bolts to the PFC web; the 90 leg bolts to the beam web.", 2, "cleat")
    db.T("cb", "F1", "M12 × 40 bolt, grade 8.8, nut and 2 washers",
         "PFC end cleats: 2 through the beam web (drilled from outside the beam) and 2 through the PFC web (drilled through the cleat) at each end.", 2, "bolt")
    p = PFC
    web_in = BEAM_C - HB["tw"] / 2     # y of the beam web inner face (positive side)
    for k, (xb, d) in enumerate(zip(PFCX, PFC_DIR)):
        name = f"C{k + 1}"
        B = [bx(xb, xb + d * p["tw"], -PFC_HALF, PFC_HALF, 0, p["h"]),
             bx(xb, xb + d * p["b"], -PFC_HALF, PFC_HALF, 0, p["tf"]), bx(xb, xb + d * p["b"], -PFC_HALF, PFC_HALF, p["h"] - p["tf"], p["h"])]
        db.add("pfc", f"{name} at x = {xb:g}", boxes=B, length=2 * PFC_HALF)
        for s in (-1, 1):
            wi = s * web_in
            xi = xb + d * p["tw"]                    # inner face of the PFC web
            ct = CLEAT
            z0, z1 = ct["z0"], ct["z0"] + ct["L"]
            legA = bx(xi, xi + d * ct["t"], wi - s * ct["a"], wi, z0, z1)
            legB = bx(xi, xi + d * ct["b"], wi - s * ct["t"], wi, z0, z1)
            db.add("cleat", f"{name} cleat, {'right' if s > 0 else 'left'} end", boxes=[legA, legB])
            for off in CLEAT_PFC_BOLTS:
                y = wi - s * off
                db.add("cb", f"{name} cleat to PFC web", cyls=bolt_stack("x", (xb, y, 62.5), d, 40, p["tw"] + ct["t"], M12), through=["pfc", "cleat"])
            for zz in CLEAT_BEAM_Z:
                x = xi + d * CLEAT_BEAM_GAUGE
                outer = s * (BEAM_C + HB["tw"] / 2)
                db.add("cb", f"{name} cleat to beam web", cyls=bolt_stack("y", (x, outer, zz), -s, 40, HB["tw"] + ct["t"], M12), through=["hb", "cleat"])
        for y in (-BEAM_C, BEAM_C):
            sy = 1 if y > 0 else -1
            db.add("shim", f"Pack under the {'y +' if sy > 0 else 'y \u2212'} beam at {name}", boxes=[bx(xb + d * 32.5 - 37.5, xb + d * 32.5 + 37.5, sy * BEAM_PACK_Y[0], sy * BEAM_PACK_Y[1], -SHIM, 0)])
        xc = xb + d * 32.5
        for w, dd, xa, xe, role, t in LONG:
            if role in ("rail", "wall"):
                yc = w + dd * PB_BOLT_Y
                db.add("shim", f"Pack under {name} at y = {th(yc)} (stud line of the purlin at y = {th(w)})", boxes=[bx(xc - 37.5, xc + 37.5, yc - 37.5, yc + 37.5, -SHIM, 0)])
                if xa <= xc <= xe:
                    z1 = Z_B - p["tf"]
                    wt, wl = STUD["weld"]
                    cyl = bolt_stack("z", (xc, yc, z1), 1, STUD["L"], p["tf"] + SHEET_T + t, M12, head_washer=None, nut_washer=None, nut=None)
                    cyl = [c[:8] + (math.pi / 6,) if c[6] == 6 else c for c in cyl]      # flats facing ±y, along the PFC
                    W2 = [bx(xc - wl / 2, xc + wl / 2, yc - 9 - wt, yc - 9, z1 - wt, z1, "weld"), bx(xc - wl / 2, xc + wl / 2, yc + 9, yc + 9 + wt, z1 - wt, z1, "weld")]
                    db.add("stud", f"Stud under {name} at y = {yc:g}" + (" (fixed point)" if k in FIXED_PFCS else ""), boxes=W2, cyls=cyl,
                           through=["pfc", "sheet", "sheetc", "sfill", "lp", "wp", "slot", "pb", "pbw"])

    # ------------------------------------------------------------ phase 3: sheet
    db.T("sheet", "S1", "1.2 mm galv sheet 1 250 × 3 000",
         "Laid lengthwise over the studs. Each sheet's rear end is trimmed to finish on its joint stud line, and the 24 holes are drilled from the measured stud positions (R12 half notches at the joint studs). End joints on the middle of a PFC flange. Side laps 40, clear of every purlin.", 3, "sheet", unit="sheet")
    db.T("sheetc", "S2", "1.2 mm galv sheet, cut", "Cut to width (1 115 or 855) or to length (2 967.5) from 1 250 × 3 000 sheets.", 3, "sheet", unit="sheet")
    db.T("sfill", "S2a", "1.2 mm filler strip, 32.5 wide",
         "On the front half of the C1 flange, x −700 to −667.5, cut from the four rear-sheet offcuts. C1 then has a normal joint and every C1 fixing sits on two full plies.", 3, "sheet", unit="strip")
    db.T("ss", "F3a", "12-24 × 25 wafer-head self-drilling screw, #5 point",
         "1.2 sheet to the PFC top flanges at 300 centres (a row 16 each side of every end joint, the C1 filler joint included), and to the beam top flanges along the edges. Kept clear of the purlin strips.", 3, "screw")
    db.T("st", "F3b", "10g-16 × 16 wafer-head self-drilling screw", "Sheet side laps, two per bay at PFC back + 210 and + 460, clear of the PFC flanges and the noggins.", 3, "screw")
    strips = []
    for w, d, xa, xb_, role, t in LONG:
        strips.append(tuple(sorted((w, w + d * PB))))
    for ri, (ya, yb) in enumerate(SHEET_ROWS):
        z0 = Z_B + (0.25 if ri % 2 else 0)
        for ci, (xa, xe) in enumerate(SHEET_COLS):
            full = abs((yb - ya) - 1250) < 1 and abs((xe - xa) - 3000) < 1
            db.add("sheet" if full else "sheetc", f"Row {ri + 1}, sheet {ci + 1}: {yb - ya:g} × {xe - xa:g}", boxes=[bx(xa, xe, ya, yb, z0, z0 + SHEET_T)])
        db.add("sfill", f"Row {ri + 1} filler strip: {yb - ya:g} × {SHEET_FILL[1] - SHEET_FILL[0]:g}", boxes=[bx(SHEET_FILL[0], SHEET_FILL[1], ya, yb, z0, z0 + SHEET_T)])
    joints = [c[0] for c in SHEET_COLS]

    def clear(y):
        return all(not (a - 12 <= y <= b + 12) for a, b in strips) and abs(y) < PFC_HALF - 15
    ys = [y for y in [-2040 + 300 * k for k in range(14)] if clear(y)]

    def under_noggin(x, y):
        for (xw, fd, i0, i1, nm) in NOG:
            xa, xe = sorted((xw, xw + fd * PB))
            if xa - 10 <= x <= xe + 10 and WEBS[i0] - 10 <= y <= WEBS[i1] + 10:
                return True
        return False
    for k, (xb, d) in enumerate(zip(PFCX, PFC_DIR)):
        xc = xb + d * 32.5
        rows = [xc - 16, xc + 16] if any(abs(xc - j) < 1 for j in joints) else [xc]
        for xr in rows:
            for y in ys:
                if under_noggin(xr, y):
                    continue
                db.add("ss", f"Sheet screw on C{k + 1}", cyls=screw("z", (xr, y, Z_S), -1, 25, *WAFER), through=["sheet", "sheetc", "sfill", "pfc"])
    for s in (-1, 1):
        for x in range(int(X0 + 150), int(X1), 300):
            db.add("ss", "Sheet screw into beam flange", cyls=screw("z", (x, s * 2070, Z_S), -1, 25, *WAFER), through=["sheet", "sheetc", "sfill", "hb"])
    for (a0, a1), (b0, b1) in zip(SHEET_ROWS[:-1], SHEET_ROWS[1:]):
        ym = (b0 + a1) / 2
        for x in sorted(xb + o for xb in PFCX[:-1] for o in LAP_STITCH):
            db.add("st", "Lap stitch", cyls=screw("z", (x, ym, Z_S + 0.25), -1, 16, *WAFER10), through=["sheet", "sheetc"])

    # ------------------------------------------------------------ phases 4 + 5: purlins, nuts, slots, noggins, cleats, stiffeners
    db.T("lp", "A4", "Rail purlin C20024, 12 000", "Web on the rail line. The base plate's runner sits right over the web, so the wheel load goes straight down it into the PFCs.", 4, "purl")
    db.T("wp", "A5", "Wall purlin C20019, 11 500", "Web under the outside face of the side wall. The wall base track sits on its top flange.", 5, "purl")
    db.T("ep", "A5", "Edge purlin C20019, 11 500", "Web flush with the outside of the beam. Closes the side of the insulation box.", 5, "purl")
    db.T("pb", "F1b", "M12 lock nut and 30 OD washer on the stud (rail purlins)",
         "Fitted inside the C through the open side with a 3/8 drive 18 deep socket. Fully tight at C1 and C2 (the fixed point); everywhere else snug, then back off a quarter turn so the purlin slides, held down with about 0.5 play (near the first and last three studs it may lift up to about 1 mm when hot, which is normal). Never tighten those or fit bigger washers.", 4, "bolt")
    db.T("pbw", "F1b", "M12 lock nut and 30 OD washer on the stud (wall purlins)", "Same as the rail purlins.", 5, "bolt")
    db.T("slot", None, "Hole or slot over each stud",
         "Marked from the studs and cut on the bench: round 16 at C1 and C2 (the fixed point); 16 × 46 from C3 to the rear, running 36 toward the door and 10 toward the rear of the stud, because the purlin only grows toward the rear.", 4, "hole")
    db.T("eb", "F4", "M10 × 30 bolt, grade 8.8, nut and 2 washers",
         "Edge purlin to the beam top flange, one per bay. Sheet and beam flange drilled 11 from above before the edge purlin goes on; purlin drilled 13 on the bench.", 5, "bolt")
    db.T("nog", "A6", "Noggin C20019", "Between purlin webs, web to web less 6. Coped where it meets the open side of a purlin.", 5, "nog")
    db.T("ncl", "A7", "Noggin cleat 50 × 50 × 3 angle, 150 long",
         "One each end, except the edge-purlin ends of the two short rear-closer pieces. One screw line on each leg, 32 from the heel.", 5, "cleat")
    db.T("ns", "F3c", "12-24 × 22 hex self-drilling screw, #4 point (drills 5.5 or more)",
         "Noggin cleats: 2 into the noggin web, 2 into the purlin web, 32 from the heel. Door-post stiffeners: 3 each.", 5, "screw")
    db.T("ns3", "F3e", "12-24 × 32 hex self-drilling screw, #5 point",
         "Where two cleats sit back to back on one purlin web: 2 screws through cleat, web and cleat, driven from one side only.", 5, "screw")
    db.T("nso", "F3a", "12-24 × 25 wafer-head self-drilling screw, driven from outside",
         "Where the far face is an outside face of the platform (apron front, front closer beside the apron, rear closer, edge purlins at the front corners): driven from outside through the web into the cleat, so no drill points stick out.", 5, "screw")
    db.T("nps", "F3d", "12-24 × 32 wafer-head self-drilling screw, #5 point",
         "Apron front noggin to C1 (the x = −700 row only): through the noggin bottom flange and the sheet into the C1 flange, 16 behind the filler joint.", 5, "screw")
    db.T("stf", "A12", "Door-post stiffener 50 × 50 × 3 angle, about 199 long",
         "Inside the x = 0 noggins at |y| = 1 400, 1 500 and 1 600: one leg on the noggin web, the other standing under the top flange below the front wall. Slid in from the coped end on the bench, tapped tight between the flanges, 3 screws.", 5, "cleat")
    for li, (w, d, xa, xe, role, t) in enumerate(LONG):
        key = {"rail": "lp", "wall": "wp", "edge": "ep"}[role]
        db.add(key, f"L{li + 1} at y = {w:g}", boxes=c_section(w, d, xa, xe, Z_S, t), length=xe - xa)
        if role in ("rail", "wall"):
            yb = w + d * PB_BOLT_Y
            for k, (xb, dd) in enumerate(zip(PFCX, PFC_DIR)):
                xc = xb + dd * 32.5
                if xc < xa or xc > xe:
                    continue
                z = Z_S + t
                cyl = [("z", xc, yb, z + M12["hw_t"] / 2, M12["hw_r"], M12["hw_t"], 18, "wash", 0),
                       ("z", xc, yb, z + M12["hw_t"] + M12["lock_h"] / 2, M12["head_r"], M12["lock_h"], 6, "bolt", 0)]
                db.add("pb" if role == "rail" else "pbw", f"L{li + 1} on C{k + 1}" + (" (tight: fixed point)" if k in FIXED_PFCS else " (snug, slides)"),
                       cyls=cyl, through=["stud", "slot", "lp", "wp"])
                if k in FIXED_PFCS:
                    db.add("slot", f"L{li + 1} round 16 hole at C{k + 1}", cyls=[("z", xc, yb, z + 0.15, SLOT["c2"] / 2, 0.3, 18, "hole", 0)])
                else:
                    db.add("slot", f"L{li + 1} 16 × 46 slot at C{k + 1}", boxes=[bx(xc - SLOT["front"], xc + SLOT["rear"], yb - SLOT["w"] / 2, yb + SLOT["w"] / 2, z + 0.05, z + 0.35, "hole")])
        if role == "edge":
            yb = w + d * EDGE_BOLT_Y
            for k in range(len(PFCX) - 1):
                xm = PFCX[k] + 300 + 32.5
                if xm < xa or xm > xe:
                    continue
                db.add("eb", f"L{li + 1} to beam flange, bay {k + 1}", cyls=bolt_stack("z", (xm, yb, Z_S + t), -1, EDGE_BOLT_L, t + SHEET_T + HB["tf"], M10),
                       through=["ep", "sheet", "sheetc", "hb"])
    # noggins, cleats and their screws
    nc = NOG_CLEAT
    zc0 = Z_S + (PD - nc["L"]) / 2
    for g in nog_pieces():
        xw, fd, nm, j = g["xw"], g["fd"], g["nm"], g["j"]
        ya, yb, ca, cb = g["ya"], g["yb"], g["ca"], g["cb"]
        L = yb - ya
        db.add("nog", f"Noggin {nm}, x = {xw:g}, between y = {g['wa']:g} and {g['wb']:g} ({L:.0f} long" +
               (", coped " + ("both ends" if ca and cb else "one end") if ca or cb else "") + ")",
               boxes=c_section_y(xw, fd, ya, yb, Z_S, T_STD, ca, cb), length=L, meta=dict(L=round(L), cope=int(ca) + int(cb), row=xw))
        if xw == X0:        # apron front row sits on C1: screwed down through the sheet, 16 behind the filler joint
            f0 = ya + (COPE["back"] if ca else 0) + 40
            f1 = yb - (COPE["back"] if cb else 0) - 40
            cand = [f0, (f0 + f1) / 2, f1] if f1 - f0 > 300 else [(f0 + f1) / 2]
            for yy in [c for c in cand if abs(c) < PFC_HALF - 20]:
                db.add("nps", f"Noggin {nm} to C1", cyls=screw("z", (SHEET_X0 + 16, yy, Z_S + T_STD), -1, 32, *WAFER), through=["nog", "sheet", "sheetc", "pfc"])
        xi = xw + fd * T_STD
        out_n = xw in (X0, X1) or (xw == XT and min(abs(g["wa"]), abs(g["wb"])) >= 1200 - 1)
        for side, web, yface, sgn in (("a", j, g["fa"], 1), ("b", j + 1, g["fb"], -1)):
            if xw == X1 and LONG[web][4] == "edge":
                continue            # rear closer: no cleat at the edge purlin; the tongue slides loose inside its C
            legN = bx(xi, xi + fd * nc["t"], yface, yface + sgn * nc["leg"], zc0, zc0 + nc["L"])
            legP = bx(xi, xi + fd * nc["leg"], yface, yface + sgn * nc["t"], zc0, zc0 + nc["L"])
            db.add("ncl", f"Cleat, noggin {nm} at y = {(g['wa'] if side == 'a' else g['wb']):g}", boxes=[legN, legP])
            yg = yface + sgn * nc["gauge"]
            for zz in nc["zn"]:
                if out_n:
                    db.add("nso", f"Cleat screw from outside, noggin {nm}", cyls=screw("x", (xw, yg, zc0 + zz), fd, 25, *WAFER), through=["ncl", "nog"])
                else:
                    db.add("ns", f"Cleat screw into noggin web, {nm}", cyls=screw("x", (xi + fd * nc["t"], yg, zc0 + zz), -fd, NS_L, *HEX12, hexhead=True), through=["ncl", "nog"])
            xg = xi + fd * nc["gauge"]
            btb = g["i0"] < web < g["i1"]
            for zz in nc["zp"]:
                if btb:
                    if side == "b":
                        db.add("ns3", f"Through screw, back-to-back cleats on L{web + 1}, {nm}", cyls=screw("y", (xg, yface - nc["t"], zc0 + zz), 1, 32, *HEX12, hexhead=True),
                               through=["ncl", "lp", "wp", "ep"])
                elif LONG[web][4] == "edge":
                    db.add("nso", f"Cleat screw from outside the edge purlin, {nm}", cyls=screw("y", (xg, LONG[web][0], zc0 + zz), sgn, 25, *WAFER), through=["ncl", "ep"])
                else:
                    db.add("ns", f"Cleat screw into purlin web L{web + 1}, {nm}", cyls=screw("y", (xg, yface + sgn * nc["t"], zc0 + zz), -sgn, NS_L, *HEX12, hexhead=True),
                           through=["ncl", "lp", "wp", "ep"])
    # door-post stiffeners inside the x = 0 noggins
    for (xw, fd, i0, i1, nm) in NOG:
        if xw != 0:
            continue
        xi = xw + fd * T_STD
        z0, z1 = Z_S + T_STD, Z_P - T_STD
        for y, sig in stiffeners():
            legB = bx(xi, xi + fd * STIFF["leg"], y - 1.5, y + 1.5, z0, z1)
            legA = bx(xi, xi + fd * STIFF["t"], y - sig * 1.5, y + sig * (STIFF["leg"] - 1.5), z0, z1)
            db.add("stf", f"Door-post stiffener at y = {y:g}", boxes=[legB, legA])
            for zz in (50, 100, 150):
                db.add("ns", f"Stiffener screw at y = {y:g}", cyls=screw("x", (xi + fd * STIFF["t"], y + sig * 23.5, z0 + zz), -fd, NS_L, *HEX12, hexhead=True), through=["stf", "nog"])

    # ------------------------------------------------------------ phase 6: insulation
    db.T("soft", "N2", "Soft stone-wool roll inside the C", "Unfaced loft roll, folded double and pushed in past the lips, before the slab goes down. Cut round the studs' nuts and the door-post stiffeners.", 6, "soft", unit="m")
    db.T("wool1", "N1", "Rockwool slab 100 mm, layer 1", "Cut square to fit between purlins: tight to the web on the closed side, tight to the lips on the open side.", 6, "wool", unit="piece")
    db.T("wool2", "N1", "Rockwool slab 100 mm, layer 2", "Joints staggered 600 from layer 1. Never proud of the purlin tops (0 to 5 below is fine): shave any proud spot with a rasp board run along the purlins.", 6, "wool", unit="piece")
    for li, (w, d, xa, xe, role, t) in enumerate(LONG):
        x0 = max(xa, XT + T_STD) + 0.5
        y0, y1 = sorted((w + d * (t + 0.5), w + d * (PB - t - 0.5)))
        db.add("soft", f"Inside L{li + 1}", boxes=[bx(x0, xe - T_STD - 0.5, y0, y1, Z_S + t + 0.5, Z_P - t - 0.5)], length=xe - x0)
    stf_y = [tuple(sorted((y - sig * 1.5, y + sig * (STIFF["leg"] - 1.5)))) for y, sig in stiffeners()]
    for (xw, fd, i0, i1, nm) in NOG:
        if xw < XT:
            continue
        for j in range(i0, i1):
            wa, wb = WEBS[j], WEBS[j + 1]
            x0, x1 = sorted((xw + fd * (T_STD + 0.5), xw + fd * (PB - T_STD - 0.5)))
            segs = [(wa + 80, wb - 80)]
            if xw == 0:
                for a, b in stf_y:
                    segs = [s for seg in segs for s in ((seg[0], a - 1), (b + 1, seg[1])) if s[1] - s[0] > 5] if any(seg[0] < b and a < seg[1] for seg in segs) else segs
            for a, b in segs:
                db.add("soft", f"Inside noggin {nm}", boxes=[bx(x0, x1, a, b, Z_S + 2.5, Z_P - 2.5)], length=b - a)
    dirs = [l[1] for l in LONG]
    gaps = []
    for j in range(7):
        wa, da, ta = WEBS[j], dirs[j], LONG[j][5]
        wb, dbb, tb = WEBS[j + 1], dirs[j + 1], LONG[j + 1][5]
        ya = wa + (PB if da > 0 else 0)
        yb = wb - (PB if dbb < 0 else 0)
        gaps.append((j, ya, yb))
    rows = sorted([(xw, fd, i0, i1) for (xw, fd, i0, i1, nm) in NOG if xw >= XT], key=lambda r: r[0])
    for j, ya, yb in gaps:
        cuts = []
        for xw, fd, i0, i1 in rows:
            if i0 <= j < i1:
                cuts.append(tuple(sorted((xw, xw + fd * PB))))
        segs, cur = [], XT
        for a, b in sorted(cuts):
            if a > cur + 1:
                segs.append((cur, a))
            cur = max(cur, b)
        if X1 > cur + 1:
            segs.append((cur, X1))
        Wd = yb - ya
        across = [Wd] if Wd <= SLAB["W"] else [SLAB["W"], Wd - SLAB["W"]]
        for layer in (1, 2):
            z0 = Z_W0 + (layer - 1) * SLAB["T"]
            acr = across if layer == 1 else list(reversed(across))
            for xa, xe in segs:
                xs = [xa]
                x = xa + (SLAB["L"] if layer == 1 else SLAB["L"] / 2)
                while x < xe - 1:
                    xs.append(x)
                    x += SLAB["L"]
                xs.append(xe)
                y = ya
                for wy in acr:
                    for a, b in zip(xs[:-1], xs[1:]):
                        db.add("wool1" if layer == 1 else "wool2", f"Layer {layer}, gap {j + 1}: {b - a:.0f} × {wy:.0f}",
                               boxes=[bx(a + 0.5, b - 0.5, y + 0.5, y + wy - 0.5, z0 + 0.2, z0 + SLAB["T"] - 0.2)])
                    y += wy

    # ------------------------------------------------------------ phase 7: pans, base plates, runners, rails, welds, bolts, stops
    tongue = PAN_NOTCH["y"] - (VR[-1] + PAN_GAP_B)
    db.T("pan", "S3–S8", "3 mm galv floor pan",
         f"Laid loose between the rails; the long edges tuck under the base plates and slide ({BASE_W / 2 - PAN_GAP:g} on the web side, {BASE_W / 2 - PAN_GAP_B:g} on the bolt side). End laps 50, door-end piece on top. Outer runs turn up 80 at the wall; at each lap the upper piece's last 50 is notched {PAN_LAP_TRIM} in from the upstand face (upstand, bend and flat), so its flat lies inside the lower piece's upstand.", 7, "pan", unit="piece")
    db.T("pann", "S5a", "3 mm galv outer pan, notched at the front wall",
         f"First piece of each outer run: cut away for x < 60 beyond |y| = 1 490, so the front wall and its track stand on the x = 0 noggin. The {tongue:g} tongue runs out through the door opening. Notched flat, before folding. Handed: one left, one right.", 7, "pan", unit="piece")
    db.T("bp", "A8", "Rail base plate 180 × 10",
         "Centred on the rail purlin web, sitting on its 30 × 8 runner. Middle bolt in a round 13 hole (the plate's fixed point); the rest in 17 × 30 slots along the rail with a sleeve, so the hot plate slides on the purlin.", 7, "plate")
    db.T("run", "A13", "Runner 30 × 8 flat, welded under the base plate",
         "From the rail line 30 toward the purlin flange, ending 10 short of each plate end: it puts the wheel load straight onto the purlin web. Welded before the rail.", 7, "plate")
    db.T("vr", "A9", "V rail, 50 × 50 × 6 angle, apex up",
         f"Square-cut toes: it stands on its inner toe corners, apex {Z_V - Z_PLT:.1f} above the plate (38 to 39.6 with the toe radius; measure the first one). Stitch welded to the base plate in the shop, after the runner.", 7, "rail")
    db.T("weld", None, "Stitch weld, rail to base plate", "50 long, filling the 45° groove at both toes (5 leg on the plate), 200 centres staggered, with one within 10 of every rail end.", 7, "weld")
    db.T("rweld", None, "Stitch weld, runner to base plate", "40 long fillets on both edges of the runner at 250, staggered.", 7, "weld")
    db.T("rn", "F5", "M10 × 40 bolt, 30 OD washer, 6 mm spacer, steel rivnut (fixed)",
         "Middle bolt of each hot plate: round 13 hole, tight. Base plate bolts sit 58 off the rail line on the flange side.", 7, "bolt")
    db.T("rns", "F5", "M10 × 40 bolt, 30 OD washer, sleeve, 6 mm spacer, steel rivnut (sliding)",
         "Slotted hot-plate bolt: the 11 long sleeve stands on the spacer, so the bolt clamps tight while the plate slides under the washer with 0.5 to spare. Rivnut marked through a centring slug in the slot; at bolting each sleeve within ±1 of its slot centre.", 7, "bolt")
    db.T("pslot", None, "17 × 30 slot in the hot base plate", "Along the rail, centred on the bolt at 10 to 25 °C (7 travel each way).", 7, "hole")
    db.T("stop", "A10", "End stop, 100 × 100 × 10 angle, 140 long",
         f"Shop welded across the base plate at the rear: 6 fillet across the front heel and along both sides of the foot. Top {Z_PLT + STOP['leg']:.0f}, at least 10 above the wheel axle (rail top + groove-root radius): suits wheels with a groove-root radius up to about 50. Bigger wheels: 150 × 100 × 10, 150 leg up (top {Z_PLT + 150:.0f}); check the rack frame clears it.", 7, "cleat")
    xs_p = []
    a = PANX0
    while True:
        b = min(a + PAN_L, PANX1)
        xs_p.append((a, b))
        if b >= PANX1:
            break
        a = b - PAN_LAP
    for ri, (ya, yb) in enumerate(PANS):
        outer = ri in (0, len(PANS) - 1)
        so = -1 if ri == 0 else 1
        for k, (a, b) in enumerate(xs_p):
            last = k == len(xs_p) - 1
            lapx = b if last else b - PAN_LAP
            notch = outer and k == 0
            B = []
            if notch:
                yi = yb if so < 0 else ya                         # inner (tuck) edge
                B.append(bx(PAN_NOTCH["x"], lapx, ya, yb, Z_P, Z_P + PAN_T))
                B.append(bx(a, PAN_NOTCH["x"], yi, so * PAN_NOTCH["y"], Z_P, Z_P + PAN_T))
                xu = PAN_NOTCH["x"]
            else:
                B.append(bx(a, lapx, ya, yb, Z_P, Z_P + PAN_T))
                xu = a
            if not last:                                                     # rear 50 lies on the next piece
                la, lb = (ya + (PAN_LAP_TRIM if so < 0 else 0), yb - (PAN_LAP_TRIM if so > 0 else 0)) if outer else (ya, yb)
                B.append(bx(lapx, b, la, lb, Z_P + PAN_T, Z_P + 2 * PAN_T))
            if outer:
                yo = ya if so < 0 else yb
                B.append(bx(xu, lapx, yo, yo - so * PAN_T, Z_P, Z_P + PAN_UP))
            w_ = yb - ya
            db.add("pann" if notch else "pan", f"Run {ri + 1}, piece {k + 1}: {b - a:.0f} long × {w_:.0f} wide" + (f" + {PAN_UP} upstand" if outer else "") +
                   (", notched at the front wall" if notch else ""), boxes=B,
                   meta=dict(w=round(w_), L=round(b - a), up=outer, notch=notch, hand=("L" if so < 0 else "R") if notch else ""))
    for li, (w, d, xa, xe, role, t) in enumerate(LONG):
        if role != "rail":
            continue
        for (p0, p1, hot) in ((HOT0, HOT_SPLICE[0], True), (HOT_SPLICE[1], HOT1, True), (COLD0, COLD1, False)):
            if not hot:
                db.T("bpc", "A8c", "Cold rail base plate 180 × 10, 697", "On the apron, on its own runner. Bolted tight through round 13 holes: it stays cold.", 8, "plate")
                db.T("runc", "A13c", "Runner 30 × 8 under the cold base plate", "As the hot plates.", 8, "plate")
                db.T("vrc", "A9c", "Cold V rail, 697", "Apron rail, lined up with the hot rail across the 15 gap at the door line.", 8, "rail")
                db.T("rnc", "F5", "M10 × 40 bolt, 30 OD washer, 6 mm spacer, steel rivnut (apron)", "Cold base plate to purlin, round 13 holes, tight.", 8, "bolt")
            kb, kv, kr = ("bp", "vr", "run") if hot else ("bpc", "vrc", "runc")
            db.add(kb, f"Base plate on L{li + 1}, x {p0:g} to {p1:g}", boxes=[bx(p0, p1, w - BASE_W / 2, w + BASE_W / 2, Z_PLB, Z_PLT)], length=p1 - p0)
            r0, r1_ = p0 + RUNNER["end"], p1 - RUNNER["end"]
            db.add(kr, f"Runner under the plate on L{li + 1}, x {r0:g} to {r1_:g}", boxes=[bx(r0, r1_, w, w + d * RUNNER["w"], Z_P, Z_PLB)], length=r1_ - r0)
            for edge, off in ((w, 0), (w + d * RUNNER["w"], 125)):
                y0_, y1_ = (w - d * 4, w) if edge == w else (edge, edge + d * 4)
                for (sa, sb) in stitch(r0, r1_, 40, 250, off, 0):
                    db.add("rweld", f"Runner weld, L{li + 1}", boxes=[bx(sa, sb, y0_, y1_, Z_PLB - 4, Z_PLB, "weld")])
            r1 = min(p1, HOT_RAIL1) if hot and p1 == HOT1 else p1
            hv = Z_V - Z_PLT                                    # square-cut toes: stands on the inner toe corners
            poly = [(w - V_TOE_OUT, Z_PLT + hv - V_TOE_OUT), (w, Z_V), (w + V_TOE_OUT, Z_PLT + hv - V_TOE_OUT), (w + V_TOE_IN, Z_PLT),
                    (w, Z_V - 6 * math.sqrt(2)), (w - V_TOE_IN, Z_PLT)]
            db.add(kv, f"V rail on L{li + 1}, x {p0:g} to {r1:g}", prisms=[dict(x0=p0, x1=r1, poly=poly)], length=r1 - p0)
            for s in (-1, 1):
                for (sa, sb) in stitch(p0, r1, 50, 200, 0 if s < 0 else 100, 10):
                    db.add("weld", f"Rail weld, L{li + 1}", boxes=[bx(sa, sb, w + s * (V_TOE_IN + 3), w + s * (V_TOE_IN + 8.5), Z_PLT, Z_PLT + 5, "weld")])
            yb = w + d * BASE_BOLT_Y
            xb_ = plate_bolts(p0, p1)
            mid = len(xb_) // 2
            for bi, x in enumerate(xb_):
                sl = hot and bi != mid
                cyl = [("z", x, yb, Z_P + RIVNUT_HEAD / 2, 9.5, RIVNUT_HEAD, 18, "rivnut", 0), ("z", x, yb, Z_P - 9, 6.5, 18, 18, "rivnut", 0),
                       ("z", x, yb, Z_P + RIVNUT_HEAD + SPACER / 2, 12, SPACER, 18, "wash", 0)]
                if sl:
                    top = Z_P + RIVNUT_HEAD + SPACER + SLEEVE["L"]
                    cyl.append(("z", x, yb, top - SLEEVE["L"] / 2, SLEEVE["od"] / 2, SLEEVE["L"], 18, "wash", 0))
                else:
                    top = Z_PLT
                cyl += [("z", x, yb, top + 1.5, 15, 3, 18, "wash", 0), ("z", x, yb, top + 3 + 3.2, 9.24, 6.4, 6, "bolt", 0),
                        ("z", x, yb, top + 3 - 20, 5, 40, 18, "bolt", 0)]
                key = ("rns" if sl else "rn") if hot else "rnc"
                db.add(key, f"Base plate bolt on L{li + 1} at x = {x:g}" + (" (slotted)" if sl else (" (fixed)" if hot else "")), cyls=cyl,
                       through=["bp", "bpc", "lp", "pslot"])
                if sl:
                    db.add("pslot", f"Slot in the base plate on L{li + 1} at x = {x:g}",
                           boxes=[bx(x - HOT_SLOT[0] / 2, x + HOT_SLOT[0] / 2, yb - HOT_SLOT[1] / 2, yb + HOT_SLOT[1] / 2, Z_PLT + 0.02, Z_PLT + 0.3, "hole")])
        st = STOP
        xs = st["x"]
        db.add("stop", f"End stop on L{li + 1}", boxes=[bx(xs, xs + st["t"], w - st["L"] / 2, w + st["L"] / 2, Z_PLT, Z_PLT + st["leg"]),
                                                        bx(xs, xs + st["leg"], w - st["L"] / 2, w + st["L"] / 2, Z_PLT, Z_PLT + st["t"])])

    # ------------------------------------------------------------ phase 8: apron chequer plate
    db.T("chq", "S9", "6 mm chequer plate infill", "Between the cold rail base plates in front of the doors, on the apron noggins and the front closer.", 8, "chq")
    db.T("cs", "F3a", "12-24 × 25 wafer-head screw (chequer plate)", "Four per plate into the noggin flanges.", 8, "screw")
    for ya, yb in CHQ:
        db.add("chq", f"Chequer plate {yb - ya:.0f} × {CHQ_X[1] - CHQ_X[0]:.0f}", boxes=[bx(CHQ_X[0], CHQ_X[1], ya, yb, Z_P, Z_P + 6)])
        for xx in CHQ_SCREW_X:
            for yy in (ya + 30, yb - 30):
                db.add("cs", "Chequer plate screw", cyls=screw("z", (xx, yy, Z_P + 6), -1, 25, *WAFER), through=["chq", "nog"])

    # ------------------------------------------------------------ phase 9: wall base, flashing, then the oven (context)
    db.T("trk", "S12", "Wall base track, 1.2 galv U, 52 inside, 40 legs",
         f"Side tracks screwed to the wall purlins (the panels slide in them along the oven), x = 0 to {th(TRACK['side_x1'])}, 50 past the rear wall, in two {th(TRACK['joint'])} lengths butted at x = {th(TRACK['joint'])}; front tracks screwed to the x = 0 noggin and to the front panels (the oven's fixed point); rear track screwed to the rear panel only, loose on the x = 11 100 noggin.", 9, "sheet")
    db.T("gsk", "N3", "Glass-fibre gasket tape 50 × 3", "Under every wall panel, inside the track. Rated 550 °C or more.", 9, "soft", unit="m")
    db.T("tsf", "F3b", "10g-16 × 16 wafer-head self-drilling screw (track to floor)",
         "Side tracks at y = ±1 925, at most 600 apart and 25 each side of the butt joint; front tracks 3 each into the noggin flange. Wafer heads, because the panel stands on them.", 9, "screw")
    db.T("tsl", "F3f", "10g-16 × 16 hex self-drilling screw",
         "Track legs into the panel skin (front panels 2 per face, rear panel 7 on the outside face) and the edge flashings to the edge purlin and rear closer webs.", 9, "screw")
    db.T("fls", "S10", "Side edge flashing, 0.55 galv, 200 girth",
         "100 up behind the cladding (loose), 25 across the edge purlin, 55 down its web, 10 hem. Screwed to the edge purlin web only.", 9, "sheet")
    db.T("flr", "S11", "Rear edge flashing, 0.55 galv, 320 girth",
         "Over the rear closer and the purlin ends: 100 up (loose), 200 down, 10 hem, 75 returns at the corners lapped loose. Screwed to the rear closer only, so it moves with the purlins.", 9, "sheet")
    db.T("panel", None, "Oven wall panel (RDM, existing)", "50 mm panels standing in the base track on the gasket. Shown see-through.", 9, "oven")
    db.T("outer", None, "Outer insulation 200 mm (yours, later)", "Stands on the edge zone outside the wall track. Keep its cladding 25 clear of the floor's rear end, and notch the rear block round the side-track ends at both corners.", 9, "outer")
    tt, Lg = TRACK["t"], TRACK["leg"]
    for sg in (-1, 1):
        o0, o1, i0_, i1_ = sg * TRK_O0, sg * TRK_O1, sg * TRK_I0, sg * TRK_I1
        xs1, xj = TRACK["side_x1"], TRACK["joint"]
        for (ta, tb) in ((0, xj), (xj, xs1)):
            B = [bx(ta, tb, o0, o1, Z_P, Z_P + tt), bx(ta, tb, i1_, o1, Z_P, Z_P + Lg)]
            ia, ib = max(ta, TRACK["cut0"]), min(tb, TRACK["cut1"])
            if ib > ia:
                B.append(bx(ia, ib, o0, i0_, Z_P, Z_P + Lg))
            db.add("trk", f"Side wall track, {'left' if sg < 0 else 'right'}, x {ta:g} to {tb:g}", length=tb - ta, boxes=B)
        fy0, fy1 = sg * WALL["front_y"][0], sg * TRK_O0
        db.add("trk", f"Front wall track, {'left' if sg < 0 else 'right'}", length=abs(fy1 - fy0),
               boxes=[bx(-1 - tt, 51 + tt, fy0, fy1, Z_P, Z_P + tt), bx(-1 - tt, -1, fy0, fy1, Z_P, Z_P + Lg), bx(51, 51 + tt, fy0, fy1, Z_P, Z_P + Lg)])
        db.add("gsk", "Gasket under the side wall", boxes=[bx(0, xs1, sg * WALL["side"][0], sg * WALL["side"][1], Z_P + tt, Z_WALL)], length=xs1)
        db.add("gsk", "Gasket under the front wall", boxes=[bx(0, 50, fy0, sg * WALL["side"][0], Z_P + tt, Z_WALL)], length=abs(WALL["front_y"][1] - WALL["front_y"][0]))
        n = math.ceil((xs1 - 50) / 600 - 1e-9)
        for x in sorted([25 + (xs1 - 50) * i / n for i in range(n + 1)] + [xj - 25, xj + 25]):
            db.add("tsf", "Side track screw", cyls=screw("z", (round(x, 1), sg * 1925, Z_P + tt), -1, 16, *WAFER10), through=["trk", "wp", "gsk"])
        for yy in (1550, 1700, 1840):
            db.add("tsf", "Front track screw", cyls=screw("z", (25, sg * yy, Z_P + tt), -1, 16, *WAFER10), through=["trk", "nog", "gsk"])
        for yy in (1600, 1800):
            db.add("tsl", "Front track leg screw, outside", cyls=screw("x", (-1 - tt, sg * yy, Z_P + 25), 1, 16, *HEX10, hexhead=True), through=["trk", "panel"])
            db.add("tsl", "Front track leg screw, inside", cyls=screw("x", (51 + tt, sg * yy, Z_P + 25), -1, 16, *HEX10, hexhead=True), through=["trk", "panel"])
    rx0, rx1 = WALL["rear"][0] - 1, WALL["rear"][1] + 1
    db.add("trk", "Rear wall track", length=2 * TRK_O0,
           boxes=[bx(rx0 - tt, rx1 + tt, -TRK_O0, TRK_O0, Z_P, Z_P + tt), bx(rx0 - tt, rx0, -TRK_O0, TRK_O0, Z_P, Z_P + Lg), bx(rx1, rx1 + tt, -TRK_O0, TRK_O0, Z_P, Z_P + Lg)])
    db.add("gsk", "Gasket under the rear wall", boxes=[bx(WALL["rear"][0], WALL["rear"][1], -WALL["side"][0], WALL["side"][0], Z_P + tt, Z_WALL)], length=2 * WALL["side"][0])
    for yy in (-1800, -1200, -600, 0, 600, 1200, 1800):
        db.add("tsl", "Rear track leg screw", cyls=screw("x", (rx1 + tt, yy, Z_P + 25), -1, 16, *HEX10, hexhead=True), through=["trk", "panel"])
    # side flashing: 2 lengths per side lapped 100
    fl = FLASH
    pieces = [(XT, XT + 5800), (XT + 5800 - fl["lap"], X1)]
    for sg in (-1, 1):
        for (a, b) in pieces:
            db.add("fls", f"Side flashing, {'left' if sg < 0 else 'right'}, x {a:g} to {b:g}", length=b - a,
                   boxes=[bx(a, b, sg * (2150 - fl["t"]), sg * 2150, Z_P, Z_P + fl["up"]), bx(a, b, sg * 2150, sg * (EDGE + fl["t"]), Z_P, Z_P + fl["t"]),
                          bx(a, b, sg * EDGE, sg * (EDGE + fl["t"]), Z_P - fl["down"], Z_P),
                          bx(a, b, sg * (EDGE + fl["t"]), sg * (EDGE + 2 * fl["t"]), Z_P - fl["down"], Z_P - fl["down"] + fl["hem"])])
        xend = X1 - fl["ret"] - 15                 # the last one clear of the rear flashing's corner return
        xsf = [XT + 50 + 600 * i for i in range(20) if XT + 50 + 600 * i <= xend - 300] + [xend, XT + 5800 - fl["lap"] / 2]
        for x in sorted(xsf):
            db.add("tsl", "Side flashing screw", cyls=screw("y", (x, sg * (EDGE + fl["t"]), Z_P - 17), -sg, 16, *HEX10, hexhead=True), through=["fls", "ep"])
    # rear flashing, standing off the closer by the wafer heads of the outside-driven cleat screws
    xf = X1 + FL_OFF
    db.add("flr", "Rear flashing", length=2 * EDGE,
           boxes=[bx(xf, xf + fl["t"], -EDGE - 3 * fl["t"], EDGE + 3 * fl["t"], Z_P - 200, Z_P + fl["up"]),
                  bx(xf + fl["t"], xf + 2 * fl["t"], -EDGE - 3 * fl["t"], EDGE + 3 * fl["t"], Z_P - 200, Z_P - 200 + fl["hem"])] +
                 [bx(X1 - fl["ret"], xf, sg * (EDGE + 2 * fl["t"]), sg * (EDGE + 3 * fl["t"]), Z_P - fl["down"], Z_P) for sg in (-1, 1)])
    for g in nog_pieces():
        if g["xw"] != X1:
            continue
        a = g["ya"] + (COPE["back"] if g["ca"] else 0) + 20
        b = g["yb"] - (COPE["back"] if g["cb"] else 0) - 20
        n = max(1, math.ceil((b - a) / 600))
        for i in range(n):
            y = a + (b - a) * (i + 0.5) / n
            db.add("tsl", "Rear flashing screw", cyls=screw("x", (xf + fl["t"], round(y, 1), Z_P - 17), -1, 16, *HEX10, hexhead=True), through=["flr", "nog"])
    zt, H = Z_WALL, WALL["H"]
    for sg in (-1, 1):
        db.add("panel", "Side wall", boxes=[bx(0, WALL["side_x"][1], sg * WALL["side"][0], sg * WALL["side"][1], zt, zt + H)])
        db.add("panel", "Front wall beside the doors", boxes=[bx(0, 50, sg * WALL["front_y"][0], sg * WALL["front_y"][1], zt, zt + H)])
        db.add("outer", "Side outer insulation", boxes=[bx(XT, X1, sg * TRK_O1, sg * (2150 - fl["t"]), Z_P, zt + H + 100)])
    db.add("panel", "Rear wall", boxes=[bx(WALL["rear"][0], WALL["rear"][1], -WALL["side"][0], WALL["side"][0], zt, zt + H)])
    zn = Z_P + Lg + 5                                   # rear block notched round the side-track ends, 25 past them
    xn = TRACK["side_x1"] + 25
    db.add("outer", "Rear outer insulation", boxes=[bx(rx1 + tt, X1, -TRK_O1, TRK_O1, zn, zt + H + 100), bx(rx1 + tt, X1, -TRK_O0, TRK_O0, Z_P, zn)] +
           [bx(xn, X1, sg * TRK_O0, sg * TRK_O1, Z_P, zn) for sg in (-1, 1)])
    return db


# ---------------------------------------------------------------- clash check
FASTENER_TYPES = {"anc", "cb", "stud", "pb", "pbw", "eb", "ss", "st", "ns", "ns3", "nso", "nps", "rn", "rns", "rnc", "cs", "slot", "pslot",
                  "weld", "rweld", "tsf", "tsl"}
SOFT_TYPES = {"soft", "wool1", "wool2", "outer", "panel", "slab", "gsk"}
LAPS = [{"sheet", "sheetc", "sfill"}, {"pan", "pann"}, {"fls"}]
HARD_VS_OVEN = {"pan", "pann", "bp", "bpc", "run", "runc", "chq", "stop", "vr", "vrc", "trk", "fls", "flr", "weld", "rweld"}
SCREW_TYPES = {"ss", "st", "ns", "ns3", "nso", "nps", "cs", "tsf", "tsl"}


def _items(db, keys_in=None, keys_out=()):
    items = []
    for pi, p in enumerate(db.parts):
        k = db.types[p["t"]]["key"]
        if (keys_in is not None and k not in keys_in) or k in keys_out:
            continue
        for b in p["b"]:
            items.append((b[0], b[1], b[2], b[3], b[4], b[5], pi))
        for c in p["c"]:
            ax, cx, cy, cz, r, L = c[0], c[1], c[2], c[3], c[4], c[5]
            h = L / 2
            items.append((cx - (h if ax == "x" else r), cx + (h if ax == "x" else r), cy - (h if ax == "y" else r), cy + (h if ax == "y" else r),
                          cz - (h if ax == "z" else r), cz + (h if ax == "z" else r), pi))
    return items


def _sweep(items, tol, test):
    items = sorted(items, key=lambda b: b[0])
    active = []
    for b in items:
        active = [a for a in active if a[1] > b[0] + tol]
        for a in active:
            if a[6] == b[6]:
                continue
            ox = min(a[1], b[1]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[2], b[2])
            oz = min(a[5], b[5]) - max(a[4], b[4])
            if ox > tol and oy > tol and oz > tol:
                test(a[6], b[6], ox, oy, oz)
        active.append(b)


def clashes(db, tol=0.4):
    """Box-vs-box overlaps between solid parts that should only touch.  Fasteners are checked only against
    parts they are not meant to pass through.  The oven panels and outer insulation are checked against the
    floor's top (pans, plates, rails, tracks, flashing), and screw shanks against each other on a common axis."""
    out = {}

    def rec(ka, kb, la, lb, ox, oy, oz):
        out.setdefault(tuple(sorted((ka, kb))), []).append((la, lb, round(ox, 1), round(oy, 1), round(oz, 1)))

    def solid(ia, ib, ox, oy, oz):
        pa, pb = db.parts[ia], db.parts[ib]
        ka, kb = db.types[pa["t"]]["key"], db.types[pb["t"]]["key"]
        if kb in pa["through"] or ka in pb["through"]:
            return
        if ka in FASTENER_TYPES and kb in FASTENER_TYPES:
            return
        if any({ka, kb} <= s for s in LAPS):
            return
        rec(ka, kb, pa["l"], pb["l"], ox, oy, oz)
    _sweep(_items(db, keys_out=SOFT_TYPES), tol, solid)

    def oven(ia, ib, ox, oy, oz):
        pa, pb = db.parts[ia], db.parts[ib]
        ka, kb = db.types[pa["t"]]["key"], db.types[pb["t"]]["key"]
        if ({ka, kb} & {"panel", "outer"}) and ({ka, kb} & HARD_VS_OVEN):
            rec(ka, kb, pa["l"], pb["l"], ox, oy, oz)
    _sweep(_items(db, keys_in=HARD_VS_OVEN | {"panel", "outer"}), tol, oven)
    # screw shanks on a common axis (back-to-back cleats and the like)
    sh = []
    for pi, p in enumerate(db.parts):
        if db.types[p["t"]]["key"] in SCREW_TYPES and len(p["c"]) >= 2:
            c = p["c"][1]
            ax = c[0]; a = "xyz".index(ax); pos = c[1:4]
            sh.append((ax, [pos[i] for i in range(3) if i != a], pos[a] - c[5] / 2, pos[a] + c[5] / 2, c[4], pi))
    by = {}
    for s in sh:
        by.setdefault((s[0], round(s[1][0] / 20), round(s[1][1] / 20)), []).append(s)
    seen = set()
    for (ax, gx, gy), lst in by.items():
        cand = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                cand += by.get((ax, gx + dx, gy + dy), [])
        for s in lst:
            for t in cand:
                if s[5] >= t[5] or (s[5], t[5]) in seen:
                    continue
                d = math.hypot(s[1][0] - t[1][0], s[1][1] - t[1][1])
                if d < s[4] + t[4] + 0.5 and min(s[3], t[3]) - max(s[2], t[2]) > tol:
                    seen.add((s[5], t[5]))
                    rec(db.types[db.parts[s[5]]["t"]]["key"], db.types[db.parts[t[5]]["t"]]["key"], db.parts[s[5]]["l"], db.parts[t[5]]["l"],
                        round(min(s[3], t[3]) - max(s[2], t[2]), 1), round(d, 1), 0)
    return out


def W(x, y, z):
    """plan mm -> world metres (X = x, Y = z, Z = -y)"""
    return [round(x / 1000, 4), round(z / 1000, 4), round(-y / 1000, 4)]


# ---------------------------------------------------------------- connection catalogue
def cam(x, y, z, az, el, d):
    """Camera d mm from target (x, y, z), azimuth az degrees from +x toward +y, elevation el degrees."""
    a, e = math.radians(az), math.radians(el)
    return W(x + d * math.cos(e) * math.cos(a), y + d * math.cos(e) * math.sin(a), z + d * math.sin(e)), W(x, y, z)


def V(name, stage, tgt, az, el, d, note="", **kw):
    p, t = cam(*tgt, az, el, d)
    return dict(name=name, stage=stage, close=True, p=p, t=t, note=note, **kw)


def stack(L, plies, under_head=(), under_nut=(), nut=None):
    """Bolt stack-up: returns (grip, used, past) where past = thread left beyond the nut."""
    grip = sum(t for _, t in plies)
    used = sum(t for _, t in under_head) + grip + sum(t for _, t in under_nut) + (nut[1] if nut else 0)
    return round(grip, 1), round(used, 1), round(L - used, 1)


def conns():
    """Every kind of joint in the floor: what it joins, the fastener, the stack-up and a 3D view of one."""
    out = []

    def C(id, name, keys, fastener, plies, check, access, view, under_head=(), under_nut=(), nut=None, L=None, note="", qty=None):
        e = dict(id=id, name=name, keys=keys, fastener=fastener, plies=[[n, t] for n, t in plies], check=check, access=access, view=view, note=note)
        if qty:
            e["qty"] = qty
        if L:
            g, u, past = stack(L, plies, under_head, under_nut, nut)
            e["stack"] = [[n, t] for n, t in under_head] + [[n, t] for n, t in plies] + [[n, t] for n, t in under_nut] + ([[nut[0], nut[1]]] if nut else [])
            e["grip"], e["used"], e["past"], e["L"] = g, u, past, L
        else:
            e["grip"] = round(sum(t for _, t in plies), 1)
        out.append(e)
    W12, W12H, NUT12, LOCK12 = ("washer 24 OD", 2.5), ("heavy washer 30 OD", 3.0), ("nut M12", 10.8), ("lock nut M12 (all-metal)", 13.0)
    W10, W10H, NUT10 = ("washer", 2.0), ("washer 30 OD", 3.0), ("nut M10", 8.4)
    p, hb, ct = PFC, HB, CLEAT
    x_c2, y_web = PFCX[1], BEAM_C - HB["tw"] / 2
    xs2 = PFCX[1] + 32.5
    # frame
    C("cleat-pfc", "PFC end cleat to PFC web", ["cb"], "M12 × 40 bolt, grade 8.8, 2 washers, nut",
      [("PFC web", p["tw"]), ("cleat 150 leg", ct["t"])],
      "Bolts at 89 and 124 from the beam web face, 62.5 up (cleat centre). Cleat 150 leg shop drilled 14; the PFC web drilled 14 through it once the cleat is in place.",
      "Drill along the PFC from the open side of the channel (drill body in the bay). Head on the back of the PFC web, nut inside the channel on the cleat.",
      V("PFC end cleat", 2, (x_c2 + 45, y_web - 70, 62.5), -35, 24, 460, "C2, right-hand end. The 80 long cleat sits inside the channel: 2 bolts through the PFC web, 2 through the beam web."),
      under_head=[W12], under_nut=[W12], nut=NUT12, L=40)
    C("cleat-beam", "PFC end cleat to I-beam web", ["cb"], "M12 × 40 bolt, grade 8.8, 2 washers, nut",
      [("I-beam web", hb["tw"]), ("cleat 90 leg", ct["t"])],
      f"Bolts at gauge {CLEAT_BEAM_GAUGE} from the PFC web, {CLEAT_BEAM_Z[0]:g} and {CLEAT_BEAM_Z[1]:g} up, 40 apart. Fit order: lower the bare PFC between the flange tips (4 090 into 4 100), then slide each cleat in under the beam top flange and along into the channel. Stand it on a 13.5 packer on the beam bottom flange, heel hard on both webs, and G-clamp the 150 leg to the PFC web. Drill web and leg together from outside the beam with a pistol drill on its side or a right-angle drill: 6 pilot, then 14. A mag drill does not fit between the root fillets.",
      "From outside the beam (the outer channel is open). Nut inside the channel, ring spanner along the bay.",
      V("Cleat, cut at mid height", 2, (x_c2 + 40, y_web - 60, 40), -60, 62, 420, "Cut at the cleat's mid height, looking down: PFC web, both cleat legs, the beam web and all four bolts.", cz=62.5),
      under_head=[W12], under_nut=[W12], nut=NUT12, L=40)
    xm = PFCX[0] + PFC["b"] + (PFCX[1] - PFCX[0] - PFC["b"]) / 2
    tip = BEAM_C - HB["b"] / 2
    C("anchor", "Anchor tab to slab", ["tab", "anc", "apack"], "M12 × 160 chemical anchor stud, 110 embedded, 30 OD washer, nut",
      [("slotted pack", SHIM), ("anchor tab", ANCHOR_TAB["t"])],
      "Tab butt welded to the bottom-flange tip, both sides, underside ground flush. Hole 16, 40 in from the tip. Slotted 75 × 150 pack under the tab and flange. Drill 14 through the tab and pack slot until the hole is 110 into the concrete: depth stop at 120 + pack below the tab top (126 for a 6 pack). Blow, brush, blow; inject; set the stud (it stands 34 above the tab top on a 6 pack); fill the hole in the tab. Torque about 40 Nm after the resin has cured, against a tight pack.",
      "Straight down from above, before the sheet. The tab sticks out 80 past the top flange.",
      V("Anchor tab, cut", 2, (xm, tip - ANCHOR_TAB["hole_in"], 10), 205, 22, 430, "Cut through the anchor: the tab on its slotted pack, the stud in the slab, the beam flange on the same pack.", cx=xm),
      under_nut=[W12H], nut=NUT12, L=160 - 110)
    C("packs", "Steel packs (no grout)", ["shim", "apack"], "Steel packs 75 × 75 (75 × 150 slotted at the anchors), plates 1, 2, 5 and 10",
      [("pack (nominal)", SHIM)],
      "Under each beam at every PFC, under each PFC at every purlin stud line, and the slotted packs under the anchor tabs. Survey all 182 pack spots on the slab first; the 6 pack goes on the highest beam or anchor spot, and any PFC spot more than 4 above it is ground down. Level the beam tops to ±2 over 12 m. At most 3 plates per pack (1, 2, 5, 10 make every size from 2 to 17), thickest on top. Beam packs stand 5 past the outer flange tip and PFC packs 5 past each flange edge: tack them there once level. The slotted anchor packs are clamped by the anchor nut, not tacked. A 6 gap is too thin to grout, so the packs are the permanent bearing.",
      "Packs go in from the side as the frame is levelled.",
      V("Packs", 2, (PFCX[2] + 40, 1238, 2), -42, 9, 420, "Inside a bay, low down: packs under the PFC at the purlin stud lines and under the beam."))
    C("stud", "Purlin stud, shop welded under the PFC", ["stud"], "M12 × 35 set screw, class 4.6, plain, low-carbon (certificate); two 4 fillets × 15",
      [("PFC top flange", p["tf"])],
      "124 studs: x = PFC back + 32.5 (C21: 11 267.5); y = ±238 and ±1 238 on C1 to C21, ±1 912 on C2 to C21. Drill 13 from a jig so each line of studs is straight to ±1.5. Set screws class 4.6 plain, cold-forged low-carbon with a certificate (C 0.25 % max, S 0.05 % max, no lead): class 4.6 alone does not guarantee a weldable steel, and galv or zinc-plated bolts must not be welded. Weld with the PFC upside down: turn each head so two flats face along the PFC and weld those two (4 fillet over the full flat, wrapped round both corners, about 15 each). Cold galv the head and weld only, not the thread. Before the PFC leaves the shop, run a plain nut down onto a 12 to 16 spacer on each stud (a short tube or stacked washers, so the nut is fully on the thread) and torque to 30 Nm, no more; grind out and re-weld any stud that turns.",
      "In the shop, from inside the channel.",
      V("Purlin stud, shop welded", 2, (xs2, -238, 125), 62, 18, 330, "Cut through the C2 stud: the head welded under the PFC top flange on its two flats, the thread standing 27.5 above it.", cy=-238))
    # sheet
    xj = SHEET_COLS[1][0]
    C("sheet-pfc", "1.2 sheet to PFC top flange", ["ss"], "12-24 × 25 wafer-head self-drilling screw, #5 point",
      [("1.2 sheet", SHEET_T), ("PFC top flange", p["tf"])],
      f"Steel {SHEET_T + p['tf']:g} thick, #5 point drills 4.5 to 12.5. 300 centres along each PFC, kept 12 clear of the purlin strips. At an end joint (C1, C6, C11, C16): a row 16 each side of the joint, and R12 half notches round the studs.",
      "From above.",
      V("Sheet end joint", 3, (xj, -540, 120), 78, 13, 210, "Cut along the floor through a screw row: two sheet ends meet on the middle of the C6 flange, one screw row each side.", cy=-540))
    C("sheet-c1", "Filler strip on C1", ["sfill", "ss"], "1.2 filler strip, 32.5 wide; 12-24 × 25 wafer screws",
      [("1.2 strip or sheet", SHEET_T), ("C1 top flange", p["tf"])],
      "The four rear sheets are cut to 2 967.5; their 32.5 offcuts go on the front half of C1 (x −700 to −667.5), same rows. C1 then has a normal joint: screw rows at −683.5 and −651.5, and the purlin ends, studs and the apron noggin all sit on full plies.",
      "From above.",
      V("Filler strip on C1, cut", 3, (X0 + 32.5, -1440, 120), 75, 14, 240, "Cut along C1: the 32.5 filler strip and the first sheet meet on the middle of the C1 flange, one screw row each side.", cy=-1440))
    C("sheet-beam", "1.2 sheet to I-beam top flange", ["ss"], "12-24 × 25 wafer-head self-drilling screw, #5 point",
      [("1.2 sheet", SHEET_T), ("I-beam top flange", hb["tf"])],
      "Steel 10.2 thick. One row at y = ±2 070, 300 centres, between the wall and edge purlins.",
      "From above.",
      V("Sheet on the beam, cut", 3, (1532, 2070, 118), 72, 14, 260, "Cut along the floor through the edge screw row: sheet screwed into the I-beam top flange.", cy=2070))
    C("lap", "Sheet side lap", ["st"], "10g-16 × 16 wafer-head stitching screw",
      [("1.2 sheet", SHEET_T), ("1.2 sheet", SHEET_T)],
      "Laps 40 wide, stitched on the lap centre line two per bay, at PFC back + 210 and + 460: x = −490, −240, 110, 360 … 10 910, 11 160 (40 per lap). That keeps every stitch off the PFC flanges and clear of the noggins. No lap falls under a purlin.",
      "From above.",
      V("Sheet side lap", 3, (PFCX[5] + LAP_STITCH[0], -945, 124), 196, 14, 120, "Cut across a stitch screw: the two sheets overlap 40.", cx=PFCX[5] + LAP_STITCH[0]))
    # purlins
    yb4 = -200 - PB_BOLT_Y
    def _studs_on(role):                     # studs (and round fixed-point holes) under the purlins of one role
        on = [(k, L) for k, (xb, d) in enumerate(zip(PFCX, PFC_DIR)) for L in LONG if L[4] == role and L[2] <= xb + d * 32.5 <= L[3]]
        return len(on), sum(1 for k, _ in on if k in FIXED_PFCS)
    (n_rs, n_rr), (n_ws, n_wr) = _studs_on("rail"), _studs_on("wall")
    C("purlin-pfc", "Rail purlin on its studs (fixed at C1 and C2)", ["stud", "pb", "slot"], "M12 stud, 30 OD × 3 washer, all-metal lock nut",
      [("PFC top flange", p["tf"]), ("1.2 sheet", SHEET_T), ("purlin bottom flange (C20024)", T_RAIL)],
      f"Stud {PB_BOLT_Y} in from the purlin web, on the PFC flange centre. Round 16 holes at C1 and C2 (the fixed point, both cold, in front of the door line): nuts fully tight (about 30 Nm). Everywhere else snug, then back off a quarter turn so the purlin slides; the nut still holds it down with about 0.5 play (near the first and last three studs it may lift up to about 1 mm when hot, which is normal). Never tighten the slotted nuts or fit bigger washers.",
      "Washer and nut inside the C, through the open side: 3/8 drive 18 deep socket on a ratchet, handle out between the lips.",
      V("Purlin stud and nut, cut", 4, (xs2, yb4, 135), 208, 12, 330, "Cut through the fixed stud at C2: the head welded under the PFC flange, the sheet, the purlin flange, the 30 OD washer and the lock nut on top.", cx=xs2),
      under_nut=[W12H], nut=LOCK12, L=STUD["L"], qty=f"{n_rs} F1s + {n_rs} F1b; {n_rs - n_rr} slots + {n_rr} round holes")
    C("slot", "Purlin slot over the stud", ["slot"], "16 × 46 slot in the purlin bottom flange",
      [("purlin bottom flange", T_RAIL)],
      "Purlins are fixed at C1 and C2 and grow toward the rear only: up to about 22 at C21 at 180 °C. So from C3 back the slot runs 36 toward the door and 10 toward the rear of the stud, leaving 30 free. C1 and C2: round 16. The 30 OD washer bears 7 each side of the slot.",
      "Mark the stud positions on each purlin from the studs themselves, then cut the slots on the bench.",
      V("Purlin stud in its slot", 4, (PFCX[2] + 32.5 - 13, yb4, 128), 215, 58, 300, "Top of the purlin cut away: the lock nut and 30 OD washer over the 16 × 46 slot at C3, most of the slot toward the door.", cz=215), qty=f"{n_rs + n_ws - n_rr - n_wr} slots + {n_rr + n_wr} round holes")
    yw = -1950 + PB_BOLT_Y
    C("wall-pfc", "Wall purlin on its studs", ["stud", "pbw"], "M12 stud, 30 OD × 3 washer, all-metal lock nut",
      [("PFC top flange", p["tf"]), ("1.2 sheet", SHEET_T), ("purlin bottom flange (C20019)", T_STD)],
      "Same as the rail purlins. Wall purlins start at x = −200, so their first stud is at C2: round 16 hole, nut tight.",
      "As the rail purlins.",
      V("Wall purlin stud, cut", 5, (PFCX[2] + 32.5, yw, 140), 200, 14, 420, "Cut through a wall purlin stud at C3.", cx=PFCX[2] + 32.5),
      under_nut=[W12H], nut=LOCK12, L=STUD["L"], qty=f"{n_ws} F1s + {n_ws} F1b; {n_ws - n_wr} slots + {n_wr} round holes")
    xe = PFCX[1] + 300 + 32.5
    C("edge-beam", "Edge purlin to I-beam top flange", ["eb"], "M10 × 30 bolt, grade 8.8, 2 washers, nut",
      [("purlin bottom flange (C20019)", T_STD), ("1.2 sheet", SHEET_T), ("I-beam top flange", hb["tf"])],
      f"One per bay, mid-bay (x = PFC back + 332.5), {EDGE_BOLT_Y} in from the edge purlin web. Order: drill the edge purlin 13 on the bench, lay it in place and mark the sheet through its holes, lift it off, drill 11 through the sheet and beam flange from above, then bolt.",
      "Head inside the edge purlin C. Nut under the outer half of the beam top flange, from outside the platform.",
      V("Edge purlin bolt, cut", 5, (xe, 2085, 140), 192, 12, 560, "Cut through an edge purlin bolt: the I-beam, the sheet, the edge purlin and the bolt with its nut under the beam flange.", cx=xe),
      under_head=[W10], under_nut=[W10], nut=NUT10, L=EDGE_BOLT_L)
    # noggins
    C("nog-cope", "Noggin to purlin (coped end)", ["nog", "ncl", "ns"], "Cleat 50 × 50 × 3, 150 long; 4 × 12-24 × 22 hex self-drilling screws, #4 point",
      [("cleat", NOG_CLEAT["t"]), ("noggin web (C20019)", T_STD)],
      "Coped where the noggin meets the open side of a purlin: flanges cut back 80, web trimmed to 155 so it slides past the 20 lips. One screw line per leg, 32 from the heel (a driver fits): noggin leg at 35 and 115 up the cleat, purlin leg at 55 and 95. Fit and screw the x = −200 row before the x = 0 row: its noggin-leg screws face the door with only 195 to the x = 0 web.",
      "From the open side of the noggin, before the insulation.",
      V("Noggin cope and cleat", 5, (40, -1255, 230), 205, 52, 430, "Top flanges cut away: a front-wall noggin coped past the lips of the rail purlin, with its cleat and screws on one line.", cz=300))
    C("nog-btb", "Back-to-back cleats on one purlin web", ["ncl", "ns3"], "2 × 12-24 × 32 hex self-drilling screws through cleat, web and cleat",
      [("cleat", NOG_CLEAT["t"]), ("purlin web (C20024)", T_RAIL), ("cleat", NOG_CLEAT["t"])],
      "24 purlin webs have a noggin on both faces in the same row. Clamp both cleats flat to the web first, then drive 2 long screws from one side through all three plies (8.4, inside the #5 point's 4.5 to 12.5). None from the other side.",
      "From the wider bay; at L2 and L7 from the 740 side.",
      V("Back-to-back cleats, cut", 5, (NOG_CLEAT["gauge"] + T_STD, -200, 230), 185, 12, 330, "Cut along the through screws at the x = 0 row on L4: both cleats, the purlin web and the two long screws.", cx=NOG_CLEAT["gauge"] + T_STD))
    C("nog-pfc", "Apron front noggin on C1", ["nps"], "12-24 × 32 wafer-head self-drilling screw, #5 point",
      [("noggin bottom flange", T_STD), ("1.2 sheet", SHEET_T), ("C1 top flange", p["tf"])],
      "Only the x = −700 apron row is screwed down: 9 screws at x = −651.5, 16 behind the filler joint, 40 clear of the copes. It is cold and part of the fixed point at C1 and C2. The rear closer is not screwed down: it rides on the sheet over C21 and moves with the purlins.",
      "From inside the noggin C, through its open side.",
      V("Apron noggin on C1, cut", 5, (SHEET_X0 + 16, 0, 125), 75, 16, 260, "Cut through a screw: the apron front noggin on the filler strip and sheet over C1, screwed into the C1 flange.", cy=0))
    C("nog-out", "Cleat screws driven from outside", ["nso"], "12-24 × 25 wafer-head self-drilling screw, #5 point",
      [("noggin or edge purlin web", T_STD), ("cleat", NOG_CLEAT["t"])],
      "On the apron front (x = −700), the front closer beside the apron (|y| over 1 200), the rear closer and the edge purlins at the front corners. Mark the cleat position on the outside face, then drive through the web into the cleat. Flat heads outside, points inside: nothing sharp at shin height and the flashing lies flat.",
      "From outside.",
      V("Rear closer from outside", 5, (X1, -1200, 228), 20, 12, 420, "The rear face: wafer heads of the cleat screws driven in from outside, two per cleat."))
    C("stiffener", "Door-post stiffener", ["stf", "ns"], "50 × 50 × 3 angle, about 199 long; 3 × 12-24 × 22 hex screws, #4 point",
      [("stiffener leg", STIFF["t"]), ("noggin web", T_STD)],
      "Three in each x = 0 noggin beside the doors, at |y| 1 400, 1 500 and 1 600, so any door post centred between 1 350 and 1 650 sits over one. Cut to the measured clear height between the noggin flanges (about 199), heel sniped 8 × 8 both ends, tapped tight. Screws 25 from the heel at 50, 100 and 150 up.",
      "On the bench, before the noggin is cleated in: slide them in from the coped end.",
      V("Door-post stiffeners", 5, (30, 1500, 230), 25, 58, 560, "Top flange cut away: three stiffeners standing inside the front-wall noggin beside the door.", cz=300))
    C("box-edges", "Front closer and the wall noggins", ["nog"], "Noggins at x = −200 (closer), 0 (front wall), 11 100 (rear wall), 11 300 (closer)",
      [("noggin C20019", T_STD)],
      "The insulated box runs x = −200 to 11 300. The front wall track stands on the x = 0 noggin, the rear wall track on the x = 11 100 noggin.",
      "—",
      V("Front of the insulated box", 6, (-100, -1300, 300), 212, 34, 1500, "The apron (no insulation), the front closer at x = −200 and the front wall noggin at x = 0."))
    C("insul", "Insulation", ["soft", "wool1", "wool2"], "Soft stone-wool roll in each C; 2 × 100 rigid slab between purlins",
      [("slab layer 1", 100), ("slab layer 2", 100)],
      "Slab cut square: tight to the web on the closed side, tight to the lips on the open side. Joints staggered 600. Never proud of the purlin tops (0 to 5 below is fine): lay a straightedge across each pair of purlins and shave any proud spot with a long knife or a rasp board run along the purlin tops. Never pack slabs up.",
      "Soft roll first, pushed in past the lips and cut round the nuts and stiffeners, then the slab.",
      V("Insulation, cut", 6, (2500, 900, 220), 202, 30, 950, "Cut across the floor: soft roll packed inside each C; two layers of rigid slab between the purlins, joints staggered.", cx=2500),
      qty="{soft} N2 + {wool1} N1 (layer 1) + {wool2} N1 (layer 2)")
    # rails
    xr = plate_bolts(HOT0, HOT_SPLICE[0])[1]
    xmid = (plate_bolts(HOT0, HOT_SPLICE[0])[0] + xr) / 2
    C("runner", "Base plate on its runner", ["bp", "run", "rweld"], "30 × 8 flat runner, shop welded under the plate",
      [("runner", RUNNER["t"]), ("base plate", BASE_T)],
      "The runner runs from the rail line 30 toward the purlin flange, so it sits on the purlin web and its corner, right under the rail. 40 long fillets at 250 on both edges, staggered; weld it before the rail and check the plate is straight. It stops 10 short of each plate end.",
      "In the shop.",
      V("Runner, cut between bolts", 7, (xmid, 1200, 335), 200, 14, 330, "Cut between two bolts: the plate sits on the runner right over the purlin web; the pan edge slides in the 8 mm slot beside it.", cx=xmid),
      qty="{bp} A8 + {run} A13 + {rweld} stitch welds")
    C("baseplate", "Rail base plate to rail purlin", ["rns", "rn"], "M10 × 40 bolt, 30 OD × 3 washer, sleeve 16 OD × 11 (slots only), 24 OD × 6 spacer, steel rivnut",
      [("sleeve (slotted holes)", SLEEVE["L"]), ("spacer", SPACER), ("rivnut head", RIVNUT_HEAD)],
      f"Bolts {BASE_BOLT_Y} off the rail line on the flange side, 50 from each plate end (A8b: the last one at x = {th(STOP['x'] - 30)}, 30 in front of the end stop, clear of its foot), 500 max apart. Middle bolt of each hot plate: round 13, tight (the fixed point). The rest: 17 × 30 slots with a sleeve standing on the spacer, so the bolt is tight and the plate slides under the washer with 0.5 to spare. Rivnut head + spacer = 7.5, 0.5 under the runner, so the runner always bears. Slotted rivnuts are marked through a centring slug sitting in the slot; at bolting (10 to 25 °C) every sleeve sits within ±1 of its slot centre. High-temperature threadlocker (230 °C or more), about 25 Nm.",
      "From above. Rivnuts set in phase 4, before the soft roll.",
      V("Sliding bolt, cut", 7, (xr, 1240, 345), 158, 14, 330, "Cut through a slotted base-plate bolt: rivnut, 6 mm spacer, sleeve through the plate's slot, 30 OD washer, the runner on the web beside it.", cx=xr),
      under_head=[W10H], L=40, qty="{rns} F5 sliding (with F5s) + {rn} F5 fixed")
    C("vrail", "V rail to base plate", ["vr", "weld"], "Stitch weld 50 long at 200 centres, both toes, staggered",
      [("rail toe", 6)],
      f"Rail 50 × 50 × 6 angle, apex up, centred on the plate. The toes are square-cut, so it stands on its inner toe corners and the apex is {Z_V - Z_PLT:.1f} above the plate (38 to 39.6 with the toe radius: measure the first rail). Shop welded after the runner, the stitches filling the 45° groove at each toe. Every toe gets a weld within 10 of each rail end, so no end can spring under a wheel.",
      "In the shop.",
      V("V rail welds", 7, (3000, 1200, 372), 222, 38, 520, "Stitch welds both sides of the rail, staggered."),
      qty="{vr} A9 + {weld} stitch welds")
    C("splice", "Rail joint at x = 6 000", ["bp", "vr"], "12 gap in plate and rail",
      [("base plate", BASE_T)],
      "Door-end plates and rails 12 to 6 000 (5 988), rear ones from 6 012. Set the 12 gap with a spacer, line up and level the rail apexes across it, and break the rail-head edges 2 × 45°. A wheel barely notices 12.",
      "From above.",
      V("Rail joint", 7, (HOT_SPLICE[0] + 6, 200, 372), 232, 36, 520, "The 12 gap in plate and rail at x = 6 000, with a bolt each side."))
    C("door", "Door line rail joint", ["vrc", "bpc"], "15 gap, square cut",
      [("base plate", BASE_T)],
      "Hot rails start at x = 12; the cold apron rails end at x = −3. Ends square, lined up and level, rail-head edges broken 2 × 45°.",
      "From above.",
      V("Door joint", 8, (4, 200, 360), 205, 40, 620, "Hot rail and cold rail meet at the door line with a 15 mm square gap."))
    C("stop", "Rear end stop", ["stop"], "100 × 100 × 10 angle, 140 long, shop welded across the base plate",
      [("base plate", BASE_T)],
      f"Face at x = {STOP['x']:g}; top at {Z_PLT + STOP['leg']:.0f}. It must stand at least 10 above the wheel axle (rail top about {Z_V:.0f} + the wheel's groove-root radius), so it suits wheels with a groove-root radius up to about 50; for bigger wheels use 150 × 100 × 10, 150 leg up (top {Z_PLT + 150:.0f}), and check the rack frame clears {Z_PLT + 150:.0f}. 6 fillet across the front heel (140) and along both sides of the foot (2 × 100). Design force at least 10 kN per stop at axle height, for the engineer to confirm. The hot rail stops 10 short of it.",
      "In the shop.",
      V("Rear end stop", 7, (STOP["x"] + 30, 1200, 420), 210, 30, 620, "End stop welded across the base plate, its face above the wheel axle."))
    C("pans", "Floor pans", ["pan", "pann"], "3 mm galv, loose",
      [("pan", PAN_T)],
      f"Long edges tuck under the base plates in the 8 mm slot (2 clear even at a lap): {BASE_W / 2 - PAN_GAP:g} on the web side, {BASE_W / 2 - PAN_GAP_B:g} on the bolt side, where the edge stays 6 clear of the 24 OD spacers. End laps 50, door-end piece on top. Outer runs {PAN_OUT - VR[-1] - PAN_GAP_B:g} wide + 80 upstand, 6 clear of the wall track; at each lap the upper piece's last 50 is notched {PAN_LAP_TRIM} in from the upstand face, through upstand, bend and flat. Pans run x = {th(PANX0)} to {th(PANX1)}: 14 onto the front closer's flat (lay each run's front piece to a line) and 18 short of the rear wall track. No sealant to the walls.",
      "Laid by hand.",
      V("Pan lap and upstand", 7, (PANX0 + PAN_L - PAN_LAP / 2, -1860, 345), 62, 30, 640, "Pan end lap and the 80 upstand on the outer run, at the wall line."))
    C("pan-notch", "Outer pan notched at the front wall", ["pann", "trk"], "Notch x < 60, |y| > 1 490 (R10 inside corner)",
      [("pan", PAN_T)],
      f"The first piece of each outer run is notched so the front wall and its track stand on the x = 0 noggin, not on a loose pan: 10 clear of the wall's inside face and of the door edge. Notch the flat blank before folding: {PAN_NOTCH['x'] - PANX0:g} along x by {PAN_OUT - VR[-1] - PAN_GAP_B + PAN_UP - BEND_DED - (PAN_NOTCH['y'] - VR[-1] - PAN_GAP_B):.0f} across, measured from the upstand edge, leaving a {PAN_NOTCH['y'] - VR[-1] - PAN_GAP_B:g} tongue; R10 inside corner. The upstand then starts at x = 60 and the tongue runs out through the door opening.",
      "Cut before folding and laying.",
      V("Pan notch at the front wall", 9, (30, 1640, 340), 18, 30, 900, "Inside the oven at the front corner: the notched pan, the front wall track and the side wall track.", tint=.05))
    C("chq", "Apron chequer plate", ["chq", "cs"], "12-24 × 25 wafer-head screw, 4 per plate",
      [("chequer plate", 6), ("noggin top flange", T_STD)],
      f"6 mm chequer plate between the cold base plates, x {str(CHQ_X[0]).replace('-', '−')} to {str(CHQ_X[1]).replace('-', '−')}, on the apron noggins and the front closer. 10 gap to the pans.",
      "From above.",
      V("Apron", 8, (-400, 0, 333), 145, 38, 1650, "Chequer plate between the rail base plates in front of the doors, on the apron noggins."))
    C("rear", "Rear end", ["nog", "pfc"], "Rear wall noggin x = 11 100, rear closer x = 11 300 riding on C21",
      [("noggin C20019", T_STD)],
      "C21 is turned round so its back is flush with the beam ends. The rear closer rides on the sheet over it, not screwed down, cleated to the purlins it moves with: no cleat at the edge purlins. Keep 25 clear behind x = 11 300: the purlin ends and closer move out up to about 22 when hot.",
      "—",
      V("Rear end", 5, (11180, 1450, 220), 205, 44, 1100, "Rear wall noggin, rear closer and the turned C21, with the top flanges cut away.", cz=300))
    C("wall", "Side wall on the floor", ["trk", "tsf", "gsk", "fls"], "Wall base track 1.2 galv, glass-fibre gasket 50 × 3, 10g wafer screws at 600",
      [("track", TRACK["t"]), ("gasket", GASKET)],
      "Side track screwed to the wall purlin top flange at y = ±1 925, at most 600 apart. It runs from x = 0 to 11 150, 50 past the rear wall, in two 5 575 lengths butted at x = 5 575 with a screw 25 each side of the joint; the gasket runs the same length. The panel stands loose in it on the gasket, so the floor can slide under the wall either way. The edge flashing caps the edge purlin and laps up loose behind the cladding.",
      "From above, before the panels.",
      V("Side wall on the floor, cut", 9, (3000, 1980, 420), 186, 8, 1100, "Cut across the floor with the oven on: the wall panel in its track on the wall purlin, the outer insulation and the edge flashing.", cx=3000))
    C("front-wall", "Front wall on the floor (fixed point)", ["trk", "tsf", "tsl", "stf"], "Front track screwed to the x = 0 noggin (3 each) and to the panel (2 per face)",
      [("track", TRACK["t"]), ("gasket", GASKET)],
      "The front wall beside the doors stands in its track on the x = 0 noggin, over the stiffeners. Screwed to the floor and to the panel: this is the one place the oven is fixed to the floor, right where the floor hardly moves.",
      "From both faces.",
      V("Front wall base, cut", 9, (25, 1600, 300), 92, 10, 560, "Cut along the front wall beside the door: the track on the x = 0 noggin, a stiffener inside it, the notched pan.", cy=1600, cyf=True))
    C("rear-wall", "Rear wall on the floor (sliding)", ["trk", "tsl", "flr"], "Rear track screwed to the panel only (7 on the outside face)",
      [("track", TRACK["t"]), ("gasket", GASKET)],
      "The rear track sits loose on the x = 11 100 noggin flange, so the floor slides under the rear wall. At the rear wall the oven and the floor move up to about 10 to 20 relative to each other, either way: the oven ahead while heating, the floor ahead while cooling. The side tracks run 50 past the rear wall for this. Pans stop 18 short of the rear track. The rear flashing is screwed to the rear closer only and moves with it.",
      "From outside, before the outer insulation.",
      V("Rear wall base, cut", 9, (11160, 600, 330), 92, 12, 700, "Cut across the rear: the rear wall in its loose track on the noggin, the pan end, the rear closer and its flashing.", cy=600, cyf=True))
    return out


OVERALL = [
    dict(name="Whole floor", stage=8, p=[-6.2, 6.4, -10.8], t=[5.2, 0, 0], note="Everything in the floor, built. Tap any part, or pick one from the parts list."),
    dict(name="Base frame", stage=2, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phases 1 and 2: the two I-beams and 21 PFC cross members, with their end cleats, anchor tabs, packs and the purlin studs."),
    dict(name="Sheet", stage=3, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phase 3: the 1.2 sheet, 16 sheets and 4 filler strips, laid over the studs, with every screw."),
    dict(name="Purlin frame", stage=5, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phases 4 and 5: eight long purlins, 30 noggins, their cleats and the door-post stiffeners."),
    dict(name="Insulated", stage=6, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phase 6: soft roll in every C and two layers of rockwool slab."),
    dict(name="Rails and pans", stage=7, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phase 7: base plates on their runners, V rails, end stops and floor pans."),
    dict(name="With the oven", stage=9, p=[-6.6, 5.4, -10.9], t=[5.2, 1.0, 0], note="Wall tracks, flashing and the oven walls and outer insulation, see-through, standing on the floor."),
]
CONNS = conns()
VIEWS = OVERALL


def conn_qty(db, c):
    """The quantity cell of a joint: its own per-joint string (type keys in braces become model counts), else the type totals."""
    if c.get("qty"):
        return c["qty"].format_map({T["key"]: T["count"] for T in db.types})
    return " + ".join(f'{db.types[db.tix[k]]["count"]} {db.types[db.tix[k]]["mk"] or ""}'.strip() for k in c["keys"] if k in db.tix)


def export(db, path, list_qty=None):
    types = []
    for T in db.types:
        t = dict(key=T["key"], n=T["n"], mk=T["mk"], note=T["note"], ph=T["ph"], mat=T["mat"], count=T["count"])
        if list_qty and T["key"] in list_qty:
            t["list"] = list_qty[T["key"]]
        types.append(t)
    parts = []
    for p in db.parts:
        e = dict(t=p["t"])
        if p["l"]:
            e["l"] = p["l"]
        if p["b"]:
            e["b"] = [round(v, 2) if isinstance(v, float) else v for b in p["b"] for v in b]
        if p["c"]:
            e["c"] = [round(v, 2) if isinstance(v, float) else v for c in p["c"] for v in c]
        if p["p"]:
            e["p"] = [dict(x0=pr["x0"], x1=pr["x1"], poly=[[round(a, 2), round(b, 2)] for a, b in pr["poly"]]) for pr in p["p"]]
        parts.append(e)
    cn = []
    for c in CONNS:
        e = dict(c)
        e["qty"] = [[db.types[db.tix[k]]["mk"], db.types[db.tix[k]]["n"], db.types[db.tix[k]]["count"]] for k in c["keys"] if k in db.tix]
        if c.get("qty"):
            e["qs"] = conn_qty(db, c)
        cn.append(e)
    data = dict(mats=MATS, phases=PHASES, types=types, parts=parts, views=VIEWS, conns=cn)
    js = "window.OVEN_PARTS=" + json.dumps(data, separators=(",", ":")) + ";"
    open(path, "w").write(js)
    return len(js)


# ---------------------------------------------------------------- nesting
KERF, BAR_TRIM = 3, 10


def ffd(pieces, bar=6000):
    """First-fit decreasing: pieces into bars, a saw kerf between pieces and 10 squared off the bar."""
    cap = bar - BAR_TRIM + KERF
    bins = []
    for L in sorted(pieces, reverse=True):
        need = L + KERF
        for b in bins:
            if b[0] >= need:
                b[0] -= need
                b[1].append(L)
                break
        else:
            if need > cap:
                raise ValueError(f"piece {L} does not fit a {bar} bar")
            bins.append([cap - need, [L]])
    return bins


def nest_sheets(pieces, W_, L_):
    """Pan blanks (width, length) on W_ x L_ sheets: one blank per sheet length, strips side by side across the width."""
    bins = []
    for w, L in sorted(pieces, reverse=True):
        need = w + KERF
        for b in bins:
            if b[0] >= need:
                b[0] -= need
                b[1].append((w, L))
                break
        else:
            bins.append([W_ + KERF - need, [(w, L)]])
    return bins




# ---------------------------------------------------------------- schedules counted from the model
def schedules(db):
    by = {}
    for p in db.parts:
        by.setdefault(db.types[p["t"]]["key"], []).append(p)
    n = lambda k: len(by.get(k, []))

    def box_len(k):
        out = {}
        for p in by.get(k, []):
            b = p["b"][0]
            L = round(b[1] - b[0])
            out[L] = out.get(L, 0) + 1
        return out
    nogs = {}
    for p in by.get("nog", []):
        m = p["meta"]
        cope = {0: "square ends", 1: "coped one end", 2: "coped both ends"}[m["cope"]]
        nogs[(m["L"], cope)] = nogs.get((m["L"], cope), 0) + 1
    hot = box_len("bp")
    vr = {}
    for p in by.get("vr", []):
        pr = p["p"][0]; L = round(pr["x1"] - pr["x0"]); vr[L] = vr.get(L, 0) + 1
    runs = box_len("run")
    cold_bp, cold_vr, cold_run = box_len("bpc"), {}, box_len("runc")
    for p in by.get("vrc", []):
        pr = p["p"][0]; L = round(pr["x1"] - pr["x0"]); cold_vr[L] = cold_vr.get(L, 0) + 1
    stf_L = round(Z_P - Z_S - 2 * T_STD)

    def bars(pieces, bar=6000, spare=0):
        b = len(ffd(pieces, bar)) + spare
        return b
    nog_pieces_ = [L for (L, c), q in nogs.items() for _ in range(q)]
    a7_pieces = [NOG_CLEAT["L"]] * n("ncl") + [stf_L] * n("stf")
    a8_pieces = [L for L, q in list(hot.items()) + list(cold_bp.items()) for _ in range(q)]
    a9_pieces = [L for L, q in list(vr.items()) + list(cold_vr.items()) for _ in range(q)]
    a13_pieces = [L for L, q in list(runs.items()) + list(cold_run.items()) for _ in range(q)]
    nb = dict(A3=bars([CLEAT["L"]] * n("cleat")), A6=bars(nog_pieces_, spare=1), A7=bars(a7_pieces), A8=bars(a8_pieces), A9=bars(a9_pieces), A13=bars(a13_pieces))
    CUT = [("A1", "125 x 125 I-beam", X1 - X0, n("hb"), "Side beams (yours, no cut)", "have")]
    CUT.append(("A2", "125 PFC (125 x 65 x 4.7 web, 7.5 flange)", 2 * PFC_HALF, n("pfc"), "Cross members C1-C21; purlin studs welded under the top flange in the shop", "11 x 9 m (2 per length) or 21 cut to length"))
    CUT.append(("A3", "150 x 90 x 8 angle", CLEAT["L"], n("cleat"), "PFC end cleats, inside the channel; 150 leg drilled 14 at 89 and 124 from the heel", f"{nb['A3']} x 6 m"))
    CUT.append(("A4", "C20024 purlin (203 x 76 x 2.4)", X1 - X0, n("lp"), "Rail purlins L3-L6; holes and slots marked from the studs", f"{n('lp')} x 12 m"))
    CUT.append(("A5", "C20019 purlin (203 x 76 x 1.9)", X1 - XT, n("wp") + n("ep"), "Wall purlins L2, L7 and edge purlins L1, L8", f"{n('wp') + n('ep')} x 11.5 m"))
    for i, ((L, cope), q) in enumerate(sorted(nogs.items(), key=lambda kv: (-kv[0][0], kv[0][1]))):
        CUT.append((f"A6{chr(97 + i)}", "C20019 purlin", L, q, f"Noggin, {cope}. Measure web to web on site and cut 6 short", f"{nb['A6']} x 6 m (one spare)" if i == 0 else ""))
    CUT.append(("A7", "50 x 50 x 3 angle", NOG_CLEAT["L"], n("ncl"), "Noggin cleats, one each end (none at the edge purlins on the rear closer)", f"{nb['A7']} x 6 m, with A12"))
    for i, (L, q) in enumerate(sorted(hot.items(), reverse=True)):
        CUT.append((f"A8{chr(97 + i)}", f"{BASE_W} x {BASE_T} flat", L, q, "Hot rail base plate, " + ("door end, x 12 to 6 000 (needs a full 6 000 bar, or have it cut to length)" if i == 0 else "rear end, x 6 012 to 10 900") + ". Middle hole round 13, the rest 17 x 30 slots", f"{nb['A8']} x 6 m, with A8c" if i == 0 else ""))
    for L, q in cold_bp.items():
        CUT.append(("A8c", f"{BASE_W} x {BASE_T} flat", L, q, "Cold rail base plate, apron. Round 13 holes", ""))
    for i, (L, q) in enumerate(sorted(vr.items(), reverse=True)):
        CUT.append((f"A9{chr(97 + i)}", "50 x 50 x 6 angle", L, q, "Hot V rail, square ends, " + ("door end" if i == 0 else f"rear end (stops {HOT1 - HOT_RAIL1:g} short of the plate for the end stop)"), f"{nb['A9']} x 6 m, with A9c" if i == 0 else ""))
    for L, q in cold_vr.items():
        CUT.append(("A9c", "50 x 50 x 6 angle", L, q, "Cold V rail, apron", ""))
    CUT.append(("A10", f"{STOP['leg']} x {STOP['leg']} x {STOP['t']} angle", STOP["L"], n("stop"), "Rail end stops, shop welded across the base plate", "1 x 0.6 m"))
    CUT.append(("A11", f"{ANCHOR_TAB['x']} x {ANCHOR_TAB['y']} x {ANCHOR_TAB['t']} plate", ANCHOR_TAB["x"], n("tab"), "Anchor tabs, butt welded to the inner bottom-flange tip of the beams. Hole 16", "1 x 1.5 m of 80 x 10 flat"))
    CUT.append(("A12", "50 x 50 x 3 angle", stf_L, n("stf"), "Door-post stiffeners inside the x = 0 noggins; cut to the measured clear height, heel sniped 8 x 8", "from the A7 bars"))
    for i, (L, q) in enumerate(sorted(runs.items(), reverse=True)):
        CUT.append((f"A13{chr(97 + i)}", f"{RUNNER['w']} x {RUNNER['t']} flat", L, q, "Runner under the hot base plate, " + ("door end" if i == 0 else "rear end"), f"{nb['A13'] + 1} x 6 m incl. one spare, with A13c" if i == 0 else ""))
    for L, q in cold_run.items():
        CUT.append(("A13c", f"{RUNNER['w']} x {RUNNER['t']} flat", L, q, "Runner under the cold base plate", ""))
    # sheet, pans, chequer, tracks, flashing
    sh = {}
    for p in by.get("sheet", []) + by.get("sheetc", []):
        b = p["b"][0]; key = (round(b[3] - b[2]), round((b[1] - b[0]) * 10) / 10)
        sh[key] = sh.get(key, 0) + 1
    SHEET = []
    for (w, L), q in sorted(sh.items(), key=lambda kv: (-kv[0][0], -kv[0][1])):
        full = w == 1250 and abs(L - 3000) < 1
        SHEET.append(("S1" if full else "S2", "1.2 mm galv sheet", f"{w} x {L:g}" + ("" if full else " (cut from 1250 x 3000)"), q, "Over the base frame" if full else "Cut sheet, over the base frame"))
    fills = {}
    for p in by.get("sfill", []):
        b = p["b"][0]; key = round(b[3] - b[2]); fills[key] = fills.get(key, 0) + 1
    SHEET.append(("S2a", "1.2 mm galv filler strip", ", ".join(f"{w} x {SHEET_X0 - X0:g}" + (f" ({fills[w]} off)" if fills[w] > 1 else "") for w in sorted(fills, reverse=True)), sum(fills.values()), "On the C1 flange in front of the first sheets: the rear-sheet offcuts"))
    pans = {}
    for p in by.get("pan", []) + by.get("pann", []):
        m = p["meta"]; key = (m["w"], m["L"], m["up"], m["notch"]); pans[key] = pans.get(key, 0) + 1
    Lmax = max(k[1] for k in pans)
    PANROWS = []
    for (w, L, up, notch), q in sorted(pans.items(), key=lambda kv: (-kv[0][0], -kv[0][1], kv[0][3])):
        if w > 500 and not up:
            mk = "S3" if L == Lmax else "S4"
        elif up:
            mk = ("S5a" if notch else "S5") if L == Lmax else "S6"
        else:
            mk = "S7" if L == Lmax else "S8"
        blank = w + PAN_UP - BEND_DED if up else w
        desc = f"{w} wide" + (f" + {PAN_UP} upstand (blank about {blank:.0f})" if up else "") + f" x {L}"
        if notch:
            tg = PAN_NOTCH["y"] - (VR[-1] + PAN_GAP_B)
            desc += (f"; at the door end notch the flat blank {PAN_NOTCH['x'] - PANX0:.0f} along by {blank - tg:.0f} across from the upstand edge, "
                     f"leaving a {tg:.0f} tongue, R10 inside corner, before folding (1 left, 1 right)")
        if up and L == Lmax:
            desc += f"; rear corner of the blank notched {PAN_LAP} x {blank - (w - PAN_LAP_TRIM):.0f} at the upstand edge (lap)"
        use = "Floor pan" + (", outer run" if up else "") + (", first piece" if notch else "") + ("" if L == Lmax else ", rear piece")
        SHEET.append((mk, "3.0 mm galv sheet", desc, q, use))
        PANROWS.append((round(blank), L, q))
    pan_pieces = [(w, L) for (w, L, q) in PANROWS for _ in range(q)]
    pan_nest = {f"{W_} x {L_}": len(nest_sheets(pan_pieces, W_, L_)) for W_, L_ in ((1250, 3000), (1500, 3000))}
    chq = {}
    for p in by.get("chq", []):
        b = p["b"][0]; key = (round(b[3] - b[2]), round(b[1] - b[0])); chq[key] = chq.get(key, 0) + 1
    SHEET.append(("S9", "6 mm chequer plate", ", ".join(f"{w} x {L} ({q} off)" for (w, L), q in chq.items()), sum(chq.values()), "Apron infill between the rail base plates"))
    fl = FLASH
    fls_L = sorted({round(p["b"][0][1] - p["b"][0][0]) for p in by.get("fls", [])})
    SHEET.append(("S10", "0.55 galv flashing, girth 200", f"{' / '.join(str(L) for L in fls_L)} long: 100 up, 25 across, 55 down, 10 hem", n("fls"), "Side edge flashing, lapped 100, screwed to the edge purlin web only"))
    SHEET.append(("S11", "0.55 galv flashing, girth 320", f"{2 * EDGE + 2 * fl['ret']:.0f} long incl. 2 x {fl['ret']} returns: 100 up, 200 down, 10 hem", n("flr"), "Rear edge flashing, screwed to the rear closer only"))
    trk = {}
    for p in by.get("trk", []):
        lab = p["l"].split(",")[0]
        L = round(max(b[1] - b[0] for b in p["b"]) if "Side" in lab else max(b[3] - b[2] for b in p["b"]))
        trk[(lab, L)] = trk.get((lab, L), 0) + 1
    trk_total = sum(L * q for (lab, L), q in trk.items())
    SHEET.append(("S12", "1.2 galv folded U, 52 inside x 40 legs (girth about 135)", ", ".join(f"{lab.lower()} {L} ({q} off)" for (lab, L), q in sorted(trk.items(), key=lambda kv: -kv[0][1])), sum(trk.values()),
                  f"Wall base track, {trk_total / 1000:.1f} m. Side tracks: inner leg cut away for x < {TRACK['cut0']} and x > " + f"{TRACK['cut1']:,}".replace(",", " ")))
    # insulation
    pieces = []
    for k in ("wool1", "wool2"):
        for p in by.get(k, []):
            b = p["b"][0]; pieces.append(((b[1] - b[0]), (b[3] - b[2])))
    area = sum(L * W_ for L, W_ in pieces) / 1e6
    slabs = math.ceil(area / (SLAB["L"] * SLAB["W"] / 1e6) * 1.1)
    soft_m = db.types[db.tix["soft"]]["len"] / 1000
    gsk_m = db.types[db.tix["gsk"]]["len"] / 1000
    INSUL = [("N1", f"Rockwool slab {SLAB['T']} mm, 140 kg/m3 or denser, {SLAB['L']} x {SLAB['W']}, thickness tolerance -1/+3 (EN 13162 T5) or tighter", f"{slabs} slabs", f"{len(pieces)} pieces, {area:.1f} m2 over two layers, plus 10% cutting waste. On delivery two slabs stacked under a flat board measure 198 to 206 (send back anything outside that); over 203 the top layer stands proud and is shaved back after laying. Cut square: tight to the web on the closed side, tight to the lips on the open side. Never proud of the purlin tops (0 to 5 below is fine)"),
             ("N2", "Soft stone-wool roll, unfaced, 50 mm, about 40 kg/m3", f"{math.ceil(soft_m * 0.4 * 1.1)} m2", f"Fill inside every purlin and noggin: {soft_m:.0f} m of C, cut 200 wide, folded double, cut round the nuts and stiffeners"),
             ("N3", "Glass-fibre gasket tape 50 x 3, rated 550 C or more", f"{math.ceil(gsk_m * 1.1 / 5) * 5} m", f"Under every wall panel, inside the track: {gsk_m:.1f} m")]
    # fixings
    FIX = [("F1", "M12 x 40 bolt, grade 8.8 galv, nut, 2 x 24 OD washer", n("cb"), "PFC end cleats: 4 per cleat. 14 holes"),
           ("F1s", "M12 x 35 hex set screw ISO 4017 / AS 1111.2, class 4.6, PLAIN, cold-forged low-carbon steel: certificate C 0.25 % max, S 0.05 % max, no lead (no free-cutting stock)", n("stud"), "Purlin studs, welded under the PFC top flanges in the shop: 13 holes, the two flats facing along the PFC welded (4 fillet wrapped round the corners, about 15 each), cold galv head and weld only, each torque-tested to 30 Nm"),
           ("F1a", "M12 heavy washer 30 OD x 3", n("pb") + n("pbw") + n("anc"), f"On the purlin studs ({n('pb') + n('pbw')}) and the anchors ({n('anc')})"),
           ("F1b", "M12 all-metal lock nut (prevailing torque)", n("pb") + n("pbw"), "Purlin studs: tight at C1 and C2, elsewhere snug and back off a quarter turn"),
           ("F2", "M12 x 160 chemical anchor stud, nut + resin", n("anc"), "Through the 16 tab holes, 110 into the concrete: depth stop 120 + pack below the tab top (washer in F1a)"),
           ("F3a", "12-24 x 25 wafer-head self-drilling screw, #5 point", n("ss") + n("cs") + n("nso"), f"Sheet to PFC and beam flanges ({n('ss')}), chequer plate ({n('cs')}), cleat screws driven from outside ({n('nso')})"),
           ("F3b", "10g-16 x 16 wafer-head self-drilling screw", n("st") + n("tsf"), f"Sheet side laps ({n('st')}), wall track to the floor ({n('tsf')})"),
           ("F3c", "12-24 x 22 hex self-drilling screw, #4 point, drills 5.5 mm or more (not a 12-14 x 20 #3 Metal Tek)", n("ns"), "Noggin cleats (2 per leg, 32 from the heel) and door-post stiffeners (3 each); stacks 4.9 and 5.4. If no 12-24 x 20-22 #4 is stocked, use F3e for these too"),
           ("F3d", "12-24 x 32 wafer-head self-drilling screw, #5 point", n("nps"), "Apron front noggin to C1, through the sheet"),
           ("F3e", "12-24 x 32 hex self-drilling screw, #5 point", n("ns3"), "Back-to-back cleats: through cleat, purlin web and cleat, from one side"),
           ("F3f", "10g-16 x 16 hex self-drilling screw", n("tsl"), "Wall track legs into the panels, edge flashings to the edge purlin and rear closer webs"),
           ("F4", "M10 x 30 bolt, grade 8.8, nut, 2 washers", n("eb"), "Edge purlins to the beam top flange, one per bay"),
           ("F5", "M10 x 40 bolt 8.8 + 30 OD x 3 washer + 24 OD x 6 spacer + M10 steel rivnut (knurled, open end)", n("rn") + n("rns") + n("rnc"), f"Rail base plates, {BASE_BOLT_Y} off the rail line on the flange side (A8b: the last at x = {th(STOP['x'] - 30)}, clear of the end stop); high-temperature threadlocker (230 C or more), about 25 Nm"),
           ("F5s", "Sleeve 16 OD x 11 ID x 11 long (steel tube)", n("rns"), "In the 17 x 30 slots of the hot base plates, standing on the spacer"),
           ("F7", "Steel pack 75 x 75 (plates 1, 2, 5, 10 mm)", n("shim"), "Under the beams at every PFC (5 past the outer flange tip) and under each PFC at every purlin stud line. At most 3 plates per pack, tacked once level. Plate quantities from the phase 1 slab survey, plus 15 %"),
           ("F7a", "Steel pack 75 x 150, slotted 18 (plates 1, 2, 5, 10 mm)", n("apack"), "Under the anchor tabs and the beam flange beside them; clamped by the anchor nut, not tacked"),
           ("F8", "High-temp silicone, 260 C+", "4 tubes", "Only where nothing moves: front track to the front panels, side flashing laps. Never inside the oven or between the pans and the walls")]
    stud_used = sum(q * L for (L, c), q in nogs.items())
    ORDER = [("125 PFC x 9 m (cut 2 x 4090 per length)", math.ceil(n("pfc") / 2)), ("150 x 90 x 8 angle x 6 m", nb["A3"]), ("C20024 purlin x 12 m", n("lp")),
             ("C20019 purlin x 11.5 m", n("wp") + n("ep")), ("C20019 purlin x 6 m (noggins, one spare)", nb["A6"]),
             ("50 x 50 x 3 angle x 6 m (cleats and stiffeners)", nb["A7"]), (f"{BASE_W} x {BASE_T} flat x 6 m", nb["A8"]), ("50 x 50 x 6 angle x 6 m", nb["A9"]),
             (f"{RUNNER['w']} x {RUNNER['t']} flat x 6 m (runners)", nb["A13"] + 1),
             (f"{STOP['leg']} x {STOP['leg']} x {STOP['t']} angle x 0.6 m", 1), ("80 x 10 flat x 1.5 m (anchor tabs)", 1),
             ("Pack plates 75 x 75 and 75 x 150 slotted, 1, 2, 5 and 10 mm", "from the slab survey"),
             ("1.2 galv sheet 1250 x 3000", n("sheet") + n("sheetc")),
             ("3.0 galv sheet 1250 x 3000 (pans)", pan_nest["1250 x 3000"]), ("or 3.0 galv sheet 1500 x 3000 (pans)", pan_nest["1500 x 3000"]),
             ("6 mm chequer plate 1200 x 2400", 1), (f"Rockwool slab {SLAB['L']} x {SLAB['W']} x {SLAB['T']}", slabs), ("Soft stone-wool roll 50 mm, m2", math.ceil(soft_m * 0.4 * 1.1)),
             ("Wall base track S12, 1.2 galv U, folded in 6 m lengths", math.ceil(trk_total / 5800) + 1),
             ("Side flashing S10, 0.55 galv, folded 6 m lengths", n("fls")), ("Rear flashing S11, 0.55 galv, folded 4.5 m length", n("flr")),
             ("Glass-fibre gasket tape 50 x 3, m", math.ceil(gsk_m * 1.1 / 5) * 5)]
    LISTQ = {k: n(k) for k in ("hb", "pfc", "cleat", "lp", "wp", "ep", "nog", "ncl", "stf", "bpc", "vrc", "stop", "tab", "sheet", "sheetc", "sfill", "pan", "pann",
                               "chq", "cb", "stud", "pb", "pbw", "anc", "ss", "cs", "st", "ns", "ns3", "nso", "nps", "eb", "rn", "rns", "rnc", "shim", "apack",
                               "run", "runc", "trk", "tsf", "tsl", "fls", "flr")}
    LISTQ.update(bp=sum(hot.values()), vr=sum(vr.values()))
    ORDERD = dict(ORDER)
    return dict(CUT=CUT, SHEET=SHEET, INSUL=INSUL, FIX=FIX, ORDER=ORDER, ORDERD=ORDERD, LISTQ=LISTQ, slabs=slabs, area=area, pan_nest=pan_nest, bars=nb)


if __name__ == "__main__":
    db = build()
    print("parts", len(db.parts), "types", len(db.types))
    for T in db.types:
        print(f'{T["key"]:7} {str(T["mk"]):6} {T["count"]:5}  {T["len"]/1000:8.1f} m  {T["n"]}')
    cl = clashes(db)
    print("clash groups", len(cl))
    for k, v in sorted(cl.items(), key=lambda kv: -len(kv[1])):
        print(k, len(v), v[0])
