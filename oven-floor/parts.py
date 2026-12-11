"""Full part database for the oven floor: every plate, section, cleat, bolt, sleeve, washer, nut, screw,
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
PHASES = ["Base frame on packs", "Bolt the crossing cleats on", "Top purlins", "Strips between the purlins",
          "Noggins", "Insulate", "Floor pans and V rails", "Apron, rail joint and roll test",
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
NS_L = 25                        # F3c: 12-24 x 25 hex, #5 point (stack 5.5)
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


def strip_rows():
    """Strips in the bays between the top purlins: (y0, y1, j) for the bay between purlins j and j + 1.  Each stops
    STRIP_GAP clear of a purlin's lips, STRIP_GAP clear of the crossing cleat's leg B on a web side, and at the cross
    purlin ends beside the edge purlins (which sit on the base edge purlins and have no cleats)."""
    def side(w, d, role, toward):
        if role == "edge":
            return math.copysign(CP_HALF, w)
        if d == toward:                                   # lips face the bay
            return w + d * (PB + STRIP_GAP)
        return w + toward * (CL["t"] + STRIP_GAP)         # web faces the bay: clear of the cleat's leg B
    out = []
    for j in range(len(LONG) - 1):
        wa, da, _, _, ra, _ = LONG[j]
        wb, dbb, _, _, rb, _ = LONG[j + 1]
        out.append((side(wa, da, ra, 1), side(wb, dbb, rb, -1), j))
    return out


def under_noggin(x, y):
    for (xw, fd, i0, i1, nm) in NOG:
        xa, xe = sorted((xw, xw + fd * PB))
        if xa - 10 <= x <= xe + 10 and WEBS[i0] - 10 <= y <= WEBS[i1] + 10:
            return True
    return False


EPS_X = [XT + 50 + 600 * i for i in range(int((X1 - XT - 100) // 600) + 1)]   # edge purlin screws, every 600 from 50 in at the front
TRK_I0, TRK_I1 = WALL["side"][0] - 1, WALL["side"][1] + 1      # track inside faces, side walls (1 899 / 1 951)
TRK_O0, TRK_O1 = TRK_I0 - TRACK["t"], TRK_I1 + TRACK["t"]      # outside faces (1 897.8 / 1 952.2)
FL_OFF = WAFER[1]                                              # rear flashing stands off the closer by the wafer heads


def build():
    db = DB()
    # ------------------------------------------------------------ context
    db.T("slab", None, "Concrete slab", "Existing floor. Shown 6 mm below the steel for the steel packs.", 0, "slab")
    db.add("slab", "", boxes=[bx(-1600, 12100, -3000, 3000, -160, -SHIM)])

    # ------------------------------------------------------------ phase 1: base frame (cross purlins + base edge purlins) on packs, edge brackets
    hy = sorted(cross_hole_y(w, d) for w, d, *_ in LONG)
    db.T("cp", "A1", f"Cross purlin C220 × 70 × 2.5, {th(2 * CP_HALF)} long",
         f"Rolled from the 400 coil and punched: hole pairs (18, 43 in from top and bottom) at y = {', '.join('±' + th(h) for h in hy if h > 0)} "
         f"({', '.join(th(h + CP_HALF) for h in hy)} from one end). All 21 the same. C1 to C20 open toward the door; C21 turned round, flush with the rear end. "
         "Ends stop 2 short of the base edge purlin webs. Sits on steel packs at every top purlin line.", 1, "pfc")
    db.T("bep", "A14", f"Base edge purlin C220 × 70 × 2.5, {th(X1 - X0)}",
         f"One down each outer edge of the base frame, web at y = ±{th(BEP_W)}, open side out, flange tips flush with the platform edge. "
         "The cross purlin ends butt up to its web; a full-height edge bracket at every cross purlin bolts the two together. It sits on the outer pack at each cross purlin "
         "and the top edge purlin sits straight on it.", 1, "pfc")
    db.T("ecl", "A15", f"Edge bracket 75 × 75 × 6 angle, {EDGE_CL['L']} tall",
         f"In the corner between a cross purlin web and the base edge purlin web, on their outer faces, the full height of the purlins ({EDGE_CL['z0']} clear top and bottom). "
         f"Two round 18 holes in each leg, {EDGE_CL['g']} from the heel, {HOLE_IN - EDGE_CL['z0']} and {PD - HOLE_IN - EDGE_CL['z0']} up: through both punched holes of each purlin.", 1, "cleat")
    db.T("ecb", "F1", "M16 × 35 bolt, galv, 2 washers, nut (edge bracket)",
         "Two through the bracket and the cross purlin web (nuts inside the C), two through the bracket and the base edge purlin web "
         "(nuts on its open side, outside the platform). Tight: the base frame stays cold.", 1, "bolt")
    db.T("shim", "F7", "Steel pack 75 × 75",
         "Under each cross purlin's bottom flange at every top purlin line inside the edges (6 per cross purlin), and under the base edge purlin at every cross purlin "
         "(2 more), flush with the platform edge. Permanent: at most 3 plates of 1, 2, 5 and 10, thickest on top. No grout.", 1, "shim")
    for we, de in BEP:
        db.add("bep", f"Base edge purlin at y = {th(we)}", boxes=c_section(we, de, X0, X1, 0, PT), length=X1 - X0)
    for k, (xw, d) in enumerate(zip(CPX, CP_DIR)):
        name = f"C{k + 1}"
        db.add("cp", f"{name}, web at x = {th(xw)}", boxes=c_section_y(xw, d, -CP_HALF, CP_HALF, 0, PT), length=2 * CP_HALF)
        xf = xw + d * PB / 2
        for w, dd, xa, xe, role, t in LONG:
            yc = w + dd * (PB - 37.5) if role == "edge" else w + dd * PB / 2      # the edge pack's outer face flush with the platform edge
            db.add("shim", (f"Pack under the base edge purlin at {name}, y = {th(yc)}" if role == "edge" else f"Pack under {name} at y = {th(yc)}"),
                   boxes=[bx(xf - 37.5, xf + 37.5, yc - 37.5, yc + 37.5, -SHIM, 0)])
        e, sx = EDGE_CL, -d
        for we, de in BEP:
            side = "left" if we < 0 else "right"
            db.add("ecl", f"Edge bracket, {name}, {side}",
                   boxes=[bx(xw, xw + sx * e["t"], we - de * e["a"], we, e["z0"], e["z0"] + e["L"]),
                          bx(xw, xw + sx * e["a"], we - de * e["t"], we, e["z0"], e["z0"] + e["L"])])
            for zh in e["zh"]:
                db.add("ecb", f"Edge bracket to {name}, {side}, {zh} up", cyls=bolt_stack("x", (xw + sx * e["t"], cross_hole_y(we, de), zh), -sx, BOLT_L, e["t"] + PT, M16),
                       through=["cp", "ecl"])
                db.add("ecb", f"Edge bracket to the base edge purlin at {name}, {side}, {zh} up",
                       cyls=bolt_stack("y", (xw + sx * e["g"], we - de * e["t"], zh), de, BOLT_L, e["t"] + PT, M16), through=["bep", "ecl"])

    # ------------------------------------------------------------ phase 2: crossing cleats bolted to the cross purlins
    db.T("xcf", "A2", "Crossing cleat, fixed: 75 × 75 × 6 angle, 160 long",
         f"At C1 and C2, the fixed point. Leg A on the cross purlin web, cut away above 73 so the strips pass over it; leg B on the top purlin web. Round 18 holes {CL['g']} from the heel: leg A 32 up, leg B 119 up.", 2, "cleat")
    db.T("xcs", "A3", "Crossing cleat, sliding: 125 × 75 × 6 angle, 160 long",
         f"At C3 to C20. The 75 leg (A) on the cross purlin web, cut away above 73, round 18 hole {CL['g']} from the heel, 32 up. The 125 leg (B) on the top purlin web: {CL_SLIDE['slot_w']} slot along it, 119 up, bolt centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel.", 2, "cleat")
    db.T("cb", "F1", "M16 × 35 bolt, galv, 2 washers, nut (cleat to cross purlin)",
         "Through leg A and the cross purlin's upper punched hole. Head on the cleat, nut inside the C. Tight.", 2, "bolt")
    for k in CLEATED_CPS:
        xw, d = CPX[k], CP_DIR[k]
        sx, fixed = -d, k in FIXED_CPS
        lb = CL_FIX["b"] if fixed else CL_SLIDE["b"]
        for li, (w, dd, xa, xe, role, t) in enumerate(LONG):
            if role == "edge" or not (xa <= xw - 1 and xw + sx * lb <= xe + 1):
                continue                    # the edge purlins sit on the base edge purlins: no crossing cleats
            z0, z1 = CL["z0"], CL["z0"] + CL["H"]
            db.add("xcf" if fixed else "xcs", f"Cleat at C{k + 1} under L{li + 1}" + (" (fixed)" if fixed else " (sliding)"),
                   boxes=[bx(xw, xw + sx * CL["t"], w - dd * CL["a"], w, z0, CL["a_top"]), bx(xw, xw + sx * lb, w - dd * CL["t"], w, z0, z1)],
                   meta=dict(k=k, li=li))
            yh = cross_hole_y(w, dd)
            db.add("cb", f"Cleat to C{k + 1} at y = {th(yh)}", cyls=bolt_stack("x", (xw + sx * CL["t"], yh, Z_HA), -sx, BOLT_L, CL["t"] + PT, M16),
                   through=["cp", "xcf", "xcs"])

    # ------------------------------------------------------------ phase 3: top purlins straight on the cross purlins, cleat bolts, sleeves, edge purlin screws
    db.T("lp", "A4", "Rail purlin C220 × 70 × 2.5, 12 000",
         "Web on the rail line, punched at every crossing. Sits straight on the cross purlins. The base plate's runner sits right over the web, so the wheel load goes straight down it onto the cross purlin.", 3, "purl")
    db.T("wp", "A5", "Wall purlin C220 × 70 × 2.5, 11 500", "Web under the outside face of the side wall, punched at every crossing. Sits straight on the cross purlins; the wall base track sits on its top flange.", 3, "purl")
    db.T("ep", "A16", "Edge purlin C220 × 70 × 2.5, 11 500, no holes",
         "Turned with the open side out, flange tips flush with the platform edge, sitting straight on the base edge purlin, web over web. No cleats: screwed down to it every 600. The edge flashing covers the open sides of both.", 3, "purl")
    db.T("pb", "F1", "M16 × 35 bolt to the cleat (rail purlins)",
         "C1 and C2: round holes, 2 washers 34 OD, tight. C3 to C20: 50 OD washer under the head, sleeve through the cleat's slot, 34 OD washer and nut inside the C, tight: the sleeve lets the cleat slide.", 3, "bolt")
    db.T("pbw", "F1", "M16 × 35 bolt to the cleat (wall purlins)", "As the rail purlins; their first crossing is C2 (fixed).", 3, "bolt")
    db.T("slv", "F1t", "Sleeve 26.9 OD × 3.2 wall (DN20 CHS), 6.5 long",
         "In the sliding cleat's slot, standing on the purlin web: 0.5 longer than the cleat is thick, so the bolt clamps the sleeve and the cleat slides between web and washer.", 3, "wash")
    db.T("cslot", None, f"{CL_SLIDE['slot_w']} slot in the sliding cleat",
         f"Bolt centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel. At 10 to 25 °C the bolt sits {CL_SLIDE['cold'] - CL_SLIDE['c0']} from the heel end; it moves away from the heel as the purlin grows, up to about 22 at C20.", 3, "hole")
    db.T("eps", "F3c", "12-24 × 25 hex self-drilling screw, #5 point (edge purlin to base edge purlin)",
         f"Down through the edge purlin's bottom flange into the base edge purlin's top flange, {PB / 2:g} out from the web, every 600 from x = {th(EPS_X[0])} to {th(EPS_X[-1])}. "
         "Driven from outside through the open side with a right-angle drill or a stubby driver, before the flashing. Both purlins are cold: nothing slides here.", 3, "screw")
    for li, (w, d, xa, xe, role, t) in enumerate(LONG):
        key = {"rail": "lp", "wall": "wp", "edge": "ep"}[role]
        db.add(key, f"L{li + 1} at y = {th(w)}", boxes=c_section(w, d, xa, xe, Z_S, t), length=xe - xa)
        if role == "edge":
            for x in EPS_X:
                db.add("eps", f"L{li + 1} screwed down to the base edge purlin at x = {th(x)}",
                       cyls=screw("z", (x, w + d * PB / 2, Z_S + t), -1, NS_L, *HEX12, hexhead=True), through=["ep", "bep"])
            continue
        bkey = "pb" if role == "rail" else "pbw"
        for k in CLEATED_CPS:
            xw, dk = CPX[k], CP_DIR[k]
            sx, fixed = -dk, k in FIXED_CPS
            lb = CL_FIX["b"] if fixed else CL_SLIDE["b"]
            if not (xa <= xw - 1 and xw + sx * lb <= xe + 1):
                continue
            if fixed:
                xb_ = xw + sx * CL["g"]
                db.add(bkey, f"L{li + 1} to its cleat at C{k + 1} (fixed, tight)",
                       cyls=bolt_stack("y", (xb_, w - d * CL["t"], Z_HB), d, BOLT_L, CL["t"] + t, M16), through=["xcf", "lp", "wp", "ep"])
            else:
                cs, sl = CL_SLIDE, SLEEVE_X["L"]
                xb_ = xw + sx * cs["cold"]
                db.add(bkey, f"L{li + 1} to its cleat at C{k + 1} (sliding, tight on the sleeve)",
                       cyls=bolt_stack("y", (xb_, w - d * sl, Z_HB), d, BOLT_L, sl + t, M16, head_washer="hw"),
                       through=["xcs", "slv", "lp", "wp", "ep", "cslot"])
                db.add("slv", f"Sleeve, L{li + 1} at C{k + 1}", cyls=[("y", xb_, w - d * sl / 2, Z_HB, SLEEVE_X["od"] / 2, sl, 18, "wash", 0)],
                       through=["xcs", "cslot", "lp", "wp", "ep"])
                yf = w - d * CL["t"]
                db.add("cslot", f"Slot in the cleat, L{li + 1} at C{k + 1}",
                       boxes=[bx(xw + sx * (cs["c0"] - cs["slot_w"] / 2), xw + sx * (cs["c1"] + cs["slot_w"] / 2), yf - d * 0.05, yf - d * 0.35,
                                 Z_HB - cs["slot_w"] / 2, Z_HB + cs["slot_w"] / 2, "hole")])
    # ------------------------------------------------------------ phase 4: 1.2 strips in the bays between the top purlins
    db.T("strip", "S1", "1.2 mm galv strip, cut from 1 250 × 3 000 sheets",
         f"Laid on the cross purlins in the bays between the top purlins, after the purlins: {STRIP_GAP} clear of a purlin's lips and of the crossing cleats on a web side. "
         f"No holes, no notches. From {STRIP_GAP} behind the front closer (x = {th(STRIP_X0)}) to the rear end; end joints on the middle of the C6, C11 and C16 flanges. "
         "The x = 0 and x = 11 100 noggins push it down about 1 where they cross it; the rear closer sits on it over C21. It only carries the insulation.", 4, "sheet", unit="strip")
    db.T("ss", "F3b", "10g-16 × 16 wafer-head self-drilling screw (strip to cross purlin)",
         "Strips to the cross purlin top flanges, at most 300 apart across each strip, clear of the noggins. A row 16 each side of every end joint.", 4, "screw")
    joints = [CPX[k] + CP_DIR[k] * PB / 2 for k in STRIP_JOINT_CPS]
    for si, (ya, yb, j) in enumerate(strip_rows()):
        dips = sorted(tuple(sorted((xw, xw + fd * PB))) for (xw, fd, i0, i1, nm) in NOG if xw in NOG_PRESS and i0 <= j < i1)
        xs = [STRIP_X0] + joints + [X1]
        for a, b in zip(xs[:-1], xs[1:]):
            B, cur = [], a
            for d0, d1 in dips:
                if d1 <= a or d0 >= b:
                    continue
                if d0 > cur:
                    B.append(bx(cur, d0, ya, yb, Z_C, Z_ST))
                B.append(bx(max(d0, cur), min(d1, b), ya, yb, Z_C - SHEET_T, Z_C))     # pushed down under a flush noggin
                cur = min(d1, b)
            if b > cur:
                B.append(bx(cur, b, ya, yb, Z_C, Z_ST))
            db.add("strip", f"Strip between L{j + 1} and L{j + 2}: {yb - ya:g} wide × {b - a:g}" + (", pushed down under the noggin" if len(B) > 1 else ""),
                   boxes=B, meta=dict(w=round(yb - ya, 1), L=round(b - a), row=si))
        a, b = ya + 20, yb - 20
        if b - a < 150:
            ys = [(a + b) / 2]
        else:
            n = math.ceil((b - a) / 300 - 1e-9)
            ys = [a + (b - a) * i / n for i in range(n + 1)]
        for k, (xw, d) in enumerate(zip(CPX, CP_DIR)):
            f0, f1 = sorted((xw, xw + d * PB))
            if f1 < STRIP_X0 + 20:
                continue
            jx = xw + d * PB / 2 if f0 >= STRIP_X0 else (STRIP_X0 + f1) / 2
            rows = [jx - 16, jx + 16] if k in STRIP_JOINT_CPS else [jx]
            for y in ys:
                for xr in rows:
                    cands = [xr] if (k in STRIP_JOINT_CPS or f0 < STRIP_X0) else [xr, f1 - 12, f0 + 12]
                    ok = next((c for c in cands if not under_noggin(c, y)), None)
                    if ok is None:
                        continue
                    db.add("ss", f"Strip screw on C{k + 1}", cyls=screw("z", (round(ok, 1), round(y, 1), Z_ST), -1, 16, *WAFER10), through=["strip", "cp"])

    # ------------------------------------------------------------ phase 5: noggins, their cleats and screws, door-post stiffeners
    db.T("nog", "A6", "Noggin C220 × 70 × 2.5",
         "Between purlin webs, web to web less 6. Coped where it meets the open side of a purlin. Tops flush with the purlins, except the rear closer: it sits on the strips over C21, 1.2 higher.", 5, "nog")
    db.T("ncl", "A7", "Noggin cleat 50 × 50 × 3 angle, 150 long",
         "One each end, except the edge-purlin ends of the two short rear-closer pieces. One screw line on each leg, 32 from the heel.", 5, "cleat")
    db.T("ns", "F3c", "12-24 × 25 hex self-drilling screw, #5 point",
         "Noggin cleats: 2 into the noggin web, 2 into the purlin web, 32 from the heel. Door-post stiffeners: 3 each.", 5, "screw")
    db.T("ns3", "F3e", "12-24 × 32 hex self-drilling screw, #5 point",
         "Where two cleats sit back to back on one purlin web: 2 screws through cleat, web and cleat, driven from one side only.", 5, "screw")
    db.T("nso", "F3a", "12-24 × 25 wafer-head self-drilling screw, driven from outside",
         "Where the noggin web is an outside face of the platform (apron front, front closer beside the apron, rear closer): driven from outside through the web into the cleat, so no drill points stick out.", 5, "screw")
    db.T("nps", "F3a", "12-24 × 25 wafer-head self-drilling screw, #5 point (apron noggin to C1)",
         "Apron front noggin to C1 (the x = −700 row only): through the noggin bottom flange into the C1 flange.", 5, "screw")
    db.T("stf", "A12", f"Door-post stiffener 50 × 50 × 3 angle, about {STIFF['L']:.0f} long",
         "Inside the x = 0 noggins at |y| = 1 400, 1 500 and 1 600: one leg on the noggin web, the other standing under the top flange below the front wall. Slid in from the coped end on the bench, tapped tight between the flanges, 3 screws.", 5, "cleat")
    # noggins, cleats and their screws
    nc = NOG_CLEAT
    xc1 = CPX[0] + CP_DIR[0] * PB / 2
    for g in nog_pieces():
        xw, fd, nm, j = g["xw"], g["fd"], g["nm"], g["j"]
        ya, yb, ca, cb = g["ya"], g["yb"], g["ca"], g["cb"]
        zn0 = nog_z(xw)
        zc0 = zn0 + (PD - nc["L"]) / 2
        L = yb - ya
        db.add("nog", f"Noggin {nm}, x = {th(xw)}, between y = {th(g['wa'])} and {th(g['wb'])} ({L:.0f} long" +
               (", coped " + ("both ends" if ca and cb else "one end") if ca or cb else "") + ")",
               boxes=c_section_y(xw, fd, ya, yb, zn0, T_STD, ca, cb), length=L, meta=dict(L=round(L), cope=int(ca) + int(cb), row=xw))
        if xw == X0:        # apron front row sits on C1: screwed down into the C1 flange
            f0 = ya + (COPE["back"] if ca else 0) + 40
            f1 = yb - (COPE["back"] if cb else 0) - 40
            cand = [f0, (f0 + f1) / 2, f1] if f1 - f0 > 300 else [(f0 + f1) / 2]
            for yy in [c for c in cand if abs(c) < CP_HALF - 20]:
                db.add("nps", f"Noggin {nm} to C1", cyls=screw("z", (xc1, yy, zn0 + T_STD), -1, 25, *WAFER), through=["nog", "cp"])
        xi = xw + fd * T_STD
        out_n = xw in (X0, X1) or (xw == XT and min(abs(g["wa"]), abs(g["wb"])) >= 1200 - 1)
        for side, web, yface, sgn in (("a", j, g["fa"], 1), ("b", j + 1, g["fb"], -1)):
            if xw == X1 and LONG[web][4] == "edge":
                continue            # rear closer: no cleat at the edge purlin; its end slides past the cold edge purlin web
            legN = bx(xi, xi + fd * nc["t"], yface, yface + sgn * nc["leg"], zc0, zc0 + nc["L"])
            legP = bx(xi, xi + fd * nc["leg"], yface, yface + sgn * nc["t"], zc0, zc0 + nc["L"])
            db.add("ncl", f"Cleat, noggin {nm} at y = {th(g['wa'] if side == 'a' else g['wb'])}", boxes=[legN, legP])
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
            db.add("stf", f"Door-post stiffener at y = {th(y)}", boxes=[legB, legA])
            for zz in (55, 110, 165):
                db.add("ns", f"Stiffener screw at y = {th(y)}", cyls=screw("x", (xi + fd * STIFF["t"], y + sig * 23.5, z0 + zz), -fd, NS_L, *HEX12, hexhead=True), through=["stf", "nog"])

    # ------------------------------------------------------------ phase 6: insulation
    db.T("soft", "N2", "Soft stone-wool roll inside the C", "Unfaced loft roll, folded double and pushed in past the lips, before the slab goes down. Cut round the cleat bolts' nuts and the door-post stiffeners.", 6, "soft", unit="m")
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
                db.add("soft", f"Inside noggin {nm}", boxes=[bx(x0, x1, a, b, nog_z(xw) + 2.5, nog_z(xw) + PD - 2.5)], length=b - a)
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
         f"Middle bolt of each hot plate: round 13 hole, tight. Base plate bolts sit {BASE_BOLT_Y} off the rail line on the flange side.", 7, "bolt")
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
         "Track legs into the panel skin (front panels 2 per face, rear panel 7 on the outside face), the edge flashings to the purlin lips and the rear flashing to the rear closer web.", 9, "screw")
    fg = FLASH
    db.T("fls", "S10", f"Side edge flashing, 0.55 galv, {fg['up'] + fg['top'] + fg['down'] + fg['hem']:.0f} girth",
         f"100 up behind the cladding (loose), 25 across the edge purlin, {fg['down']:.0f} down over the open sides of the edge purlin and the base edge purlin "
         "to 2 below the base frame (about 4 above the slab), 10 hem. Screwed to the edge purlin's top and bottom lips and the base edge purlin's bottom lip.", 9, "sheet")
    db.T("fla", "S10a", f"Apron edge flashing, 0.55 galv, {fg['top'] + Z_C + 2 + fg['hem']:.0f} girth",
         f"In front of the insulated box (x = {th(X0)} to {th(XT)}): 25 over the base edge purlin's top flange, down over its open side to 2 below it, 10 hem. "
         "Screwed to its top and bottom lips; butts the side flashing at x = −200.", 9, "sheet")
    db.T("flr", "S11", f"Rear edge flashing, 0.55 galv, {fg['up'] + fg['down'] + fg['hem']:.0f} girth",
         f"Over the rear closer and the ends of the purlins and C21: 100 up (loose), {fg['down']:.0f} down to 2 below the base frame, 10 hem, 75 returns at the corners lapped loose. "
         "Screwed to the rear closer only, so it moves with the purlins; its lower part hangs free over C21.", 9, "sheet")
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
            for zf in (Z_P - 10, Z_S + 10, 10):         # edge purlin top lip, its bottom lip, base edge purlin bottom lip
                db.add("tsl", "Side flashing screw", cyls=screw("y", (x, sg * (EDGE + fl["t"]), zf), -sg, 16, *HEX10, hexhead=True), through=["fls", "ep", "bep"])
        db.add("fla", f"Apron flashing, {'left' if sg < 0 else 'right'}", length=XT - X0,
               boxes=[bx(X0, XT, sg * (EDGE - fl["top"]), sg * (EDGE + fl["t"]), Z_C, Z_C + fl["t"]),
                      bx(X0, XT, sg * EDGE, sg * (EDGE + fl["t"]), Z_P - fl["down"], Z_C),
                      bx(X0, XT, sg * (EDGE + fl["t"]), sg * (EDGE + 2 * fl["t"]), Z_P - fl["down"], Z_P - fl["down"] + fl["hem"])])
        for x in (X0 + 50, (X0 + XT) / 2, XT - 50):
            for zf in (Z_C - 10, 10):                   # base edge purlin top and bottom lips
                db.add("tsl", "Apron flashing screw", cyls=screw("y", (x, sg * (EDGE + fl["t"]), zf), -sg, 16, *HEX10, hexhead=True), through=["fla", "bep"])
    # rear flashing, standing off the closer by the wafer heads of the outside-driven cleat screws
    xf = X1 + FL_OFF
    db.add("flr", "Rear flashing", length=2 * EDGE,
           boxes=[bx(xf, xf + fl["t"], -EDGE - 3 * fl["t"], EDGE + 3 * fl["t"], Z_P - fl["down"], Z_P + fl["up"]),
                  bx(xf + fl["t"], xf + 2 * fl["t"], -EDGE - 3 * fl["t"], EDGE + 3 * fl["t"], Z_P - fl["down"], Z_P - fl["down"] + fl["hem"])] +
                 [bx(X1 - fl["ret"], xf, sg * (EDGE + 2 * fl["t"]), sg * (EDGE + 3 * fl["t"]), Z_P - fl["down"], Z_P) for sg in (-1, 1)])
    for g in nog_pieces():
        if g["xw"] != X1:
            continue
        a = g["ya"] + (COPE["back"] if g["ca"] else 0) + 20
        b = g["yb"] - (COPE["back"] if g["cb"] else 0) - 20
        n = max(1, math.ceil((b - a) / 600))
        for i in range(n):
            y = a + (b - a) * (i + 0.5) / n
            db.add("tsl", "Rear flashing screw", cyls=screw("x", (xf + fl["t"], round(y, 1), nog_z(X1) + PD - 17), -1, 16, *HEX10, hexhead=True), through=["flr", "nog"])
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
FASTENER_TYPES = {"eps", "ecb", "cb", "pb", "pbw", "slv", "cslot", "ss", "ns", "ns3", "nso", "nps", "rn", "rns", "rnc", "cs", "pslot",
                  "weld", "rweld", "tsf", "tsl"}
SOFT_TYPES = {"soft", "wool1", "wool2", "outer", "panel", "slab", "gsk"}
LAPS = [{"strip"}, {"pan", "pann"}, {"fls"}]
HARD_VS_OVEN = {"pan", "pann", "bp", "bpc", "run", "runc", "chq", "stop", "vr", "vrc", "trk", "fls", "fla", "flr", "weld", "rweld"}
SCREW_TYPES = {"eps", "ss", "ns", "ns3", "nso", "nps", "cs", "tsf", "tsl"}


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
    W16, W16H, NUT16, W12H, NUT12 = ("washer 34 OD", 3.0), ("washer 50 OD", 3.0), ("nut M16", 13.0), ("heavy washer 30 OD", 3.0), ("nut M12", 10.8)
    W10, W10H, NUT10 = ("washer", 2.0), ("washer 30 OD", 3.0), ("nut M10", 8.4)
    k4, L4 = 3, LONG[3]                                   # C4 under L4 (rail at y = -200): the typical crossing
    x4, s4 = CPX[k4], -CP_DIR[k4]
    w4, d4 = L4[0], L4[1]
    yh4 = cross_hole_y(w4, d4)
    xs4 = x4 + s4 * CL_SLIDE["cold"]
    x2 = CPX[1]
    n_cross = sum(1 for k in CLEATED_CPS for (w, d, xa, xe, r, t) in LONG
                  if r != "edge" and xa <= CPX[k] - 1 and CPX[k] - CP_DIR[k] * (CL_FIX["b"] if k in FIXED_CPS else CL_SLIDE["b"]) <= xe + 1)
    # frame
    C("cross", "Cross purlin on its packs", ["cp", "shim"], "Steel packs 75 × 75, plates 1, 2, 5 and 10",
      [("pack (nominal)", SHIM)],
      f"21 cross purlins, all the same: C220 × 70 × 2.5, {th(2 * CP_HALF)} long, ends 2 short of the base edge purlins" +
      f". Webs (outer face) at x = {th(CPX[0])}, {th(CPX[1])}, then {th(CPX[2])} to {th(CPX[19])} at 600, and {th(CPX[20])}. C1 to C20 open toward the door; C21 is turned round, flush with the rear end. "
      "6 packs under each, under the bottom flange on every top purlin line inside the edges, plus one under each base edge purlin at every cross purlin. Survey all 168 pack spots on the slab first; the 6 pack goes on the highest spot, and any spot more than 4 above it is ground down. "
      "Level the cross purlin tops to ±2 over 12 m. At most 3 plates per pack (1, 2, 5, 10 make every size from 2 to 17), thickest on top. A 6 gap is too thin to grout, so the packs are the permanent bearing. "
      "Nothing is welded and nothing is anchored: a dab of construction adhesive holds each pack while you level, and the bolted frame and the weight of the floor and the oven hold it after that.",
      "Packs go in from the side as each cross purlin is levelled.",
      V("Packs under a cross purlin", 1, (x4 - PB / 2, 1990, 0), 200, 15, 420, "From the open side of C4, low down: the packs under its bottom flange at the wall line and under the base edge purlin."))
    C("base-edge", "Cross purlin to base edge purlin", ["bep", "ecl", "ecb", "cp"], f"Edge bracket 75 × 75 × 6 × {EDGE_CL['L']}; 4 M16 × 35 bolts, 2 washers 34 OD each, normal nuts",
      [("edge bracket", EDGE_CL["t"]), ("purlin web", PT)],
      f"Two base edge purlins, C220 × 70 × 2.5 × {th(X1 - X0)}, one down each outer edge of the base frame (x = {th(X0)} to {th(X1)}), web at y = ±{th(BEP_W)}, open side out, flange tips flush with the platform edge. "
      f"They sit on the outer pack at every cross purlin, and the top edge purlins (L1, L8) sit straight on them. "
      f"Every cross purlin butts up to the edge purlin web, 2 clear, with a full-height edge bracket in the corner on the outer faces of both webs ({EDGE_CL['L']} tall, {EDGE_CL['z0']} clear top and bottom): "
      f"two bolts through the cross purlin's punched pair at y = ±{th(abs(cross_hole_y(-BEP_W, -1)))}, two through the edge purlin's punched pair {EDGE_CL['g']} past the cross purlin web, at {HOLE_IN} and {PD - HOLE_IN} up. "
      f"Punch the edge purlins' hole pairs at the {len(CPX)} cross purlin positions ({EDGE_CL['g']} on the bracket side of each web). All tight: the base frame stays cold.",
      "From inside the frame for the cross purlin bolts (nuts inside the C, from the bay in front); from outside the platform for the edge purlin bolts (nuts on its open side). Before the top purlins.",
      V("Edge bracket", 1, (CPX[3] + 60, -BEP_W + 60, 110), 38, 24, 1100, "C4, left-hand end: the cross purlin butting up to the base edge purlin web, the full-height edge bracket bolted to both, two bolts each leg."),
      under_head=[W16], under_nut=[W16], nut=NUT16, L=BOLT_L, qty="{bep} A14 + {ecl} A15 + {ecb} F1")
    C("cleat-cp", "Crossing cleat to cross purlin", ["xcf", "xcs", "cb"], "M16 × 35 bolt, galv, 2 washers 34 OD, normal nut",
      [("cleat leg A", CL["t"]), ("cross purlin web", PT)],
      f"One cleat at every crossing of a rail or wall purlin over C1 to C20: {n_cross} (the edge purlins have none). Bolted through the cross purlin's upper punched hole (43 down from its top), {CL['g']} out from the top purlin's web line. "
      "Leg A goes flat on the outer face of the cross purlin web, leg B square to it, with its outer face on the top purlin's web line: run a string line along each purlin line and set every leg B to it before you tighten. Leg A is cut away above 73, so it stops 2 below the cross purlin top and the bay strip passes over it. Tight.",
      "From above, before the top purlins: head on the cleat, nut and washer inside the C from the bay in front of the cross purlin.",
      V("Crossing cleat on the cross purlin", 2, (x4 + 30, w4 + 50, Z_C - 30), 38, 28, 460, "C4 at the y = −200 rail line, before the top purlins: the sliding cleat bolted through the cross purlin's upper punched hole, leg B standing up for the top purlin."),
      under_head=[W16], under_nut=[W16], nut=NUT16, L=BOLT_L, qty="{xcf} A2 fixed + {xcs} A3 sliding + {cb} F1")
    # strips
    rows_ = strip_rows()
    widths = sorted({round(b - a, 1) for a, b, _ in rows_}, reverse=True)
    jx = CPX[STRIP_JOINT_CPS[0]] + CP_DIR[STRIP_JOINT_CPS[0]] * PB / 2
    C("strip", "1.2 strips between the purlins", ["strip", "ss"], "10g-16 × 16 wafer-head self-drilling screw, #3 point",
      [("1.2 strip", SHEET_T), ("cross purlin top flange", PT)],
      f"{len(rows_)} strips across the floor, one in each bay between the top purlins, {', '.join(f'{w:g}' for w in widths)} wide, laid after the purlins. "
      f"Each stops {STRIP_GAP} clear of a purlin's lips and {STRIP_GAP} clear of the crossing cleats on a web side ({CL['t'] + STRIP_GAP:g} from the web); beside the edge purlins they stop at the cross purlin ends. Nothing needs a hole. "
      f"They start {STRIP_GAP} behind the front closer (x = {th(STRIP_X0)}, on the C2 flange) and run to the rear end. End joints butt on the middle of the C6, C11 and C16 flanges "
      f"(x = {th(jx)}, {th(jx + 3000)}, {th(jx + 6000)}): every strip is 3 000 long except the front ones ({th(jx - STRIP_X0)}). "
      "The x = 0 and x = 11 100 noggins hang flush with the purlins and push the strip under them down about 1: it bends that easily between the cross purlins. The rear closer sits on the strips over C21. "
      "Screws 3.7 of steel, at most 300 apart across each strip on every cross purlin, one row 16 each side of a joint, none under the noggins. The strips only carry the insulation.",
      "From above, down the bay, before the noggins: a 150 bit extension reaches the narrow bays.",
      V("Strip end joint, cut", 4, (jx, -700, Z_ST), 90, 15, 260, "Cut along the floor through a screw row: two strips butt on the middle of the C6 flange, one screw row each side.", cy=-700),
      qty="{strip} S1 + {ss} F3b")
    # top purlins
    C("rail-cp", "Rail purlin over a cross purlin (fixed at C1 and C2)", ["lp", "pb", "xcf"], "M16 × 35 bolt, galv, 2 washers 34 OD, normal nut",
      [("cleat leg B", CL["t"]), ("purlin web", PT)],
      f"The purlin's bottom flange sits straight on the cross purlin's top flange: that carries the wheel load. The cleat keeps the purlin in line and holds it down. At C1 and C2 (the fixed point, both cold, in front of the door line) leg B has a round 18 hole, {CL['g']} from the heel, through the purlin's lower punched hole (43 up): bolt done up tight. The purlins grow toward the rear from here.",
      "Head on the cleat from the bay; washer and nut inside the C through its open side, ring spanner between the lips.",
      V("Fixed crossing at C2", 3, (x2 + 30, w4 + 40, Z_S + 30), 40, 26, 460, "C2 at the y = −200 rail line: the rail purlin straight on the cross purlin, bolted tight to the fixed cleat."),
      under_head=[W16], under_nut=[W16], nut=NUT16, L=BOLT_L)
    C("slide", "Sliding crossing, C3 to C20", ["pb", "pbw", "slv", "cslot", "xcs"], "M16 × 35 bolt, 50 OD washer, sleeve 26.9 × 3.2 × 6.5, 34 OD washer, normal nut",
      [("sleeve (through the cleat's slot)", SLEEVE_X["L"]), ("purlin web", PT)],
      f"Leg B has a {CL_SLIDE['slot_w']} slot along it, bolt centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel. The sleeve stands on the purlin web through the slot and is 0.5 longer than the cleat is thick, so the nut goes up tight against the sleeve while the cleat stays free between web and washer. "
      f"At 10 to 25 °C the bolt sits {CL_SLIDE['cold'] - CL_SLIDE['c0']} from the heel end of the slot (the purlin's holes are punched {CL_SLIDE['cold']} past the cross purlin web); it moves away from the heel as the purlin grows, about 22 at C20 at 180 °C, with {CL_SLIDE['c1'] - CL_SLIDE['cold']} available. "
      "The 50 OD washer spans the slot, so the cleat also holds the purlin sideways and down. Normal nuts: done up tight on the sleeve, they have nothing to work loose against.",
      "As the fixed crossings. Drop the sleeve into the slot first, then the bolt through it from the bay side.",
      V("Sliding crossing, cut", 3, (xs4, w4 + 12, Z_HB), 150, 14, 380, "Cut through the bolt at C4: the sleeve through the cleat's slot standing on the purlin web, the 50 OD washer over it, the nut inside the C.", cx=xs4),
      under_head=[W16H], under_nut=[W16], nut=NUT16, L=BOLT_L, qty="{pb} rail + {pbw} wall F1 bolts, of which {slv} sliding (F1t sleeves, F1w washers)")
    C("wall-cp", "Wall purlins", ["wp", "pbw"], "As the rail purlins",
      [("cleat leg B", CL["t"]), ("purlin web", PT)],
      "Wall purlins start at x = −200, so their first crossing is C2 (fixed); C3 to C20 slide. They sit straight on the cross purlins like the rail purlins.",
      "As the rail purlins.",
      V("Wall and edge purlins", 3, (CPX[5] + 55, -1990, 230), -30, 50, 950, "C6 at the left edge: the wall purlin on its cleat, and the edge purlin sitting straight on the base edge purlin."))
    xe_ = EPS_X[5]
    C("edge-top", "Edge purlin on the base edge purlin", ["ep", "eps", "bep"], f"12-24 × 25 hex self-drilling screw, #5 point, every 600",
      [("edge purlin bottom flange", PT), ("base edge purlin top flange", PT)],
      f"The top edge purlins L1 and L8 sit straight on the base edge purlins, web over web, open sides out, from x = {th(XT)} to {th(X1)}. "
      "They have no crossing cleats: the cross purlins stop 2 short of the base edge purlin, so there is nothing under them to cleat to. "
      f"One screw down through both flanges every 600, {PB / 2:g} out from the web, from x = {th(EPS_X[0])} to {th(EPS_X[-1])}: {len(EPS_X)} a side. "
      "Both purlins are cold and fixed, so nothing slides here. The front closer is cleated to them; the rear closer is not (it slides past their webs as the hot purlins grow).",
      "From outside the platform, through the open side of the edge purlin, with a right-angle drill or a stubby driver. Before the flashing.",
      V("Edge purlin screwed down", 3, (xe_, -BEP_W - PB / 2, Z_C + 4), -60, 40, 520, "From outside, top flange cut away: the edge purlin sitting on the base edge purlin, web over web, one screw down through both flanges.", cz=Z_P - 30),
      qty="{ep} A16 + {eps} F3c")
    # noggins
    C("nog-cope", "Noggin to purlin (coped end)", ["nog", "ncl", "ns"], "Cleat 50 × 50 × 3, 150 long; 4 × 12-24 × 25 hex self-drilling screws, #5 point",
      [("cleat", NOG_CLEAT["t"]), ("noggin web", T_STD)],
      f"Noggins are the same C220, cut on site to web-to-web less 6. Coped where the noggin meets the open side of a purlin: flanges cut back {COPE['back']}, web trimmed to {COPE['web']} so it slides past the 20 lips. One screw line per leg, 32 from the heel: noggin leg at 35 and 115 up the cleat, purlin leg at 55 and 95. Fit and screw the x = −200 row before the x = 0 row.",
      "From the open side of the noggin, before the insulation.",
      V("Noggin cope and cleat", 5, (40, -1255, Z_S + 110), 205, 52, 480, "Top flanges cut away: a front-wall noggin coped past the lips of the rail purlin, with its cleat and screws on one line.", cz=Z_P - 30))
    C("nog-btb", "Back-to-back cleats on one purlin web", ["ncl", "ns3"], "2 × 12-24 × 32 hex self-drilling screws through cleat, web and cleat",
      [("cleat", NOG_CLEAT["t"]), ("purlin web", PT), ("cleat", NOG_CLEAT["t"])],
      "Where a purlin web has a noggin on both faces in the same row, clamp both cleats flat to the web, then drive 2 long screws from one side through all three plies (8.5, inside the #5 point's 4.5 to 12.5). None from the other side.",
      "From the wider bay.",
      V("Back-to-back cleats, cut", 5, (NOG_CLEAT["gauge"] + T_STD, -200, Z_S + 110), 185, 12, 380, "Cut along the through screws at the x = 0 row on L4: both cleats, the purlin web and the two long screws.", cx=NOG_CLEAT["gauge"] + T_STD))
    C("nog-cp", "Apron front noggin on C1", ["nps"], "12-24 × 25 wafer-head self-drilling screw, #5 point",
      [("noggin bottom flange", T_STD), ("C1 top flange", PT)],
      f"Only the x = −700 apron row is screwed down, straight into the C1 flange at x = {th(CPX[0] + CP_DIR[0] * PB / 2)}. It is cold and part of the fixed point at C1 and C2. The rear closer is not screwed down: it rides on the strips over C21 and moves with the purlins.",
      "From inside the noggin C, through its open side.",
      V("Apron noggin on C1, cut", 5, (CPX[0] + CP_DIR[0] * PB / 2, 0, Z_S), 75, 16, 300, "Cut through a screw: the apron front noggin sitting on C1, screwed into its flange.", cy=0))
    C("nog-out", "Cleat screws driven from outside", ["nso"], "12-24 × 25 wafer-head self-drilling screw, #5 point",
      [("noggin web", T_STD), ("cleat", NOG_CLEAT["t"])],
      "On the apron front (x = −700), the front closer beside the apron (|y| over 1 200) and the rear closer. Mark the cleat position on the outside face, then drive through the web into the cleat. Flat heads outside, points inside: nothing sharp at shin height and the flashing lies flat.",
      "From outside.",
      V("Rear closer from outside", 5, (X1, -1200, Z_S + 110), 20, 12, 480, "The rear face: wafer heads of the cleat screws driven in from outside, two per cleat."))
    C("stiffener", "Door-post stiffener", ["stf", "ns"], f"50 × 50 × 3 angle, about {STIFF['L']:.0f} long; 3 × 12-24 × 25 hex screws, #5 point",
      [("stiffener leg", STIFF["t"]), ("noggin web", T_STD)],
      f"Three in each x = 0 noggin beside the doors, at |y| 1 400, 1 500 and 1 600, so any door post centred between 1 350 and 1 650 sits over one. Cut to the measured clear height between the noggin flanges (about {STIFF['L']:.0f}), heel sniped 8 × 8 both ends, tapped tight. Screws 25 from the heel at 55, 110 and 165 up.",
      "On the bench, before the noggin is cleated in: slide them in from the coped end.",
      V("Door-post stiffeners", 5, (30, 1500, Z_S + 110), 25, 58, 620, "Top flange cut away: three stiffeners standing inside the front-wall noggin beside the door.", cz=Z_P - 30))
    C("box-edges", "Front closer and the wall noggins", ["nog"], "Noggins at x = −200 (closer), 0 (front wall), 11 100 (rear wall), 11 300 (closer)",
      [("noggin C220", T_STD)],
      "The insulated box runs x = −200 to 11 300. The front wall track stands on the x = 0 noggin, the rear wall track on the x = 11 100 noggin. "
      "The apron noggins and the front closer sit straight on C1 and C2 or hang on their cleats; the x = 0 and x = 11 100 noggins hang on their cleats, tops flush with the purlins, and push the strips under them down about 1. "
      "The rear closer sits on the strips over C21, 1.2 above the purlin tops: only the flashing and the outer insulation sit on it.",
      "—",
      V("Front of the insulated box", 6, (-100, -1300, Z_S + 80), 212, 34, 1700, "The apron (no insulation), the front closer at x = −200 and the front wall noggin at x = 0."))
    C("insul", "Insulation", ["soft", "wool1", "wool2"], "Soft stone-wool roll in each C; 2 × 100 rigid slab between purlins",
      [("slab layer 1", 100), ("slab layer 2", 100)],
      f"Slab cut square: tight to the web on the closed side, tight to the lips on the open side; notch layer 1 about 25 × 130 round each cleat. Joints staggered 600. Two layers fill {2 * SLAB['T']} of the {Z_P - Z_ST:.0f} between the strips and the purlin tops: the top {Z_P - Z_ST - 2 * SLAB['T']:.0f} stays as still air under the pans (or add a 20 layer if you can get it). Never proud of the purlin tops. Never pack slabs up.",
      "Soft roll first, pushed in past the lips and cut round the nuts and stiffeners, then the slab.",
      V("Insulation, cut", 6, (2500, 900, Z_ST + 30), 202, 30, 1050, "Cut across the floor: soft roll packed inside each C; two layers of rigid slab between the purlins, joints staggered.", cx=2500),
      qty="{soft} N2 + {wool1} N1 (layer 1) + {wool2} N1 (layer 2)")
    # rails
    xr = plate_bolts(HOT0, HOT_SPLICE[0])[1]
    xmid = (plate_bolts(HOT0, HOT_SPLICE[0])[0] + xr) / 2
    C("runner", "Base plate on its runner", ["bp", "run", "rweld"], "30 × 8 flat runner, shop welded under the plate",
      [("runner", RUNNER["t"]), ("base plate", BASE_T)],
      "The runner runs from the rail line 30 toward the purlin flange, so it sits on the purlin web and its corner, right under the rail; the web stands straight on each cross purlin. 40 long fillets at 250 on both edges, staggered; weld it before the rail and check the plate is straight. It stops 10 short of each plate end.",
      "In the shop.",
      V("Runner, cut between bolts", 7, (xmid, 1200, Z_P + 6), 200, 14, 330, "Cut between two bolts: the plate sits on the runner right over the purlin web; the pan edge slides in the 8 mm slot beside it.", cx=xmid),
      qty="{bp} A8 + {run} A13 + {rweld} stitch welds")
    C("baseplate", "Rail base plate to rail purlin", ["rns", "rn"], "M10 × 40 bolt, 30 OD × 3 washer, sleeve 16 OD × 11 (slots only), 24 OD × 6 spacer, steel rivnut",
      [("sleeve (slotted holes)", SLEEVE["L"]), ("spacer", SPACER), ("rivnut head", RIVNUT_HEAD)],
      f"Bolts {BASE_BOLT_Y} off the rail line on the flange side, 50 from each plate end (A8b: the last one at x = {th(STOP['x'] - 30)}, 30 in front of the end stop, clear of its foot), 500 max apart. Middle bolt of each hot plate: round 13, tight (the fixed point). The rest: 17 × 30 slots with a sleeve standing on the spacer, so the bolt is tight and the plate slides under the washer with 0.5 to spare. Rivnut head + spacer = 7.5, 0.5 under the runner, so the runner always bears. Slotted rivnuts are marked through a centring slug sitting in the slot; at bolting (10 to 25 °C) every sleeve sits within ±1 of its slot centre. High-temperature threadlocker (230 °C or more), about 25 Nm.",
      "From above. Rivnuts set in phase 4, before the soft roll.",
      V("Sliding bolt, cut", 7, (xr, 1240, Z_P + 16), 158, 14, 330, "Cut through a slotted base-plate bolt: rivnut, 6 mm spacer, sleeve through the plate's slot, 30 OD washer, the runner on the web beside it.", cx=xr),
      under_head=[W10H], L=40, qty="{rns} F5 sliding (with F5s) + {rn} F5 fixed")
    C("vrail", "V rail to base plate", ["vr", "weld"], "Stitch weld 50 long at 200 centres, both toes, staggered",
      [("rail toe", 6)],
      f"Rail 50 × 50 × 6 angle, apex up, centred on the plate. The toes are square-cut, so it stands on its inner toe corners and the apex is {Z_V - Z_PLT:.1f} above the plate (38 to 39.6 with the toe radius: measure the first rail). Shop welded after the runner, the stitches filling the 45° groove at each toe. Every toe gets a weld within 10 of each rail end, so no end can spring under a wheel.",
      "In the shop.",
      V("V rail welds", 7, (3000, 1200, Z_V - 15), 222, 38, 520, "Stitch welds both sides of the rail, staggered."),
      qty="{vr} A9 + {weld} stitch welds")
    C("splice", "Rail joint at x = 6 000", ["bp", "vr"], "12 gap in plate and rail",
      [("base plate", BASE_T)],
      "Door-end plates and rails 12 to 6 000 (5 988), rear ones from 6 012. Set the 12 gap with a spacer, line up and level the rail apexes across it, and break the rail-head edges 2 × 45°. A wheel barely notices 12.",
      "From above.",
      V("Rail joint", 7, (HOT_SPLICE[0] + 6, 200, Z_V - 15), 232, 36, 520, "The 12 gap in plate and rail at x = 6 000, with a bolt each side."))
    C("door", "Door line rail joint", ["vrc", "bpc"], "15 gap, square cut",
      [("base plate", BASE_T)],
      "Hot rails start at x = 12; the cold apron rails end at x = −3. Ends square, lined up and level, rail-head edges broken 2 × 45°.",
      "From above.",
      V("Door joint", 8, (4, 200, Z_V - 27), 205, 40, 620, "Hot rail and cold rail meet at the door line with a 15 mm square gap."))
    C("stop", "Rear end stop", ["stop"], "100 × 100 × 10 angle, 140 long, shop welded across the base plate",
      [("base plate", BASE_T)],
      f"Face at x = {STOP['x']:g}; top at {Z_PLT + STOP['leg']:.0f}. It must stand at least 10 above the wheel axle (rail top about {Z_V:.0f} + the wheel's groove-root radius), so it suits wheels with a groove-root radius up to about 50; for bigger wheels use 150 × 100 × 10, 150 leg up (top {Z_PLT + 150:.0f}), and check the rack frame clears {Z_PLT + 150:.0f}. 6 fillet across the front heel (140) and along both sides of the foot (2 × 100). Design force at least 10 kN per stop at axle height, for the engineer to confirm. The hot rail stops 10 short of it.",
      "In the shop.",
      V("Rear end stop", 7, (STOP["x"] + 30, 1200, Z_P + 91), 210, 30, 620, "End stop welded across the base plate, its face above the wheel axle."))
    C("pans", "Floor pans", ["pan", "pann"], "3 mm galv, loose",
      [("pan", PAN_T)],
      f"Long edges tuck under the base plates in the 8 mm slot (2 clear even at a lap): {BASE_W / 2 - PAN_GAP:g} on the web side, {BASE_W / 2 - PAN_GAP_B:g} on the bolt side, where the edge stays 6 clear of the 24 OD spacers. End laps 50, door-end piece on top. Outer runs {PAN_OUT - VR[-1] - PAN_GAP_B:g} wide + 80 upstand, 6 clear of the wall track; at each lap the upper piece's last 50 is notched {PAN_LAP_TRIM} in from the upstand face, through upstand, bend and flat. Pans run x = {th(PANX0)} to {th(PANX1)}: 14 onto the front closer's flat (lay each run's front piece to a line) and 18 short of the rear wall track. No sealant to the walls.",
      "Laid by hand.",
      V("Pan lap and upstand", 7, (PANX0 + PAN_L - PAN_LAP / 2, -1860, Z_P + 16), 62, 30, 640, "Pan end lap and the 80 upstand on the outer run, at the wall line."))
    C("pan-notch", "Outer pan notched at the front wall", ["pann", "trk"], "Notch x < 60, |y| > 1 490 (R10 inside corner)",
      [("pan", PAN_T)],
      f"The first piece of each outer run is notched so the front wall and its track stand on the x = 0 noggin, not on a loose pan: 10 clear of the wall's inside face and of the door edge. Notch the flat blank before folding: {PAN_NOTCH['x'] - PANX0:g} along x by {PAN_OUT - VR[-1] - PAN_GAP_B + PAN_UP - BEND_DED - (PAN_NOTCH['y'] - VR[-1] - PAN_GAP_B):.0f} across, measured from the upstand edge, leaving a {PAN_NOTCH['y'] - VR[-1] - PAN_GAP_B:g} tongue; R10 inside corner. The upstand then starts at x = 60 and the tongue runs out through the door opening.",
      "Cut before folding and laying.",
      V("Pan notch at the front wall", 9, (30, 1640, Z_P + 11), 18, 30, 900, "Inside the oven at the front corner: the notched pan, the front wall track and the side wall track.", tint=.05))
    C("chq", "Apron chequer plate", ["chq", "cs"], "12-24 × 25 wafer-head screw, 4 per plate",
      [("chequer plate", 6), ("noggin top flange", T_STD)],
      f"6 mm chequer plate between the cold base plates, x {str(CHQ_X[0]).replace('-', '−')} to {str(CHQ_X[1]).replace('-', '−')}, on the apron noggins and the front closer. 10 gap to the pans.",
      "From above.",
      V("Apron", 8, (-400, 0, Z_P + 4), 145, 38, 1650, "Chequer plate between the rail base plates in front of the doors, on the apron noggins."))
    C("rear", "Rear end", ["nog", "cp"], "Rear wall noggin x = 11 100, rear closer x = 11 300 riding on C21",
      [("noggin C220", T_STD)],
      "C21 is turned round, flush with the rear end, and has no cleats: the top purlins just rest on it (at the last support the purlins only ever push down) and slide over it as they grow. The last cleats are at C20. The rear closer sits on the strips over C21 (1.2 above the purlin tops), not screwed down, cleated to the purlins it moves with: no cleat at the edge purlins. Keep 25 clear behind x = 11 300: the purlin ends and closer move out up to about 22 when hot.",
      "—",
      V("Rear end", 5, (11180, 1450, Z_S), 205, 44, 1250, "Rear wall noggin, rear closer and the turned C21 under them, with the top flanges cut away.", cz=Z_P - 30))
    C("wall", "Side wall on the floor", ["trk", "tsf", "gsk", "fls"], "Wall base track 1.2 galv, glass-fibre gasket 50 × 3, 10g wafer screws at 600",
      [("track", TRACK["t"]), ("gasket", GASKET)],
      "Side track screwed to the wall purlin top flange at y = ±1 925, at most 600 apart. It runs from x = 0 to 11 150, 50 past the rear wall, in two 5 575 lengths butted at x = 5 575 with a screw 25 each side of the joint; the gasket runs the same length. The panel stands loose in it on the gasket, so the floor can slide under the wall either way. The edge flashing caps the edge purlin, laps up loose behind the cladding and runs down over the open sides of the edge purlin and the base edge purlin to 2 below the base frame.",
      "From above, before the panels.",
      V("Side wall on the floor, cut", 9, (3000, 1980, 300), 186, 8, 1500, "Cut across the floor with the oven on: the wall panel in its track on the wall purlin, the outer insulation, and the edge flashing down over both edge purlins to the slab.", cx=3000))
    C("front-wall", "Front wall on the floor (fixed point)", ["trk", "tsf", "tsl", "stf"], "Front track screwed to the x = 0 noggin (3 each) and to the panel (2 per face)",
      [("track", TRACK["t"]), ("gasket", GASKET)],
      "The front wall beside the doors stands in its track on the x = 0 noggin, over the stiffeners. Screwed to the floor and to the panel: this is the one place the oven is fixed to the floor, right where the floor hardly moves.",
      "From both faces.",
      V("Front wall base, cut", 9, (25, 1600, Z_P - 29), 92, 10, 600, "Cut along the front wall beside the door: the track on the x = 0 noggin, a stiffener inside it, the notched pan.", cy=1600, cyf=True))
    C("rear-wall", "Rear wall on the floor (sliding)", ["trk", "tsl", "flr"], "Rear track screwed to the panel only (7 on the outside face)",
      [("track", TRACK["t"]), ("gasket", GASKET)],
      "The rear track sits loose on the x = 11 100 noggin flange, so the floor slides under the rear wall. At the rear wall the oven and the floor move up to about 10 to 20 relative to each other, either way: the oven ahead while heating, the floor ahead while cooling. The side tracks run 50 past the rear wall for this. Pans stop 18 short of the rear track. The rear flashing is screwed to the rear closer only and moves with it; it runs down over the end of C21 to 2 below the base frame.",
      "From outside, before the outer insulation.",
      V("Rear wall base, cut", 9, (11160, 600, Z_P + 1), 92, 12, 760, "Cut across the rear: the rear wall in its loose track on the noggin, the pan end, the rear closer and its flashing.", cy=600, cyf=True))
    return out


OVERALL = [
    dict(name="Whole floor", stage=8, p=[-6.2, 6.4, -10.8], t=[5.2, 0, 0], note="Everything in the floor, built. Tap any part, or pick one from the parts list."),
    dict(name="Base frame", stage=2, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phases 1 and 2: 21 cross purlins and the 2 base edge purlins on their packs, the full-height edge brackets and the crossing cleats bolted to the punched holes. No anchors: the weight holds it."),
    dict(name="Top purlins", stage=3, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phase 3: eight top purlins straight on the cross purlins. Six bolted to their crossing cleats; the two edge purlins screwed down to the base edge purlins."),
    dict(name="Strips", stage=4, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phase 4: the 1.2 strips in the bays between the top purlins, screwed to the cross purlins."),
    dict(name="Noggins", stage=5, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phase 5: the noggins, their cleats and the door-post stiffeners."),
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
    stf_L = round(STIFF["L"])

    def bars(pieces, bar=6000, spare=0):
        b = len(ffd(pieces, bar)) + spare
        return b
    nog_pieces_ = [L for (L, c), q in nogs.items() for _ in range(q)]
    a7_pieces = [NOG_CLEAT["L"]] * n("ncl") + [stf_L] * n("stf")
    a8_pieces = [L for L, q in list(hot.items()) + list(cold_bp.items()) for _ in range(q)]
    a9_pieces = [L for L, q in list(vr.items()) + list(cold_vr.items()) for _ in range(q)]
    a13_pieces = [L for L, q in list(runs.items()) + list(cold_run.items()) for _ in range(q)]
    nb = dict(A2=bars([CL["H"]] * n("xcf") + [EDGE_CL["L"]] * n("ecl")), A3=bars([CL["H"]] * n("xcs")), A7=bars(a7_pieces), A8=bars(a8_pieces),
              A9=bars(a9_pieces), A13=bars(a13_pieces))
    coil_m = (n("cp") * 2 * CP_HALF + (n("lp") + n("bep")) * (X1 - X0) + (n("wp") + n("ep")) * (X1 - XT) + sum(nog_pieces_) + 6000) / 1000
    hy = sorted(cross_hole_y(w, d) for w, d, *_ in LONG)
    CUT = [("A1", "C220 x 70 x 20 x 2.5, rolled from the 400 coil", 2 * CP_HALF, n("cp"),
            "Cross purlins C1-C21, all the same. Punch 18 hole pairs (43 in from top and bottom, 134 apart) at y = " + ", ".join(f"+-{h:g}" for h in hy if h > 0) +
            " (from the middle), i.e. " + ", ".join(f"{h + CP_HALF:g}" for h in hy) + " from one end", "from the coil")]
    ehx = ", ".join(str(round(xw - d * EDGE_CL["g"] - X0)) for xw, d in zip(CPX, CP_DIR))
    CUT.append(("A14", "C220 x 70 x 20 x 2.5, rolled from the 400 coil", X1 - X0, n("bep"), "Base edge purlins, one each side. Punch hole pairs at " + ehx + " from the front end (both holes used: the edge brackets)", "from the coil"))
    CUT.append(("A15", "75 x 75 x 6 angle", EDGE_CL["L"], n("ecl"), f"Edge brackets, cross purlin to base edge purlin: two round 18 holes in each leg, {EDGE_CL['g']} from the heel, {HOLE_IN - EDGE_CL['z0']} and {PD - HOLE_IN - EDGE_CL['z0']} up", "from the A2 bars"))
    CUT.append(("A2", "75 x 75 x 6 angle", CL["H"], n("xcf"), f"Fixed crossing cleats, C1 and C2: leg A cut away above 73; round 18 holes {CL['g']} from the heel, leg A 32 up, leg B 119 up", f"{nb['A2']} x 6 m, with A15"))
    CUT.append(("A3", "125 x 75 x 6 angle", CL["H"], n("xcs"), f"Sliding crossing cleats, C3-C20: 75 leg cut away above 73, round 18 hole {CL['g']} from the heel 32 up; 125 leg: {CL_SLIDE['slot_w']} slot 119 up, centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel", f"{nb['A3']} x 6 m"))
    hx = lambda w, d: ", ".join(str(round(cl + CP_DIR[k] * 0 + (-CP_DIR[k]) * (CL["g"] if k in FIXED_CPS else CL_SLIDE["cold"]) - w)) for k, cl in enumerate(CPX) if k in CLEATED_CPS and w <= cl - 1)
    CUT.append(("A4", "C220 x 70 x 20 x 2.5, rolled from the 400 coil", X1 - X0, n("lp"), "Rail purlins L3-L6. Punch hole pairs at " + hx(X0, 0) + " from the front end", "from the coil"))
    CUT.append(("A5", "C220 x 70 x 20 x 2.5, rolled from the 400 coil", X1 - XT, n("wp"), "Wall purlins L2, L7. Punch hole pairs at " + hx(XT, 0) + " from the front end", "from the coil"))
    CUT.append(("A16", "C220 x 70 x 20 x 2.5, rolled from the 400 coil", X1 - XT, n("ep"), "Edge purlins L1, L8, no holes: they sit on the base edge purlins, screwed down at 600", "from the coil"))
    for i, ((L, cope), q) in enumerate(sorted(nogs.items(), key=lambda kv: (-kv[0][0], kv[0][1]))):
        CUT.append((f"A6{chr(97 + i)}", "C220 x 70 x 20 x 2.5 (no holes)", L, q, f"Noggin, {cope}. Measure web to web on site and cut 6 short", "from the coil, plus one 6 m spare" if i == 0 else ""))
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
    CUT.append(("A12", "50 x 50 x 3 angle", stf_L, n("stf"), "Door-post stiffeners inside the x = 0 noggins; cut to the measured clear height, heel sniped 8 x 8", "from the A7 bars"))
    for i, (L, q) in enumerate(sorted(runs.items(), reverse=True)):
        CUT.append((f"A13{chr(97 + i)}", f"{RUNNER['w']} x {RUNNER['t']} flat", L, q, "Runner under the hot base plate, " + ("door end" if i == 0 else "rear end"), f"{nb['A13'] + 1} x 6 m incl. one spare, with A13c" if i == 0 else ""))
    for L, q in cold_run.items():
        CUT.append(("A13c", f"{RUNNER['w']} x {RUNNER['t']} flat", L, q, "Runner under the cold base plate", ""))
    # strips, pans, chequer, tracks, flashing
    sh = {}
    for p in by.get("strip", []):
        m = p["meta"]; key = (m["w"], m["L"]); sh[key] = sh.get(key, 0) + 1
    strip_pieces = [(w, L) for (w, L), q in sh.items() for _ in range(q)]
    strip_sheets = len(nest_sheets(strip_pieces, *STRIP_SHEET))
    SHEET = []
    for (w, L), q in sorted(sh.items(), key=lambda kv: (-kv[0][0], -kv[0][1])):
        SHEET.append(("S1", "1.2 mm galv strip", f"{w:g} x {L}", q, "In the bays between the top purlins, on the cross purlins; cut from 1250 x 3000 sheets"))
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
    g_side = fl["up"] + fl["top"] + fl["down"] + fl["hem"]
    SHEET.append(("S10", f"0.55 galv flashing, girth {g_side:.0f}", f"{' / '.join(str(L) for L in fls_L)} long: 100 up, 25 across, {fl['down']:.0f} down, 10 hem", n("fls"),
                  "Side edge flashing over the open sides of the edge purlin and the base edge purlin, to 2 below the base frame, lapped 100, screwed to the edge purlin's top and bottom lips and the base edge purlin's bottom lip"))
    SHEET.append(("S10a", f"0.55 galv flashing, girth {fl['top'] + Z_C + 2 + fl['hem']:.0f}", f"{XT - X0:.0f} long: 25 across, {Z_C + 2:.0f} down, 10 hem", n("fla"),
                  "Apron edge flashing over the base edge purlin in front of the box, screwed to its top and bottom lips"))
    SHEET.append(("S11", f"0.55 galv flashing, girth {fl['up'] + fl['down'] + fl['hem']:.0f}", f"{2 * EDGE + 2 * fl['ret']:.0f} long incl. 2 x {fl['ret']} returns: 100 up, {fl['down']:.0f} down, 10 hem", n("flr"), "Rear edge flashing, down over C21 to 2 below the base frame, screwed to the rear closer only"))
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
    INSUL = [("N1", f"Rockwool slab {SLAB['T']} mm, 140 kg/m3 or denser, {SLAB['L']} x {SLAB['W']}", f"{slabs} slabs", f"{len(pieces)} pieces, {area:.1f} m2 over two layers, plus 10% cutting waste. Cut square: tight to the web on the closed side, tight to the lips on the open side; notch layer 1 round each cleat. Two layers leave about {Z_P - Z_ST - 2 * SLAB['T']:.0f} of still air under the pans. Never proud of the purlin tops"),
             ("N2", "Soft stone-wool roll, unfaced, 50 mm, about 40 kg/m3", f"{math.ceil(soft_m * 0.44 * 1.1)} m2", f"Fill inside every purlin and noggin: {soft_m:.0f} m of C, cut 220 wide, folded double, cut round the nuts and stiffeners"),
             ("N3", "Glass-fibre gasket tape 50 x 3, rated 550 C or more", f"{math.ceil(gsk_m * 1.1 / 5) * 5} m", f"Under every wall panel, inside the track: {gsk_m:.1f} m")]
    # fixings
    m16 = n("cb") + n("ecb") + n("pb") + n("pbw")
    FIX = [("F1", "M16 x 35 bolt, galv (grade 4.6 or 8.8), normal nut", m16, f"Cleats to the cross purlins ({n('cb')}), top purlins to their cleats ({n('pb') + n('pbw')}), edge brackets ({n('ecb')}). All done up tight"),
           ("F1a", "M16 flat washer 34 OD x 3", 2 * m16 - n("slv"), "Under every head and nut, except under the heads of the sliding bolts"),
           ("F1w", "M16 oversize washer 50 OD x 3", n("slv"), "Under the head of each sliding bolt, on the sleeve: spans the 28 slot"),
           ("F1t", f"Sleeve {SLEEVE_X['od']} OD x 3.2 wall (DN20 CHS), {SLEEVE_X['L']} long, ends square and deburred", n("slv"), "In the slot of each sliding cleat, standing on the purlin web"),
           ("F3a", "12-24 x 25 wafer-head self-drilling screw, #5 point", n("cs") + n("nso") + n("nps"), f"Chequer plate ({n('cs')}), cleat screws driven from outside ({n('nso')}), apron front noggin to C1 ({n('nps')})"),
           ("F3b", "10g-16 x 16 wafer-head self-drilling screw, #3 point", n("ss") + n("tsf"), f"Strips to the cross purlins ({n('ss')}), wall track to the floor ({n('tsf')}); stacks 3.7"),
           ("F3c", "12-24 x 25 hex self-drilling screw, #5 point", n("ns") + n("eps"), f"Noggin cleats (2 per leg, 32 from the heel) and door-post stiffeners (3 each), {n('ns')}; edge purlins down to the base edge purlins at 600, {n('eps')}"),
           ("F3e", "12-24 x 32 hex self-drilling screw, #5 point", n("ns3"), "Back-to-back cleats: through cleat, purlin web and cleat, from one side"),
           ("F3f", "10g-16 x 16 hex self-drilling screw", n("tsl"), "Wall track legs into the panels, edge flashings to the purlin lips, rear flashing to the rear closer web"),
           ("F5", "M10 x 40 bolt 8.8 + 30 OD x 3 washer + 24 OD x 6 spacer + M10 steel rivnut (knurled, open end)", n("rn") + n("rns") + n("rnc"), f"Rail base plates, {BASE_BOLT_Y} off the rail line on the flange side (A8b: the last at x = {th(STOP['x'] - 30)}, clear of the end stop); high-temperature threadlocker (230 C or more), about 25 Nm"),
           ("F5s", "Sleeve 16 OD x 11 ID x 11 long (steel tube)", n("rns"), "In the 17 x 30 slots of the hot base plates, standing on the spacer"),
           ("F7", "Steel pack 75 x 75 (plates 1, 2, 5, 10 mm)", n("shim"), "Under each cross purlin at every top purlin line inside the edges, and under the base edge purlins at every cross purlin. At most 3 plates per pack. Plate quantities from the phase 1 slab survey, plus 15 %"),
           ("F8", "High-temp silicone, 260 C+", "4 tubes", "Only where nothing moves: front track to the front panels, side flashing laps. Never inside the oven or between the pans and the walls")]
    ORDER = [("C220 x 70 x 2.5 off your 400 x 2.5 coil (cross purlins, base edge purlins, top purlins, noggins and a 6 m spare), m", round(coil_m)),
             ("  that is about this much coil, kg (7.85 kg/m)", round(coil_m * 7.85)),
             ("75 x 75 x 6 angle x 6 m (fixed cleats and edge brackets)", nb["A2"]), ("125 x 75 x 6 angle x 6 m (sliding cleats)", nb["A3"]),
             (f"26.9 x 3.2 CHS (DN20), one 1.5 m length (sleeves, {n('slv')} x 6.5 plus cuts)", 1),
             ("50 x 50 x 3 angle x 6 m (noggin cleats and stiffeners)", nb["A7"]), (f"{BASE_W} x {BASE_T} flat x 6 m", nb["A8"]), ("50 x 50 x 6 angle x 6 m", nb["A9"]),
             (f"{RUNNER['w']} x {RUNNER['t']} flat x 6 m (runners)", nb["A13"] + 1),
             (f"{STOP['leg']} x {STOP['leg']} x {STOP['t']} angle x 0.6 m", 1),
             ("Pack plates 75 x 75, 1, 2, 5 and 10 mm", "from the slab survey"),
             ("1.2 galv sheet 1250 x 3000 (strips)", strip_sheets),
             ("3.0 galv sheet 1250 x 3000 (pans)", pan_nest["1250 x 3000"]), ("or 3.0 galv sheet 1500 x 3000 (pans)", pan_nest["1500 x 3000"]),
             ("6 mm chequer plate 1200 x 2400", 1), (f"Rockwool slab {SLAB['L']} x {SLAB['W']} x {SLAB['T']}", slabs), ("Soft stone-wool roll 50 mm, m2", math.ceil(soft_m * 0.44 * 1.1)),
             ("Wall base track S12, 1.2 galv U, folded in 6 m lengths", math.ceil(trk_total / 5800) + 1),
             ("Side flashing S10, 0.55 galv, folded 6 m lengths", n("fls")), ("Apron flashing S10a, 0.55 galv, folded 0.5 m lengths", n("fla")),
             ("Rear flashing S11, 0.55 galv, folded 4.5 m length", n("flr")),
             ("Glass-fibre gasket tape 50 x 3, m", math.ceil(gsk_m * 1.1 / 5) * 5)]
    LISTQ = {k: n(k) for k in ("cp", "bep", "ecl", "ecb", "xcf", "xcs", "lp", "wp", "ep", "eps", "nog", "ncl", "stf", "bpc", "vrc", "stop", "strip", "pan", "pann",
                               "chq", "cb", "pb", "pbw", "slv", "ss", "cs", "ns", "ns3", "nso", "nps", "rn", "rns", "rnc", "shim",
                               "run", "runc", "trk", "tsf", "tsl", "fls", "fla", "flr")}
    LISTQ.update(bp=sum(hot.values()), vr=sum(vr.values()))
    ORDERD = dict(ORDER)
    return dict(CUT=CUT, SHEET=SHEET, INSUL=INSUL, FIX=FIX, ORDER=ORDER, ORDERD=ORDERD, LISTQ=LISTQ, slabs=slabs, area=area, pan_nest=pan_nest, bars=nb,
                strip_sheets=strip_sheets, coil_m=coil_m)


# ---------------------------------------------------------------- hold points: one wording for the plans, the manual and the page
REV_G_PAN = 332.2                    # rev G top of pans: tells RDM how much higher the floor is now


def _sp(v):
    """12000 -> '12 000', -1200 -> '−1 200' (spaced thousands, real minus)."""
    s = f"{v:,.0f}" if abs(v - round(v)) < 1e-9 else f"{v:,.1f}"
    return s.replace(",", " ").replace("-", "−")


def holds(db=None):
    """The hold points as (number, when, text). Each document formats them its own way; every number comes from the model."""
    db = db or build()
    cnt = {T["key"]: T["count"] for T in db.types}
    rail = " and ".join(f"±{_sp(y)}" for y in sorted({abs(v) for v in VR}))
    wall = _sp(max(abs(l[0]) for l in LONG if l[4] == "wall"))
    post = (min(STIFF["y"]) - STIFF["leg"], max(STIFF["y"]) + STIFF["leg"])
    f3f = sum(1 for p in db.parts if p["l"].startswith("Front track leg screw"))
    stop_top = Z_PLT + STOP["leg"]
    fixed = " and ".join(f"C{k + 1}" for k in FIXED_CPS)
    plates = ", ".join(f"{v:g}" for v in PACK_PLATES[:-1]) + f" and {PACK_PLATES[-1]:g}"
    return [
        (1, "before anything is rolled and punched",
         f"Your rack wheel gauge and wheel loads, the wheel OD and groove-root diameter, the rack mass and push speed, and RDM's side wall line. "
         f"The punched holes fix the rail purlin webs at y = {rail} and the wall purlin webs at ±{wall}, under the outside face of RDM's side walls "
         f"(|y| {_sp(WALL['side'][0])} to {_sp(WALL['side'][1])}), so settle these before you punch. My rough checks allow about 1 t per wheel. "
         f"The wheel size sets the end stops: the stop top ({stop_top:.0f}) must stand at least 10 above the wheel axle."),
        (2, "RDM doors and walls, before phase 5",
         f"Each door post must be centred {_sp(post[0])} to {_sp(post[1])} out from the oven centreline, over a stiffener. We need the door weight and RDM's "
         f"door bottom seal or sill. Did RDM supply their own floor channel? It would replace our track S12. Is it OK to screw the track legs into their panel "
         f"skins? Check the front and rear wall positions. The front wall is the oven's fixed point: can the front panels take about 5 to 8 kN along the oven "
         f"through the {f3f} track-leg screws (F3f), or will RDM give the front wall its own restraint? Tell RDM the floor is about "
         f"{round(Z_PAN - REV_G_PAN)} higher than the last drawings: rail tops about {Z_V:.0f} above the packs."),
        (3, "RDM, before the first heat-up",
         "Is the oven rated for 180 °C? RDM's drawing says 30–80 °C, so confirm the seals, fans and controls. And its fume exhaust: ask for the bleed rate and "
         "whether it can be throttled. At full flow the 70 kW heater may not reach 180 °C."),
        (4, "when ordering",
         f"Gasket rated 550 °C or more. Base-plate threadlocker rated 230 °C or more. M16 × {BOLT_L} galv bolts, grade 4.6 or 8.8, with normal nuts. "
         f"F3c 12-24 × {NS_L} hex with a #5 point. Rockwool slab thickness tolerance −1/+3 (EN 13162 T5) or tighter. Pack plates of {plates} by thickness "
         "from the slab survey, plus 15 %."),
        (5, "engineer, before you roll the purlins and before loading racks",
         f"This is a concept design with rough hand checks, good to about 1 t per wheel. Have it signed off with your real rack loads. The engineer checks: "
         f"the {PT:g} webs and flanges where each top purlin sits straight on a cross purlin over its pack, with no plate between them; that the floor, which "
         f"is not anchored, stays put by friction on its packs under rack pushes and end-stop knocks; the fixed point: friction 0.3 × (dead load + all wheel "
         f"loads on one rail purlin) against the M16s in the {cnt['xcf']} fixed cleats at {fixed}, bearing on the {PT:g} webs, plus the apron noggin's screws "
         "into C1; and the end stops, at a design force of at least 10 kN per stop at axle height."),
    ]


if __name__ == "__main__":
    db = build()
    print("parts", len(db.parts), "types", len(db.types))
    for T in db.types:
        print(f'{T["key"]:7} {str(T["mk"]):6} {T["count"]:5}  {T["len"]/1000:8.1f} m  {T["n"]}')
    cl = clashes(db)
    print("clash groups", len(cl))
    for k, v in sorted(cl.items(), key=lambda kv: -len(kv[1])):
        print(k, len(v), v[0])
