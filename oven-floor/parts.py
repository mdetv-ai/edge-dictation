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
    "filler": dict(token="--warn", fallback="#d99a00", rough=.5, edges=True),
    "weld":  dict(token="--ink", fallback="#1c2731", rough=.8, edges=False),
    "chq":   dict(token="--steel2", fallback="#b7c1c8", metal=.35, rough=.6, edges=True),
    "oven":  dict(token="--galv", fallback="#d8dee2", transparent=True, opacity=.22),
    "outer": dict(token="--wool", fallback="#e2c46b", transparent=True, opacity=.18),
    "rack":  dict(token="--ink", fallback="#1c2731", rough=.6, edges=False),
}
PHASES = ["Base frame on packs", "Bolt the crossing cleats on", "Top purlins on", "Strips, then bolt the top purlins down",
          "Noggins", "Insulate", "Floor pans and lane rails", "Apron, rail joint and roll test",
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


# the transfer car's rules (its pack, rev D, is the master copy)
GAP_RULE = "No rack rolls in the door lane until the car is right across, its fillers are down and the V rail is one straight line."
CAR_ORDER = ["Car in the door lane against its lugs, ramp flaps down, booth's lifting rails down, the two racks joined by the rack bar.",
             "Rope on, with the racks still back in the booth.",
             "First load in: wind it up the ramp on to the car, then push it to the car's end stops with the bar.",
             "Rope off and out of the way.",
             "Ramp flaps up and latched. Push the car 1 400 across, slowly, and stop it by hand just before its stops. The fillers drop in.",
             "Look along the V rail from the door with a torch: one straight line.",
             "Second load in, on the oven's own rails, at a slow walk.",
             "Rope and bar out, doors shut, cure.",
             "Second load out.",
             "Car back to the door lane, slowly. The fillers come with it. Ramp flaps down.",
             "First load out: rope on, slack taken up, then let it down on the winch."]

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
SLEEVE_FLOAT = round(Z_P + RIVNUT_HEAD + SLEEVE["L"] - Z_PLT, 2)   # base-plate sleeve stands this far above the plate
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
    e = p1 - 50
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


def wool_bays():
    """The slab bays between the top purlins (web or lips to web or lips), and the runs along each bay between noggin rows."""
    dirs = [l[1] for l in LONG]
    rows = sorted([(xw, fd, i0, i1) for (xw, fd, i0, i1, nm) in NOG if xw >= XT], key=lambda r: r[0])
    out = []
    for j in range(len(LONG) - 1):
        ya = WEBS[j] + (PB if dirs[j] > 0 else 0)
        yb = WEBS[j + 1] - (PB if dirs[j + 1] < 0 else 0)
        cuts = sorted(tuple(sorted((xw, xw + fd * PB))) for xw, fd, i0, i1 in rows if i0 <= j < i1)
        segs, cur = [], XT
        for a, b in cuts:
            if a > cur + 1:
                segs.append((cur, a))
            cur = max(cur, b)
        if X1 > cur + 1:
            segs.append((cur, X1))
        out.append((j, ya, yb, segs))
    return out


def wool_lanes(Wd):
    """How a bay Wd wide is filled: (widths across, piece length along the floor).  Up to 600: one slab width, slabs lengthwise.
    A little over 600: slabs cut across (pieces Wd x 600), never a thin sliver.  Wider: a 600 slab and a strip."""
    if Wd <= SLAB["W"]:
        return [Wd], SLAB["L"]
    if Wd < SLAB["W"] + 100:
        return [Wd], SLAB["W"]
    return [SLAB["W"], Wd - SLAB["W"]], SLAB["L"]


def slab_count():
    """Slabs per layer from a lane-by-lane cutting plan: 600 lanes use a slab per 1 200, cut-across bays a slab per 600 (their
    offcuts feed the narrow lanes), narrow lanes share 600 wide slab lanes, first fit by width; plus 2.5 slabs a layer for end trims."""
    full = across = 0.0
    narrow, chans, Lmax = [], [], 0.0
    for j, ya, yb, segs in wool_bays():
        Wd, L = yb - ya, sum(b - a for a, b in segs)
        Lmax = max(Lmax, L)
        widths, step = wool_lanes(Wd)
        if step == SLAB["W"]:
            across += L
            chans.append(SLAB["L"] - Wd)
        else:
            for w in widths:
                if w >= SLAB["W"] - 1e-6:
                    full += L
                else:
                    narrow.append(w)
    new = 0
    for w in sorted(narrow, reverse=True):
        for i, c in enumerate(chans):
            if c >= w:
                chans[i] -= w
                break
        else:
            chans.append(SLAB["W"] - w)
            new += 1
    per = full / SLAB["L"] + across / SLAB["W"] + new * Lmax / SLAB["L"]
    return math.ceil(per + 2.5)


EPS_X = [XT + 50 + 600 * i for i in range(int((X1 - XT - 100) // 600) + 1)]   # edge purlin screws, every 600 from 50 in at the front
TRK_I0, TRK_I1 = WALL["side"][0] - 1, WALL["side"][1] + 1      # track inside faces, side walls (1 899 / 1 951)
TRK_O0, TRK_O1 = TRK_I0 - TRACK["t"], TRK_I1 + TRACK["t"]      # outside faces (1 897.8 / 1 952.2)
FL_OFF = WAFER[1]                                              # rear flashing stands off the closer by the wafer heads
X_FIX = CPX[FIXED_CPS[-1]] - CP_DIR[FIXED_CPS[-1]] * CL["g"]    # the C2 fixed bolts: the purlins grow toward the rear from here
GROW_C20 = ALPHA * (T_RUN - T_SET) * (CPX[19] - CP_DIR[19] * CL_SLIDE["cold"] - X_FIX)   # about 22 at the C20 bolt
GROW_END = ALPHA * (T_RUN - T_SET) * (X1 - X_FIX)                                     # about 23 at the rear end


LANE_TYPES = {"pan", "pann", "bp", "run", "vr", "weld", "rn", "rns", "pslot", "fr", "fch", "frb", "xr", "xrs", "stop", "stb",
              "bpc", "runc", "vrc", "rnc", "frc", "fchc", "frbc", "chq", "cs"}          # everything that sits on one side or the other


def to_side(db):
    """The rail layer is worked out in lane measurements (y to the right, looking in, as the booth and car packs count it).
    This turns it over the centreline into the model's own y, which grows to the left looking in."""
    for p in db.parts:
        if db.types[p["t"]]["key"] not in LANE_TYPES:
            continue
        for b in p["b"]:
            b[2], b[3] = -b[3], -b[2]
        for c in p["c"]:
            c[2] = -c[2]
        for pr in p["p"]:
            pr["poly"] = [(-y, z) for y, z in reversed(pr["poly"])]


def build():
    V_LINE, F_LINE, PANS, XR, CHQ = V_LANE, F_LANE, PANS_LANE, XR_LANE, CHQ_LANE     # lane measurements: see to_side()
    db = DB()
    # ------------------------------------------------------------ context
    db.T("slab", None, "Concrete slab", "Existing floor. Shown 6 mm below the steel for the steel packs.", 0, "slab")
    db.add("slab", "", boxes=[bx(-1600, 12100, -3000, 3000, -160, -SHIM)])

    # ------------------------------------------------------------ phase 1: base frame (cross purlins + base edge purlins) on packs, edge brackets
    hy = sorted(cross_hole_y(w, d) for w, d, *_ in LONG)
    db.T("cp", "A1", f"Cross purlin C220 × 70 × 20 × 2.5, {th(2 * CP_HALF)} long",
         f"Rolled from the 400 coil and punched: hole pairs (18, 43 in from top and bottom) at y = {', '.join('±' + th(h) for h in hy if h > 0)} "
         f"({', '.join(th(h + CP_HALF) for h in hy)} from one end). All 21 the same. C1 to C20 open toward the door; C21 turned round, flush with the rear end. "
         "Ends stop 2 short of the base edge purlin webs. Sits on steel packs at every top purlin line.", 1, "pfc")
    db.T("bep", "A14", f"Base edge purlin C220 × 70 × 20 × 2.5, {th(X1 - X0)}",
         f"One down each outer edge of the base frame, web at y = ±{th(BEP_W)}, open side out, flange tips flush with the platform edge. "
         "The cross purlin ends butt up to its web; a full-height edge bracket at every cross purlin bolts the two together. It sits on the outer pack at each cross purlin "
         "and the top edge purlin sits straight on it.", 1, "pfc")
    db.T("ecl", "A15", f"Edge bracket 75 × 75, 3 mm folded, {EDGE_CL['L']} tall",
         f"In the corner between a cross purlin web and the base edge purlin web, on their outer faces, the full height of the purlins ({EDGE_CL['z0']} clear top and bottom). "
         f"Two round 18 holes in each leg, {EDGE_CL['g']} from the heel, {HOLE_IN - EDGE_CL['z0']} and {PD - HOLE_IN - EDGE_CL['z0']} up: through both punched holes of each purlin.", 1, "cleat")
    db.T("ecb", "F1", "M16 × 35 bolt, galv, 2 washers, nut (edge bracket)",
         "Two through the bracket and the cross purlin web (nuts inside the C), two through the bracket and the base edge purlin web "
         "(nuts on its open side, outside the platform). Tight: the base frame stays cold.", 1, "bolt")
    db.T("shim", "F7", "Steel pack 75 × 75",
         "Under each cross purlin at every top purlin line inside the edges (6 per cross purlin), centred on the point where the two webs cross: chalk both web lines on the slab and set the pack on the cross, half of it showing past the cross purlin web. Under the base edge purlin at every cross purlin "
         "(2 more), centred on the cross purlin's web line and flush with the platform edge. Permanent: at most 6 plates of 1.2, 2.5 and 3, thickest on top. No grout.", 1, "shim")
    for we, de in BEP:
        db.add("bep", f"Base edge purlin at y = {th(we)}", boxes=c_section(we, de, X0, X1, 0, PT), length=X1 - X0)
    for k, (xw, d) in enumerate(zip(CPX, CP_DIR)):
        name = f"C{k + 1}"
        db.add("cp", f"{name}, web at x = {th(xw)}", boxes=c_section_y(xw, d, -CP_HALF, CP_HALF, 0, PT), length=2 * CP_HALF)
        xf = xw + d * PB / 2
        for w, dd, xa, xe, role, t in LONG:
            # every pack centred on the cross purlin's web, so it stands 36 in from the pack's front and back edges; crossing packs
            # also centred on the top purlin's web; the base edge purlin packs sit under its flange, flush with the platform edge
            yc = w + dd * (PB - 37.5) if role == "edge" else w + dd * PT / 2
            xp = xw + d * PT / 2
            db.add("shim", (f"Pack under the base edge purlin at {name}, y = {th(yc)}" if role == "edge" else f"Pack under {name} at y = {th(yc)}"),
                   boxes=[bx(xp - 37.5, xp + 37.5, yc - 37.5, yc + 37.5, -SHIM, 0)])
        e, sx = EDGE_CL, -d
        for we, de in BEP:
            side = "right" if we < 0 else "left"
            db.add("ecl", f"Edge bracket, {name}, {side}",
                   boxes=[bx(xw, xw + sx * e["t"], we - de * e["a"], we, e["z0"], e["z0"] + e["L"]),
                          bx(xw, xw + sx * e["a"], we - de * e["t"], we, e["z0"], e["z0"] + e["L"])])
            for zh in e["zh"]:
                db.add("ecb", f"Edge bracket to {name}, {side}, {zh} up", cyls=bolt_stack("x", (xw + sx * e["t"], cross_hole_y(we, de), zh), -sx, BOLT_L, e["t"] + PT, M16),
                       through=["cp", "ecl"])
                db.add("ecb", f"Edge bracket to the base edge purlin at {name}, {side}, {zh} up",
                       cyls=bolt_stack("y", (xw + sx * e["g"], we - de * e["t"], zh), de, BOLT_L, e["t"] + PT, M16), through=["bep", "ecl"])

    # ------------------------------------------------------------ phase 2: crossing cleats bolted to the cross purlins
    db.T("xcf", "A2", "Crossing cleat, fixed: 75 × 75, 3 mm folded, 160 long",
         f"At C1 and C2, the fixed point. Leg A on the cross purlin web, cut away above 73 so the strips pass over it; leg B on the top purlin web. Round 18 holes {CL['g']} from the heel: leg A {Z_HA - CL['z0']:.0f} up, leg B {Z_HB - CL['z0']:.0f} up. Handed: make half of them the mirror image of the rest.", 2, "cleat")
    db.T("xcs", "A3", "Crossing cleat, sliding: 125 × 75, 3 mm folded, 160 long",
         f"At C3 to C20. The 75 leg (A) on the cross purlin web, cut away above 73, round 18 hole {CL['g']} from the heel, {Z_HA - CL['z0']:.0f} up. The 125 leg (B) on the top purlin web: {CL_SLIDE['slot_w']} slot along it, {Z_HB - CL['z0']:.0f} up, bolt centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel. Handed: make half of them the mirror image of the rest.", 2, "cleat")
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
    # bearing stiffeners inside C1, one under each rail purlin web: the rail purlins' cut ends bear on C1
    db.T("bsc", "A18", f"Bearing stiffener 25 × 25, 3 mm folded, {BEAR['L']:.0f} long (in C1)",
         "Inside C1, one under each rail purlin web: the standing leg in line with the cleat's leg B face (the rail purlin web line), the flat leg on C1's web, "
         "running away from the cleat. Cut to the clear height measured inside the first rolled pieces, heel sniped 8 × 8 both ends; turned upright inside the C "
         "through its open side and tapped tight. 3 screws through C1's web from behind.", 2, "cleat")
    db.T("bscs", "F3c", "12-24 × 25 hex self-drilling screw, #5 point (bearing stiffener in C1)",
         f"Three per stiffener, from behind C1 (the C1 to C2 bay) through C1's web into the stiffener's flat leg, {' / '.join(str(z) for z in BEAR['zc'])} up.", 2, "screw")
    xw1, dk1 = CPX[0], CP_DIR[0]
    for li, (w, dd, xa, xe, role, t) in enumerate(LONG):
        if role != "rail":
            continue
        yc = w + dd * PT / 2                    # middle of the rail purlin web
        xi = xw1 + dk1 * PT                     # inside face of C1's web
        legS = bx(xi, xi + dk1 * BEAR["leg"], yc - BEAR["t"] / 2, yc + BEAR["t"] / 2, PT, PD - PT)
        legW = bx(xi, xi + dk1 * BEAR["t"], yc - dd * BEAR["t"] / 2, yc + dd * (BEAR["leg"] - BEAR["t"] / 2), PT, PD - PT)
        db.add("bsc", f"Bearing stiffener in C1 under L{li + 1}", boxes=[legS, legW], meta=dict(li=li))
        for zz in BEAR["zc"]:
            db.add("bscs", f"Bearing stiffener screw, C1 under L{li + 1}", cyls=screw("x", (xw1, yc + dd * 13, zz), dk1, NS_L, *HEX12, hexhead=True),
                   through=["cp", "bsc"])

    # ------------------------------------------------------------ phase 3: top purlins straight on the cross purlins, cleat bolts, sleeves, edge purlin screws
    db.T("lp", "A4", "Rail purlin C220 × 70 × 20 × 2.5, 12 000",
         "Web 12 toward the middle of the floor from the rail line, punched at every crossing. Sits straight on the cross purlins with its web against leg B of every cleat, no bolts and no clamps until the strips are down (a bolt head would stop a strip going in); then bolted, the bolt pulling the web onto leg B. The rail line sits 12 in from the web's outer face, on the flat of the flange, so the wheel load goes down close beside the web onto the cross purlin.", 3, "purl")
    db.T("wp", "A5", "Wall purlin C220 × 70 × 20 × 2.5, 11 500", "Web under the outside face of the side wall, punched at every crossing. Sits straight on the cross purlins against leg B and is bolted after the strips, like the rail purlins; the wall base track sits on its top flange.", 3, "purl")
    db.T("ep", "A16", "Edge purlin C220 × 70 × 20 × 2.5, 11 500, no holes",
         "Turned with the open side out, flange tips flush with the platform edge, sitting straight on the base edge purlin, web over web. No cleats: screwed down to it every 600. The edge flashing covers the open sides of both.", 3, "purl")
    db.T("pb", "F1", "M16 × 35 bolt to the cleat (rail purlins)",
         "Fitted after the strips are down: the heads overhang the strip edges. C1 and C2: round holes, 2 washers 34 OD, tight. C3 to C20: 50 OD washer under the head, sleeve through the cleat's slot, 34 OD washer and nut inside the C, tight: the sleeve lets the cleat slide.", 4, "bolt")
    db.T("pbw", "F1", "M16 × 35 bolt to the cleat (wall purlins)", "As the rail purlins, after the strips; their first crossing is C2 (fixed).", 4, "bolt")
    db.T("fxs", "F3c", "12-24 × 25 hex self-drilling screw, #5 point (fixed crossings)",
         f"At the {sum(1 for p in db.parts if p['t'] == db.tix['xcf'])} fixed crossings ({' and '.join(f'C{k + 1}' for k in FIXED_CPS)}) only: two down through the top purlin's bottom flange into the cross purlin's top flange, 15 from the cross purlin web, "
         "25 and 50 from the top purlin web. With the fixed bolts, after the strips; right-angle drill from the open side.", 4, "screw")
    db.T("slv", "F1t", f"Sleeve 26.9 OD × 3.2 wall (DN20 CHS), {SLEEVE_X['L']:g} long",
         f"In the sliding cleat's slot, standing on the purlin web: {SLEEVE_X['L'] - CL['t']:g} longer than the cleat leg is thick, so the bolt clamps the sleeve and the cleat slides between web and washer, even with paint on both. Saw square, deburr. With the nut tight a 0.3 feeler must pass between the cleat and the 50 OD washer.", 4, "wash")
    db.T("cslot", None, f"{CL_SLIDE['slot_w']} slot in the sliding cleat",
         f"Bolt centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel. At 10 to 25 °C the bolt sits {CL_SLIDE['cold'] - CL_SLIDE['c0']} from the heel end; it moves away from the heel as the purlin grows, up to about {GROW_C20:.0f} at C20.", 2, "hole")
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
                for off in (25, 50):
                    db.add("fxs", f"L{li + 1} screwed down to C{k + 1} (fixed crossing), {off} from its web",
                           cyls=screw("z", (xw + dk * 15, w + d * off, Z_S + t), -1, NS_L, *HEX12, hexhead=True), through=["lp", "wp", "cp"])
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
    # bearing stiffeners inside the front end of each rail purlin, over C1's web
    db.T("bsl", "A18", f"Bearing stiffener 25 × 25, 3 mm folded, {BEAR['L']:.0f} long (in a rail purlin)",
         "Inside the front end of each rail purlin, over C1's web: the standing leg's back face 75 from the purlin's front end, the flat leg on the purlin web "
         "running back toward C2. Cut to the clear height measured inside the first rolled pieces, heel sniped 8 × 8 both ends; slid in from the front end on the bench "
         "and tapped tight. 3 screws from outside through the purlin web, above the fixed cleat.", 3, "cleat")
    db.T("bsls", "F3c", "12-24 × 25 hex self-drilling screw, #5 point (bearing stiffener in a rail purlin)",
         f"Three per stiffener, from outside through the rail purlin web into the stiffener's flat leg, 11 behind C1's web, {' / '.join(str(z - Z_S) for z in BEAR['zs'])} up from the purlin's underside.", 3, "screw")
    xw1, dk1 = CPX[0], CP_DIR[0]
    for li, (w, d, xa, xe, role, t) in enumerate(LONG):
        if role != "rail":
            continue
        yi = w + d * t                          # inside face of the purlin web
        xs = xw1 + dk1 * BEAR["t"]              # standing leg: over C1's web, back face flush with C1's back face
        legS = bx(xs, xw1, yi, yi + d * BEAR["leg"], Z_S + t, Z_P - t)
        legW = bx(xs, xs - dk1 * BEAR["leg"], yi, yi + d * BEAR["t"], Z_S + t, Z_P - t)
        db.add("bsl", f"Bearing stiffener in L{li + 1} over C1", boxes=[legS, legW], meta=dict(li=li))
        for zz in BEAR["zs"]:
            db.add("bsls", f"Bearing stiffener screw, L{li + 1} over C1", cyls=screw("y", (xw1 - dk1 * 11, w, zz), d, NS_L, *HEX12, hexhead=True),
                   through=["lp", "bsl"])
    # ------------------------------------------------------------ phase 4: 1.2 strips in the bays between the top purlins
    db.T("strip", "S1", "1.2 mm galv strip, cut from 1 250 × 3 000 sheets",
         f"Laid on the cross purlins in the bays between the top purlins, after the purlins: {STRIP_GAP} clear of a purlin's lips and of the crossing cleats on a web side. "
         f"No holes, no notches. From {STRIP_GAP} behind the front closer (x = {th(STRIP_X0)}) to the rear end; end joints on the middle of the {', '.join(f'C{k + 1}' for k in STRIP_JOINT_CPS[:-1])} and C{STRIP_JOINT_CPS[-1] + 1} flanges. "
         f"The noggins under the front wall, the cross rails and the rear wall push it down {SHEET_T:g} where they cross it; the rear closer sits on it over C{len(CPX)}. "
         f"It carries the insulation and, on C{FIXED_CPS[-1] + 1}, holds C{FIXED_CPS[-1] + 1} back as the floor heats up (strips can only pull): screws 150 apart or closer there.", 4, "sheet", unit="strip")
    db.T("ss", "F3b", "10g-16 × 16 wafer-head self-drilling screw (strip to cross purlin)",
         f"Strips to the cross purlin top flanges, at most 300 apart across each strip (150 on C{FIXED_CPS[-1] + 1}), clear of the noggins. A row 16 each side of every end joint.", 4, "screw")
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

        def spread(pitch):
            if b - a < 150:
                return [(a + b) / 2]
            n = math.ceil((b - a) / pitch - 1e-9)
            return [a + (b - a) * i / n for i in range(n + 1)]
        for k, (xw, d) in enumerate(zip(CPX, CP_DIR)):
            ys = spread(150 if k == FIXED_CPS[-1] else 300)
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
    db.T("nog", "A6", "Noggin C220 × 70 × 20 × 2.5",
         "Between purlin webs, web to web less 6. Coped where it meets the open side of a purlin. Tops flush with the purlins, except the rear closer: it sits on the strips over C21, 1.2 higher.", 5, "nog")
    db.T("ncl", "A7", "Noggin cleat 50 × 50, 3 mm folded, 150 long",
         "One each end, except the edge-purlin ends of the two short rear-closer pieces. One screw line on each leg, 32 from the heel.", 5, "cleat")
    db.T("ns", "F3c", "12-24 × 25 hex self-drilling screw, #5 point",
         "Noggin cleats: 2 into the noggin web, 2 into the purlin web, 32 from the heel. Door-post stiffeners: 3 each.", 5, "screw")
    db.T("ns3", "F3e", "12-24 × 32 hex self-drilling screw, #5 point",
         "Where two cleats sit back to back on one purlin web: 2 screws through cleat, web and cleat, driven from one side only.", 5, "screw")
    db.T("nso", "F3a", "12-24 × 25 wafer-head self-drilling screw, driven from outside",
         "Where the noggin web is an outside face of the platform (apron front, front closer beside the apron, rear closer): driven from outside through the web into the cleat, so no drill points stick out.", 5, "screw")
    db.T("nps", "F3a", "12-24 × 25 wafer-head self-drilling screw, #5 point (apron noggin to C1)",
         "Apron front noggin to C1 (the x = −700 row only): through the noggin bottom flange into the C1 flange.", 5, "screw")
    db.T("stf", "A12", f"Door-post stiffener 50 × 50, 3 mm folded, about {STIFF['L']:.0f} long",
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
        out_n = xw in (X0, X1) or (xw == XT and min(abs(g["wa"]), abs(g["wb"])) >= 1188 - 1)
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
                    wide = "a" if WEBS[web + 1] - WEBS[web] > WEBS[web] - WEBS[web - 1] else "b"     # driven from the wider bay
                    if side == wide:
                        db.add("ns3", f"Through screw, back-to-back cleats on L{web + 1}, {nm}", cyls=screw("y", (xg, yface + sgn * nc["t"], zc0 + zz), -sgn, 32, *HEX12, hexhead=True),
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
    db.T("wool1", "N1", f"Rockwool slab {SLAB['T']} mm, layer 1", "Cut square to fit between purlins: tight to the web on the closed side, tight to the lips on the open side. Notched round each crossing cleat.", 6, "wool", unit="piece")
    db.T("wool2", "N1b", f"Rockwool slab {SLAB2['T']} mm, layer 2", f"Joints staggered 600 from layer 1. The floor pans lie on it, so it finishes flush with the purlin tops: it starts about {Z_W0 + SLAB['T'] + SLAB2['T'] - Z_P:.0f} proud; rasp it flush with a board run along the purlins (0 to 2 below is fine, never proud). No {SLAB2['T']} slabs? Lay two of {SLAB['T']} and a third layer of 25, and rasp that flush.", 6, "wool", unit="piece")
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
    for j, ya, yb, segs in wool_bays():
        across, step = wool_lanes(yb - ya)
        for layer in (1, 2):
            z0, z1 = (Z_W0, Z_W0 + SLAB["T"]) if layer == 1 else (Z_W0 + SLAB["T"], Z_W1)
            acr = across if layer == 1 else list(reversed(across))
            for xa, xe in segs:
                xs = [xa]
                x = xa + (step if layer == 1 else step / 2)
                while x < xe - 1:
                    xs.append(x)
                    x += step
                xs.append(xe)
                y = ya
                for wy in acr:
                    for a, b in zip(xs[:-1], xs[1:]):
                        db.add("wool1" if layer == 1 else "wool2", f"Layer {layer}, gap {j + 1}: {b - a:.0f} × {wy:.0f}",
                               boxes=[bx(a + 0.5, b - 0.5, y + 0.5, y + wy - 0.5, z0 + 0.2, z1 - 0.2)])
                    y += wy

    # ------------------------------------------------------------ phase 7: pans, lane rails, cross rails, fillers, stops
    tongue = PAN_NOTCH["y"] - PANS[-1][0]
    st = STOP
    db.T("pan", "S3–S7", "3 mm floor pan",
         f"Laid loose. The edges beside the rails and at L5 and L6 lie on the purlin flanges; pans that meet there butt with a {PAN_BUTT} gap. Runs 2 to 4 stop at the cross rails; the two outer runs lap 50, "
         f"door-end piece on top, and turn up 80 at the wall; at each lap the upper piece's last 50 is notched {PAN_LAP_TRIM} in from the upstand. They lie on the wool and touch nothing sideways.", 7, "pan", unit="piece")
    db.T("pann", "S5a", "3 mm outer pan, notched at the front wall",
         f"First piece of each outer run: cut away for x < 60 beyond |y| = 1 490, so the front wall and its track stand on the x = 0 noggin. The tongue runs out through the door opening. Notched flat, before folding. Two sizes: left and right.", 7, "pan", unit="piece")
    db.T("bp", "A8", f"V rail base bar {BASE_W} × {BASE_T} flat",
         f"From {-BASE_Y0} on the web side of the rail line to {BASE_Y0 + BASE_W} on the flange side, on its packer. Middle bolt in a round {FIX_HOLE} hole (fixed); the rest in {HOT_SLOT[1]} × {HOT_SLOT[0]} slots with a sleeve, so the hot bar slides on the purlin.", 7, "plate")
    db.T("run", "A13", f"V rail packer, 2 strips {RUNNER['w']} × 2.5 from your coil",
         f"Two loose strips under each base bar, {RIV_CLR} holes over the rivnut heads. The rail line sits {RAIL_IN} in from the purlin web's outer face, on the flat of the flange.", 7, "plate")
    db.T("vr", "A9", f"V lane rail, {VLEG} × {VLEG} × {VT} angle, apex up",
         f"Square-cut toes: it stands on its inner toe corners, apex {V_H:.1f} above the bar (measure the first one). Stitch welded to the base bar.", 7, "rail")
    db.T("weld", None, "Stitch weld, V rail to base bar", "50 long, filling the groove under both toes and not proud of the leg tips, 200 centres staggered, with one within 10 of every rail end.", 7, "weld")
    db.T("rn", "F5", "M10 × 40 bolt, 30 OD washer, steel rivnut (fixed)", f"Middle bolt of each hot base bar: round {FIX_HOLE} hole, tight. Bolts sit {BASE_BOLT_Y} off the rail line on the flange side.", 7, "bolt")
    db.T("rns", "F5", "M10 × 40 bolt, 30 OD washer, sleeve, steel rivnut (sliding)",
         f"Slotted base bar bolt: the {SLEEVE['L']:g} long sleeve stands on the rivnut head, so the bolt clamps tight while the bar slides under the washer with {SLEEVE_FLOAT:g} to spare. At bolting each sleeve within ±1 of its slot centre.", 7, "bolt")
    db.T("pslot", None, f"{HOT_SLOT[1]} × {HOT_SLOT[0]} slot in the hot base bar", "Along the rail, centred on the bolt at 10 to 25 °C (7 travel each way).", 7, "hole")
    db.T("fr", "A19", f"Flat lane rail, {FRW} × {FRT} flat bar",
         f"Four pieces with 8 gaps. Five M10 countersunk bolts a piece, {F_BOLT_Y} off the rail line: middle one round, four in countersunk slots {F_SLOT[1]} × {F_SLOT[0]}. Bolt heads flush: the racks' wheel flanges pass both sides.", 7, "rail")
    db.T("fch", "A21", f"Flat rail channel, {FPK['w']} × {FPK['h']} folded from 3 mm sheet",
         f"Legs down on the purlin flange under the flat rail, same lengths as the rail, held by the same bolts: round 11 hole in the middle, the rest {F_SLOT[1]} × {F_SLOT[0]} slots.", 7, "plate")
    db.T("frb", "F10", "M10 × 50 countersunk socket screw, steel rivnut (flat rail)",
         "Through the flat rail and its channel into a rivnut. Middle one of each hot piece tight; slotted ones nipped up and backed off a quarter turn. High-temperature threadlocker on all.", 7, "bolt")
    db.T("xr", "A20", f"Cross rail for the transfer car, {XR['w']} × {XR['t']} flat bar, {th(XR['y1'] - XR['y0'])} long",
         "Flat on its row of three noggins, through the gap in the V rail. Eleven M6 countersunk screws: the middle one round, ten in countersunk slots along the rail.", 7, "rail")
    db.T("xrs", "F9", "M6 × 16 countersunk socket screw, countersunk-head steel rivnut (cross rail)", "Eleven a rail, alternately 18 either side of its centre line. Heads flush or just below: the car's fillers slide over them.", 7, "bolt")
    db.T("stop", "A10", f"End stop post, {st['a']} × {st['b']} × {st['t']} angle, {st['z1'] - st['z0']} long",
         f"Stands on end behind each rail, its {st['a']} leg bolted flat to the purlin web's outer face, its {st['b']} leg across the wheel path. Below the pans the {st['b']} leg is cut away. Top {st['z1']}, at least 10 above the wheel axle. No weld.", 5, "plate")
    db.T("stb", "F1", "M16 × 35 bolt, 2 washers, nut (end stop)", "Four a stop, through the angle and the purlin web, nuts inside the C. Fit the posts before the wool.", 5, "bolt")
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
        pcs = xs_p if outer else PAN_X
        for k, (a, b) in enumerate(pcs):
            last = k == len(pcs) - 1 or not outer
            lapx = b if last else b - PAN_LAP
            notch = outer and k == 0
            B = []
            if notch:
                yi = yb if so < 0 else ya                         # inner (tuck) edge
                B.append(bx(PAN_NOTCH["x"], lapx, ya, yb, Z_P, Z_P + PAN_T))
                B.append(bx(a, PAN_NOTCH["x"], yi, so * PAN_NOTCH["y"], Z_P, Z_P + PAN_T))
                xu = PAN_NOTCH["x"]
            elif ri in (2, 3) and k == len(pcs) - 1:                          # cut round the end stop post
                s0, s1, yn = STOP["x"] - 3, STOP["x"] + STOP["a"] + 3, yb - STOP["t"] - 8
                B += [bx(a, s0, ya, yb, Z_P, Z_P + PAN_T), bx(s0, s1, ya, yn, Z_P, Z_P + PAN_T), bx(s1, lapx, ya, yb, Z_P, Z_P + PAN_T)]
                xu = a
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
            db.add("pann" if notch else "pan", f"Run {len(PANS) - ri}, piece {k + 1}: {b - a:.0f} long × {w_:.0f} wide" + (f" + {PAN_UP} upstand" if outer else "") +
                   (", notched at the front wall" if notch else ""), boxes=B,
                   meta=dict(w=round(w_), L=round(b - a), up=outer, notch=notch, hand=("L" if so < 0 else "R") if notch else ""))
    tc = TCOVER
    db.T("tcv", "S9b", f"Threshold cover, 6 mm chequer plate {tc['x1'] - tc['x0']:.0f} × {tc['y1'] - tc['y0']:.0f}",
         f"In front of the wall beside each door, 3 above the apron plates: covers the wool between the front closer and the front track, and takes a foot "
         f"at its corner by the door. Lies on the closer's top flange and the wall purlin's, {-1 - TRACK_F['t'] - tc['x1']:g} clear of the front track. One left, one right.", 7, "chq", unit="piece")
    db.T("tcs", "F3a", "12-24 × 25 wafer-head screw (threshold cover)", f"{len(tc['sy'])} per cover into the front closer's top flange, {len(tc['sa'])} into the wall purlin's.", 7, "screw")
    for so in (-1, 1):
        y0, y1 = sorted((so * tc["y0"], so * tc["y1"]))
        db.add("tcv", f"Threshold cover, {'right' if so < 0 else 'left'} of the doors", boxes=[bx(tc["x0"], tc["x1"], y0, y1, Z_P, Z_P + tc["t"])],
               meta=dict(w=round(tc["y1"] - tc["y0"]), L=round(tc["x1"] - tc["x0"])))
        for yy in tc["sy"]:
            db.add("tcs", "Threshold cover screw", cyls=screw("z", (tc["sx"], so * yy, Z_P + tc["t"]), -1, 25, *WAFER), through=["tcv", "nog"])
        for xx in tc["sa"]:
            db.add("tcs", "Threshold cover screw, wall purlin", cyls=screw("z", (xx, so * tc["ya"], Z_P + tc["t"]), -1, 25, *WAFER), through=["tcv", "wp"])
    db.T("bpc", "A8c", f"Apron V rail base bar {BASE_W} × {BASE_T}, {COLD1 - COLD0}", f"On the apron, on its own packer. Bolted tight through round {FIX_HOLE} holes: the apron hardly grows, so nothing slides here.", 8, "plate")
    db.T("runc", "A13c", f"Apron V rail packer, 2 strips {RUNNER['w']} × 2.5", "As under the oven's base bars.", 8, "plate")
    db.T("vrc", "A9c", f"Apron V lane rail, {COLD1 - COLD0}", "Lined up with the oven's rail across the 15 gap at the door line.", 8, "rail")
    db.T("rnc", "F5", "M10 × 40 bolt, 30 OD washer, steel rivnut (apron)", f"Apron base bar to purlin, round {FIX_HOLE} holes, tight.", 8, "bolt")
    db.T("frc", "A19c", f"Apron flat lane rail, {COLD1 - COLD0}", "As the oven's flat rail; round countersunk holes.", 8, "rail")
    db.T("fchc", "A21c", f"Apron flat rail channel, {COLD1 - COLD0}", "As under the oven's flat rail; round holes.", 8, "plate")
    db.T("frbc", "F10", "M10 × 50 countersunk socket screw, steel rivnut (apron flat rail)", "Three, tight.", 8, "bolt")

    def rivnut(x, y):
        return [("z", x, y, Z_P + RIVNUT_HEAD / 2, 9.5, RIVNUT_HEAD, 18, "rivnut", 0), ("z", x, y, Z_P - 9, 6.5, 18, 18, "rivnut", 0)]

    def vpoly(w):
        return [(w - V_TOE_OUT, Z_V - V_TOE_OUT), (w, Z_V), (w + V_TOE_OUT, Z_V - V_TOE_OUT), (w + V_TOE_IN, Z_PLT), (w, Z_V - VT * math.sqrt(2)), (w - V_TOE_IN, Z_PLT)]
    w, yb = V_LINE, V_LINE + BASE_BOLT_Y
    for (p0, p1, hot) in [(a, b, True) for a, b in V_SEGS] + [(COLD0, COLD1, False)]:
        kb, kv, kr = ("bp", "vr", "run") if hot else ("bpc", "vrc", "runc")
        db.add(kb, f"V rail base bar, x {p0:g} to {p1:g}", boxes=[bx(p0, p1, w + BASE_Y0, w + BASE_Y0 + BASE_W, Z_PLB, Z_PLT)], length=p1 - p0)
        db.add(kr, f"Packer under the V rail base bar, x {p0:g} to {p1:g}", boxes=[bx(p0, p1, w + RUNNER["y0"], w + RUNNER["y0"] + RUNNER["w"], Z_P, Z_PLB)], length=p1 - p0)
        db.add(kv, f"V lane rail, x {p0:g} to {p1:g}", prisms=[dict(x0=p0, x1=p1, poly=vpoly(w))], length=p1 - p0)
        for s in (-1, 1):
            for (sa, sb) in stitch(p0, p1, 50, 200, 0 if s < 0 else 100, 10):
                db.add("weld", "V rail weld" + ("" if hot else ", apron"), boxes=[bx(sa, sb, w + s * (V_TOE_IN + 0.8), w + s * (V_TOE_OUT - 0.2), Z_PLT, Z_PLT + 2.6, "weld")])
        xb_ = plate_bolts(p0, p1)
        mid = len(xb_) // 2
        for bi, x in enumerate(xb_):
            sl = hot and bi != mid
            cyl = rivnut(x, yb)
            top = Z_PLT
            if sl:
                top = Z_P + RIVNUT_HEAD + SLEEVE["L"]
                cyl.append(("z", x, yb, top - SLEEVE["L"] / 2, SLEEVE["od"] / 2, SLEEVE["L"], 18, "wash", 0))
            cyl += [("z", x, yb, top + 1.5, 15, 3, 18, "wash", 0), ("z", x, yb, top + 3 + 3.2, 9.24, 6.4, 6, "bolt", 0),
                    ("z", x, yb, top + 3 - 20, 5, 40, 18, "bolt", 0)]
            db.add(("rns" if sl else "rn") if hot else "rnc", f"V rail bolt at x = {x:g}" + (" (slotted)" if sl else (" (fixed)" if hot else "")), cyls=cyl,
                   through=["bp", "bpc", "run", "runc", "lp", "pslot"])
            if sl:
                db.add("pslot", f"Slot in the V rail base bar at x = {x:g}",
                       boxes=[bx(x - HOT_SLOT[0] / 2, x + HOT_SLOT[0] / 2, yb - HOT_SLOT[1] / 2, yb + HOT_SLOT[1] / 2, Z_PLT + 0.02, Z_PLT + 0.3, "hole")])
    w, yb, fp = F_LINE, F_LINE + F_BOLT_Y, FPK
    for (p0, p1, hot) in [(a, b, True) for a, b in F_SEGS] + [(COLD0, COLD1, False)]:
        zc = Z_P + fp["h"]
        db.add("fr" if hot else "frc", f"Flat lane rail, x {p0:g} to {p1:g}", boxes=[bx(p0, p1, w - FRW / 2, w + FRW / 2, zc, Z_F)], length=p1 - p0)
        y0 = w + fp["y0"]
        db.add("fch" if hot else "fchc", f"Flat rail channel, x {p0:g} to {p1:g}", boxes=[bx(p0, p1, y0, y0 + fp["w"], zc - fp["t"], zc), bx(p0, p1, y0, y0 + fp["t"], Z_P, zc - fp["t"]),
               bx(p0, p1, y0 + fp["w"] - fp["t"], y0 + fp["w"], Z_P, zc - fp["t"])], length=p1 - p0)
        c = (p0 + p1) / 2
        for k in ((-2, -1, 0, 1, 2) if hot else (-1, 0, 1)):
            x = c + k * (F_BOLT_DX if hot else 230)
            db.add("frb" if hot else "frbc", f"Flat rail bolt at x = {x:g}" + ((" (fixed)" if k == 0 else " (slotted)") if hot else ""),
                   cyls=rivnut(x, yb) + [("z", x, yb, Z_F - 25, 5, 50, 18, "bolt", 0), ("z", x, yb, Z_F - 2.75, 10, 5.5, 18, "bolt", 0)], through=["fr", "frc", "fch", "fchc", "lp"])
    for i, xc in enumerate(XR_X):
        db.add("xr", f"Cross rail {i + 1} at x = {th(xc)}, y {th(-XR['y1'])} to {th(-XR['y0'])}", boxes=[bx(xc - XR["w"] / 2, xc + XR["w"] / 2, XR["y0"], XR["y1"], Z_P, Z_P + XR["t"])], length=XR["y1"] - XR["y0"])
        for k, y in enumerate(XR["ys"]):
            x = xc + (1 if k % 2 == 0 else -1) * XR["sx"]              # the same bar as before, turned round
            db.add("xrs", f"Cross rail {i + 1} screw at y = {th(-y)} ({'fixed' if y == XR['fixed'] else 'slotted'})",
                   cyls=[("z", x, y, Z_P - 7, 4.5, 14, 12, "rivnut", 0), ("z", x, y, Z_P + 3.35, 6, 3.3, 12, "bolt", 0), ("z", x, y, Z_P + 5 - 8, 3, 16, 12, "bolt", 0)], through=["xr", "nog"])
    for li, w, d in ((4, WEBS[4], LONG[4][1]), (3, WEBS[5], LONG[5][1])):          # worked on the mirror purlin, then turned over
        x0 = st["x"]
        db.add("stop", f"End stop post on L{li}", boxes=[bx(x0, x0 + st["a"], w - st["t"], w, st["z0"], st["z1"]), bx(x0, x0 + st["t"], w, w - st["t"] + st["b"], st["cut"], st["z1"])], length=st["z1"] - st["z0"])
        for dx in st["bx"]:
            for zz in st["bz"]:
                db.add("stb", f"End stop bolt, L{li}", cyls=bolt_stack("y", (x0 + dx, w - st["t"], zz), 1, 35, st["t"] + PT, M16), through=["stop", "lp"])

    # ------------------------------------------------------------ phase 8: apron chequer plate
    db.T("chq", "S9", "Apron plate, 3 mm sheet", "Between and beside the apron rails in front of the doors, on the apron noggins and the front closer. Smooth sheet: put non-slip grit in the paint.", 8, "chq")
    db.T("cs", "F3a", "12-24 × 25 wafer-head screw (apron plate)", "Four per plate into the noggin flanges.", 8, "screw")
    for ya, yb in CHQ:
        db.add("chq", f"Apron plate {yb - ya:.0f} × {CHQ_X[1] - CHQ_X[0]:.0f}", boxes=[bx(CHQ_X[0], CHQ_X[1], ya, yb, Z_P, Z_P + CHQ_T)])
        for xx in CHQ_SCREW_X:
            for yy in (ya + 30, yb - 30):
                db.add("cs", "Apron plate screw", cyls=screw("z", (xx, yy, Z_P + CHQ_T), -1, 25, *WAFER), through=["chq", "nog", "lp"])

    # apron corners: chequer plate covers at cross purlin level beside the apron, on C1, the base edge purlin and a ledge
    cc, lg = CORNER, CORNER["ledge"]
    db.T("cpc", "S9a", f"Corner cover, two layers of 3 mm sheet, {cc['x1'] - cc['x0']:.0f} × {cc['y1'] - cc['y0']:.0f}",
         "Two loose layers screwed down together. Covers the open frame beside the apron, in front of the wall beside each door, level with the cross purlin tops. Lies on C1's top flange, the base "
         f"edge purlin's top flange (clear of the apron flashing) and a ledge on the front closer. One left, one right.", 8, "chq")
    db.T("cpl", "A17", f"Corner cover ledge, 50 × 50, 3 mm folded, {lg['y1'] - lg['y0']:.0f} long",
         "Screwed to the outside face of the front closer, its flat leg level with the cross purlin tops, heel down.", 8, "cleat")
    db.T("cpcs", "F3a", "12-24 × 25 wafer-head screw (corner cover)", "Two into C1's top flange, two into the base edge purlin's top flange, two into the ledge.", 8, "screw")
    db.T("cpls", "F3c", "12-24 × 25 hex self-drilling screw (corner cover ledge)", "Three through the ledge into the front closer web.", 8, "screw")
    for so in (-1, 1):
        y0, y1 = sorted((so * cc["y0"], so * cc["y1"]))
        db.add("cpc", f"Corner cover, {'right' if so < 0 else 'left'}", boxes=[bx(cc["x0"], cc["x1"], y0, y1, Z_C, Z_C + cc["t"])],
               meta=dict(w=round(cc["y1"] - cc["y0"]), L=round(cc["x1"] - cc["x0"])))
        ly0, ly1 = sorted((so * lg["y0"], so * lg["y1"]))
        db.add("cpl", f"Corner cover ledge, {'right' if so < 0 else 'left'}",
               boxes=[bx(XT - lg["leg"], XT, ly0, ly1, Z_C - lg["t"], Z_C), bx(XT - lg["t"], XT, ly0, ly1, Z_C, Z_C - lg["t"] + lg["leg"])],
               length=lg["y1"] - lg["y0"])
        for yy in lg["y_screw"]:
            db.add("cpls", "Corner cover ledge screw", cyls=screw("x", (XT - lg["t"], so * yy, lg["z_screw"]), 1, NS_L, *HEX12, hexhead=True), through=["cpl", "nog"])
        for xx in (cc["sx"][0], cc["sx"][2]):
            for yy in cc["sy"]:
                db.add("cpcs", "Corner cover screw", cyls=screw("z", (xx, so * yy, Z_C + cc["t"]), -1, 25, *WAFER), through=["cpc", "cp", "cpl"])
        for xx in cc["sx_bep"]:
            db.add("cpcs", "Corner cover screw", cyls=screw("z", (xx, so * (BEP_W + 21), Z_C + cc["t"]), -1, 25, *WAFER), through=["cpc", "bep"])

    # ------------------------------------------------------------ phase 9: wall base, flashing, then the oven (context)
    db.T("trk", "S12", "Wall base track, 1.2 galv U, 52 inside, 40 legs",
         f"Side tracks screwed to the wall purlins (the panels slide in them along the oven), x = 0 to {th(TRACK['side_x1'])}, 50 past the rear wall, in two {th(TRACK['joint'])} lengths butted at x = {th(TRACK['joint'])}; rear track screwed to the rear panel only, loose on the x = 11 100 noggin.", 9, "sheet")
    db.T("trkf", "S12f", "Front wall track, 2.5 galv U, 52 inside, 40 legs",
         f"Under the front wall beside each door, on the x = 0 noggin: the oven's fixed point. The side and rear walls drag on their gaskets as the floor "
         f"grows and shrinks (up to about 10 kN along the oven, both ways every heat cycle); the 2.5 legs hold that by bearing on the panel. "
         f"The front wall stands {Z_WALL_F - Z_WALL:.1f} higher than the side walls.", 9, "sheet")
    db.T("tsfa", "F3a", "12-24 × 25 wafer-head screw (front track to floor)",
         f"{len(TRACK_F['sy'])} per front track into the x = 0 noggin's top flange (2.5 + 2.5). Wafer heads, because the panel stands on them.", 9, "screw")
    db.T("gsk", "N3", "Glass-fibre gasket tape 50 × 3", "Under every wall panel, inside the track. Rated 550 °C or more.", 9, "soft", unit="m")
    db.T("tsf", "F3b", "10g-16 × 16 wafer-head self-drilling screw (track to floor)",
         "Side tracks at y = ±1 925, at most 600 apart and 25 each side of the butt joint. Wafer heads, because the panel stands on them.", 9, "screw")
    db.T("tsl", "F3f", "10g-16 × 16 hex self-drilling screw",
         "Track legs into the panel skin (front panels 2 per face, only to locate them; rear panel 7 on the outside face), the edge flashings to the purlin lips and the rear flashing to the rear closer web.", 9, "screw")
    fg = FLASH
    db.T("fls", "S10", f"Side edge flashing, 0.55 galv, {fg['up'] + fg['top'] + fg['down'] + fg['hem']:.0f} girth",
         f"100 up behind the cladding (loose), 25 across the edge purlin, {fg['down']:.0f} down over the open sides of the edge purlin and the base edge purlin "
         f"to 2 below the base frame (about 4 above the slab on a {SHIM:g} pack; the slab survey grinds any bump within 2 of the hem), 10 hem. Screwed to the edge purlin's top and bottom lips and the base edge purlin's bottom lip. "
         f"At x = {th(XT)} its upper part runs on {PB:g} and is folded round to close the edge purlin's open end.", 9, "sheet")
    db.T("fla", "S10a", f"Apron edge flashing, 0.55 galv, {fg['top'] + Z_C + 2 + fg['hem']:.0f} girth",
         f"In front of the insulated box (x = {th(X0)} to {th(XT)}): 25 over the base edge purlin's top flange, down over its open side to 2 below it, 10 hem. "
         f"Screwed to its top and bottom lips; butts the side flashing at x = {th(XT)}. At x = {th(X0)} it runs on {PB:g} and is folded round to close the base edge purlin's open end.", 9, "sheet")
    db.T("flr", "S11", f"Rear edge flashing, 0.55 galv, {fg['up'] + fg['down_r'] + fg['hem']:.0f} girth",
         f"Over the rear closer and the ends of the purlins and C21: 100 up (loose), {fg['down_r']:.0f} down to {Z_P - fg['down_r']:.0f} above the bottom of the base frame, 10 hem, 75 returns at the corners lapped loose. "
         f"Screwed to the rear closer only, so it moves with the purlins (up to about {GROW_END:.0f} when hot); its lower part hangs free over C21, about {Z_P - fg['down_r'] + SHIM:.0f} above the slab (at least {Z_P - fg['down_r'] + PACK_MIN:.0f} on the thinnest packs), so it never scrapes.", 9, "sheet")
    db.T("panel", None, "Oven wall panel (RDM, existing)", "50 mm panels standing in the base track on the gasket. Shown see-through.", 9, "oven")
    db.T("outer", None, "Outer insulation 200 mm (yours, later)", f"Stands on the floor's edge zone outside the wall track and on the floor behind the rear wall, so it moves with the floor. Keep anything behind it at least "
         f"{REAR_FREE} clear of the floor's rear end (x = {th(X1)}), which moves out up to about {GROW_END:.0f} when hot. Notch the rear block round the side-track ends at both corners.", 9, "outer")
    tt, Lg = TRACK["t"], TRACK["leg"]
    for sg in (-1, 1):
        o0, o1, i0_, i1_ = sg * TRK_O0, sg * TRK_O1, sg * TRK_I0, sg * TRK_I1
        xs1, xj = TRACK["side_x1"], TRACK["joint"]
        for (ta, tb) in ((0, xj), (xj, xs1)):
            B = [bx(ta, tb, o0, o1, Z_P, Z_P + tt), bx(ta, tb, i1_, o1, Z_P, Z_P + Lg)]
            ia, ib = max(ta, TRACK["cut0"]), min(tb, TRACK["cut1"])
            if ib > ia:
                B.append(bx(ia, ib, o0, i0_, Z_P, Z_P + Lg))
            db.add("trk", f"Side wall track, {'right' if sg < 0 else 'left'}, x {ta:g} to {tb:g}", length=tb - ta, boxes=B)
        fy0, fy1 = sg * WALL["front_y"][0], sg * TRK_O0
        tf = TRACK_F["t"]
        db.add("trkf", f"Front wall track, {'right' if sg < 0 else 'left'}", length=abs(fy1 - fy0),
               boxes=[bx(-1 - tf, 51 + tf, fy0, fy1, Z_P, Z_P + tf), bx(-1 - tf, -1, fy0, fy1, Z_P, Z_P + Lg), bx(51, 51 + tf, fy0, fy1, Z_P, Z_P + Lg)])
        db.add("gsk", "Gasket under the side wall", boxes=[bx(0, xs1, sg * WALL["side"][0], sg * WALL["side"][1], Z_P + tt, Z_WALL)], length=xs1)
        db.add("gsk", "Gasket under the front wall", boxes=[bx(0, 50, fy0, sg * WALL["side"][0], Z_P + tf, Z_WALL_F)], length=abs(WALL["front_y"][1] - WALL["front_y"][0]))
        n = math.ceil((xs1 - 50) / 600 - 1e-9)
        for x in sorted([25 + (xs1 - 50) * i / n for i in range(n + 1)] + [xj - 25, xj + 25]):
            db.add("tsf", "Side track screw", cyls=screw("z", (round(x, 1), sg * 1925, Z_P + tt), -1, 16, *WAFER10), through=["trk", "wp", "gsk"])
        for yy in TRACK_F["sy"]:
            db.add("tsfa", "Front track screw", cyls=screw("z", (25, sg * yy, Z_P + tf), -1, 25, *WAFER), through=["trkf", "nog", "gsk"])
        for yy in (1600, 1800):
            db.add("tsl", "Front track leg screw, outside", cyls=screw("x", (-1 - tf, sg * yy, Z_P + 25), 1, 16, *HEX10, hexhead=True), through=["trkf", "panel"])
            db.add("tsl", "Front track leg screw, inside", cyls=screw("x", (51 + tf, sg * yy, Z_P + 25), -1, 16, *HEX10, hexhead=True), through=["trkf", "panel"])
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
            db.add("fls", f"Side flashing, {'right' if sg < 0 else 'left'}, x {a:g} to {b:g}", length=b - a,
                   boxes=[bx(a, b, sg * (2150 - fl["t"]), sg * 2150, Z_P, Z_P + fl["up"]), bx(a, b, sg * 2150, sg * (EDGE + fl["t"]), Z_P, Z_P + fl["t"]),
                          bx(a, b, sg * EDGE, sg * (EDGE + fl["t"]), Z_P - fl["down"], Z_P),
                          bx(a, b, sg * (EDGE + fl["t"]), sg * (EDGE + 2 * fl["t"]), Z_P - fl["down"], Z_P - fl["down"] + fl["hem"])])
        xend = X1 - fl["ret"] - 15                 # the last one clear of the rear flashing's corner return
        xsf = [XT + 50 + 600 * i for i in range(20) if XT + 50 + 600 * i <= xend - 300] + [xend, XT + 5800 - fl["lap"] / 2]
        for x in sorted(xsf):
            for zf in (Z_P - 10, Z_S + 10, 13):         # edge purlin top lip, its bottom lip, base edge purlin bottom lip (13: a setter fits above the slab)
                db.add("tsl", "Side flashing screw", cyls=screw("y", (x, sg * (EDGE + fl["t"]), zf), -sg, 16, *HEX10, hexhead=True), through=["fls", "ep", "bep"])
        db.add("fla", f"Apron flashing, {'right' if sg < 0 else 'left'}", length=XT - X0,
               boxes=[bx(X0, XT, sg * (EDGE - fl["top"]), sg * (EDGE + fl["t"]), Z_C, Z_C + fl["t"]),
                      bx(X0, XT, sg * EDGE, sg * (EDGE + fl["t"]), Z_P - fl["down"], Z_C),
                      bx(X0, XT, sg * (EDGE + fl["t"]), sg * (EDGE + 2 * fl["t"]), Z_P - fl["down"], Z_P - fl["down"] + fl["hem"])])
        for x in (X0 + 50, (X0 + XT) / 2, XT - 50):
            for zf in (Z_C - 10, 13):                   # base edge purlin top and bottom lips
                db.add("tsl", "Apron flashing screw", cyls=screw("y", (x, sg * (EDGE + fl["t"]), zf), -sg, 16, *HEX10, hexhead=True), through=["fla", "bep"])
    # rear flashing, standing off the closer by the wafer heads of the outside-driven cleat screws
    xf = X1 + FL_OFF
    db.add("flr", "Rear flashing", length=2 * EDGE,
           boxes=[bx(xf, xf + fl["t"], -EDGE - 3 * fl["t"], EDGE + 3 * fl["t"], Z_P - fl["down_r"], Z_P + fl["up"]),
                  bx(xf + fl["t"], xf + 2 * fl["t"], -EDGE - 3 * fl["t"], EDGE + 3 * fl["t"], Z_P - fl["down_r"], Z_P - fl["down_r"] + fl["hem"])] +
                 [bx(X1 - fl["ret"], xf, sg * (EDGE + 2 * fl["t"]), sg * (EDGE + 3 * fl["t"]), Z_P - fl["down_r"], Z_P) for sg in (-1, 1)])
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
        db.add("panel", "Front wall beside the doors", boxes=[bx(0, 50, sg * WALL["front_y"][0], sg * WALL["front_y"][1], Z_WALL_F, Z_WALL_F + H)])
        db.add("outer", "Side outer insulation", boxes=[bx(XT, X1, sg * TRK_O1, sg * (2150 - fl["t"]), Z_P, zt + H + 100)])
    db.add("panel", "Rear wall", boxes=[bx(WALL["rear"][0], WALL["rear"][1], -WALL["side"][0], WALL["side"][0], zt, zt + H)])
    zn = Z_P + Lg + 5                                   # rear block notched round the side-track ends, 25 past them
    xn = TRACK["side_x1"] + 25
    db.add("outer", "Rear outer insulation", boxes=[bx(rx1 + tt, X1, -TRK_O1, TRK_O1, zn, zt + H + 100), bx(rx1 + tt, X1, -TRK_O0, TRK_O0, Z_P, zn)] +
           [bx(xn, X1, sg * TRK_O0, sg * TRK_O1, Z_P, zn) for sg in (-1, 1)])
    to_side(db)
    return db


# ---------------------------------------------------------------- clash check
FASTENER_TYPES = {"frb", "frbc", "xrs", "stb", "cpcs", "cpls", "tcs", "bsls", "bscs", "fxs", "eps", "ecb", "cb", "pb", "pbw", "slv", "cslot", "ss", "ns", "ns3", "nso", "nps", "rn", "rns", "rnc", "cs", "pslot",
                  "weld", "rweld", "tsf", "tsfa", "tsl"}
SOFT_TYPES = {"soft", "wool1", "wool2", "outer", "panel", "slab", "gsk"}
LAPS = [{"strip"}, {"pan", "pann"}, {"fls"}]
HARD_VS_OVEN = {"fr", "frc", "fch", "fchc", "xr", "cpc", "tcv", "pan", "pann", "bp", "bpc", "run", "runc", "chq", "stop", "vr", "vrc", "trk", "trkf", "fls", "fla", "flr", "weld", "rweld"}
SCREW_TYPES = {"bsls", "bscs", "cpcs", "cpls", "tcs", "fxs", "eps", "ss", "ns", "ns3", "nso", "nps", "cs", "tsf", "tsfa", "tsl"}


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


def VL(name, stage, tgt, az, el, d, note="", **kw):
    """A view of the rail layer, given in lane measurements (y to the right looking in)."""
    return V(name, stage, (tgt[0], -tgt[1], tgt[2]), -az, el, d, note, **kw)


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
    C("cross", "Cross purlin on its packs", ["cp", "shim"], "Steel packs 75 × 75, plates 1.2, 2.5 and 3",
      [("pack (nominal)", SHIM)],
      f"21 cross purlins, all the same: C220 × 70 × 20 × 2.5, {th(2 * CP_HALF)} long, ends 2 short of the base edge purlins" +
      f". Webs (outer face) at x = {th(CPX[0])}, {th(CPX[1])}, then {th(CPX[2])} to {th(CPX[19])} at 600, and {th(CPX[20])}. C1 to C20 open toward the door; C21 is turned round, flush with the rear end. "
      f"6 packs under each, one at every top purlin line inside the edges, centred on the point where the two webs cross (chalk both web lines on the slab), plus one under each base edge purlin at every cross purlin, on the same web line. "
      f"Survey all 168 pack spots first and pick a datum spot for a {SHIM:g} pack: a spot up to {SHIM - PACK_MIN:g} higher takes a thinner pack (down to {PACK_MIN:g}) and anything higher is ground; "
      f"a spot up to {PACK_MAX - SHIM:g} lower takes a thicker one (up to {PACK_MAX:g}); any lower, stop and ask. "
      "Level the cross purlin tops to ±2 over 12 m. At most 6 plates per pack (1.2, 2.5 and 3 make every size from 2 to 17 within half a mm), thickest on top. A 6 gap is too thin to grout, so the packs are the permanent bearing. "
      "Nothing is welded and nothing is fixed to the slab: a dab of construction adhesive holds each pack while you level, and the bolted frame and the weight of the floor and the oven hold it after that.",
      "Packs go in from the side as each cross purlin is levelled.",
      V("Packs under a cross purlin", 1, (x4, 2040, 30), -25, 30, 1000, "Behind C4, everything further back cut away: the pack centred under the point where the C4 web crosses the wall line, and the edge bracket bolted to the base edge purlin.", cx=x4 + 315, cxf=True))
    C("base-edge", "Cross purlin to base edge purlin", ["bep", "ecl", "ecb", "cp"], f"Edge bracket 75 × 75 × 3 × {EDGE_CL['L']}; 4 M16 × 35 bolts, 2 washers 34 OD each, normal nuts",
      [("edge bracket", EDGE_CL["t"]), ("purlin web", PT)],
      f"Two base edge purlins, C220 × 70 × 20 × 2.5 × {th(X1 - X0)}, one down each outer edge of the base frame (x = {th(X0)} to {th(X1)}), web at y = ±{th(BEP_W)}, open side out, flange tips flush with the platform edge. "
      f"They sit on the outer pack at every cross purlin, and the top edge purlins (L1, L8) sit straight on them. "
      f"Every cross purlin butts up to the edge purlin web, 2 clear, with a full-height edge bracket in the corner on the outer faces of both webs ({EDGE_CL['L']} tall, {EDGE_CL['z0']} clear top and bottom): "
      f"two bolts through the cross purlin's punched pair at y = ±{th(abs(cross_hole_y(-BEP_W, -1)))}, two through the edge purlin's punched pair {EDGE_CL['g']} past the cross purlin web, at {HOLE_IN} and {PD - HOLE_IN} up. "
      f"Punch the edge purlins' hole pairs at the {len(CPX)} cross purlin positions ({EDGE_CL['g']} on the bracket side of each web). All tight: the base frame stays cold.",
      "From inside the frame for the cross purlin bolts (nuts inside the C, from the bay in front); from outside the platform for the edge purlin bolts (nuts on its open side). Before the top purlins.",
      V("Edge bracket", 1, (CPX[3] + 60, -BEP_W + 60, 110), 38, 24, 1100, "C4, right-hand end looking in: the cross purlin butting up to the base edge purlin web, the full-height edge bracket bolted to both, two bolts each leg."),
      under_head=[W16], under_nut=[W16], nut=NUT16, L=BOLT_L, qty="{bep} A14 + {ecl} A15 + {ecb} F1")
    C("cleat-cp", "Crossing cleat to cross purlin", ["xcf", "xcs", "cb"], "M16 × 35 bolt, galv, 2 washers 34 OD, normal nut",
      [("cleat leg A", CL["t"]), ("cross purlin web", PT)],
      f"One cleat at every crossing of a rail or wall purlin over C1 to C20: {n_cross} (the edge purlins have none). Bolted through the cross purlin's upper punched hole (43 down from its top), {CL['g']} out from the top purlin's web line. "
      "Leg A goes flat on the outer face of the cross purlin web, leg B square to it, with its outer face on the top purlin's web line: run a string line along each purlin line and set every leg B to it before you tighten. Leg A is cut away above 73, so it stops 2 below the cross purlin top and the bay strip passes over it. Tight.",
      "From above, before the top purlins: head on the cleat, nut and washer inside the C from the bay in front of the cross purlin.",
      V("Crossing cleat on the cross purlin", 2, (x4 + 30, w4 + 50, Z_C - 30), 38, 28, 460, "C4 at rail purlin L4, before the top purlins: the sliding cleat bolted through the cross purlin's upper punched hole, leg B standing up for the top purlin."),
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
      f"The noggins under the front wall, the cross rails and the rear wall hang flush with the purlins and push the strip under them down {SHEET_T:g}: it bends that easily between the cross purlins. The rear closer sits on the strips over C21. "
      f"Screws 3.7 of steel, at most 300 apart across each strip on every cross purlin (150 on C{FIXED_CPS[-1] + 1}, where the strips also hold C{FIXED_CPS[-1] + 1} back as the floor heats up), one row 16 each side of a joint, none under the noggins. "
      "Lay them from the middle bay outward, kneeling on crawl boards that span at least two top purlins: a strip or a single purlin flange will not take a person.",
      "From above, down the bay, before the top purlin bolts go in (their heads overhang the strip edges) and before the noggins: a 150 bit extension reaches the narrow bays.",
      V("Strip end joint, cut", 4, (jx, -700, Z_ST - 41), 90, 22, 600, "Cut along the floor: two strips butt on the middle of the C6 flange, one screw row each side.", cy=-700),
      qty="{strip} S1 + {ss} F3b")
    # top purlins
    C("rail-cp", "Rail purlin over a cross purlin (fixed at C1 and C2)", ["lp", "pb", "xcf", "fxs"], "M16 × 35 bolt, galv, 2 washers 34 OD, normal nut; at C1 and C2 also 2 × 12-24 × 25 hex screws flange to flange",
      [("cleat leg B", CL["t"]), ("purlin web", PT)],
      f"The purlin's bottom flange sits straight on the cross purlin's top flange: that carries the wheel load. The cleat keeps the purlin in line and holds it down. At C1 and C2 (the fixed point, both cold, in front of the door line) leg B has a round 18 hole, {CL['g']} from the heel, through the purlin's lower punched hole (43 up): bolt done up tight. Two 12-24 × 25 hex screws also go down through the purlin's bottom flange into the cross purlin's top flange, 15 from its web, 25 and 50 from the purlin web: they carry the fixed point's push along the floor flange to flange. The purlins grow toward the rear from here.",
      "After the strips are down. Head on the cleat from the bay; washer and nut inside the C through its open side, ring spanner between the lips. The two flange screws with a right-angle drill from the open side.",
      V("Fixed crossing at C2", 4, (x2 + 30, w4 + 40, Z_S + 30), 40, 26, 460, "C2 at rail purlin L4: the rail purlin straight on the cross purlin, bolted tight to the fixed cleat."),
      under_head=[W16], under_nut=[W16], nut=NUT16, L=BOLT_L)
    C("slide", "Sliding crossing, C3 to C20", ["pb", "pbw", "slv", "cslot", "xcs"], f"M16 × 35 bolt, 50 OD washer, sleeve 26.9 × 3.2 × {SLEEVE_X['L']:g}, 34 OD washer, normal nut",
      [("sleeve (through the cleat's slot)", SLEEVE_X["L"]), ("purlin web", PT)],
      f"Leg B has a {CL_SLIDE['slot_w']} slot along it, bolt centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel. The sleeve stands on the purlin web through the slot and is {SLEEVE_X['L'] - CL['t']:g} longer than the cleat leg is thick, so the nut goes up tight against the sleeve while the cleat stays free between web and washer, even with paint on both and the cleat a little thick. Clean any coating runs off leg B within 30 of the slot: a 27.5 plug must pass the whole slot. With the nut tight, a 0.3 feeler passes between the cleat and the 50 OD washer at every sliding crossing. "
      f"At 10 to 25 °C the bolt sits {CL_SLIDE['cold'] - CL_SLIDE['c0']} from the heel end of the slot (the purlin's holes are punched {CL_SLIDE['cold']} past the cross purlin web); it moves away from the heel as the purlin grows, about {GROW_C20:.0f} at C20 at {T_RUN} °C, with {CL_SLIDE['c1'] - CL_SLIDE['cold']} available. "
      "The 50 OD washer spans the slot, so the cleat also holds the purlin sideways and down. Normal nuts: done up tight on the sleeve, they have nothing to work loose against.",
      "After the strips and the fixed crossings. Drop the sleeve into the slot at the hole, then the bolt through it from the bay side, and do the nut up tight on the sleeve.",
      V("Sliding crossing, cut", 4, (xs4, w4 + 12, Z_HB), 150, 14, 380, "Cut through the bolt at C4: the sleeve through the cleat's slot standing on the purlin web, the 50 OD washer over it, the nut inside the C.", cx=xs4),
      under_head=[W16H], under_nut=[W16], nut=NUT16, L=BOLT_L, qty="{pb} rail + {pbw} wall F1 bolts, of which {slv} sliding (F1t sleeves, F1w washers)")
    C("wall-cp", "Wall purlins", ["wp", "pbw"], "As the rail purlins",
      [("cleat leg B", CL["t"]), ("purlin web", PT)],
      "Wall purlins start at x = −200, so their first crossing is C2 (fixed); C3 to C20 slide. They sit straight on the cross purlins like the rail purlins.",
      "As the rail purlins.",
      V("Wall and edge purlins", 4, (CPX[5] + 55, -1990, 230), -30, 50, 950, "C6 at the right-hand edge looking in: the wall purlin on its cleat, and the edge purlin sitting straight on the base edge purlin."))
    xe_ = EPS_X[5]
    C("edge-top", "Edge purlin on the base edge purlin", ["ep", "eps", "bep"], f"12-24 × 25 hex self-drilling screw, #5 point, every 600",
      [("edge purlin bottom flange", PT), ("base edge purlin top flange", PT)],
      f"The top edge purlins L1 and L8 sit straight on the base edge purlins, web over web, open sides out, from x = {th(XT)} to {th(X1)}. "
      "They have no crossing cleats: the cross purlins stop 2 short of the base edge purlin, so there is nothing under them to cleat to. "
      f"One screw down through both flanges every 600, {PB / 2:g} out from the web, from x = {th(EPS_X[0])} to {th(EPS_X[-1])}: {len(EPS_X)} a side. "
      "Both purlins are cold and fixed, so nothing slides here. The front closer is cleated to them; the rear closer is not (it slides past their webs as the hot purlins grow).",
      "From outside the platform, through the open side of the edge purlin, with a right-angle drill or a stubby driver. Before the flashing.",
      V("Edge purlin screwed down", 3, (xe_, -BEP_W - 15, Z_C), 200, 12, 750, "Cut across at a screw: the edge purlin sitting on the base edge purlin, web over web, one screw down through both flanges.", cx=xe_),
      qty="{ep} A16 + {eps} F3c")
    # noggins
    C("nog-cope", "Noggin to purlin (coped end)", ["nog", "ncl", "ns"], "Cleat 50 × 50 × 3, 150 long; 4 × 12-24 × 25 hex self-drilling screws, #5 point",
      [("cleat", NOG_CLEAT["t"]), ("noggin web", T_STD)],
      f"Noggins are the same C220, cut on site to web-to-web less 6. Coped where the noggin meets the open side of a purlin: flanges cut back {COPE['back']}, web trimmed to {COPE['web']} so it slides past the 20 lips. One screw line per leg, 32 from the heel: noggin leg at 35 and 115 up the cleat, purlin leg at 55 and 95. Fit and screw the x = −200 row before the x = 0 row.",
      "From the open side of the noggin, before the insulation.",
      V("Noggin cope and cleat", 5, (40, -1255, Z_S + 110), 205, 52, 480, "Top flanges cut away: a front-wall noggin coped past the lips of the rail purlin, with its cleat and screws on one line.", cz=Z_P - 30))
    C("nog-btb", "Back-to-back cleats on one purlin web", ["ncl", "ns3"], "2 × 12-24 × 32 hex self-drilling screws through cleat, web and cleat",
      [("cleat", NOG_CLEAT["t"]), ("purlin web", PT), ("cleat", NOG_CLEAT["t"])],
      "Where a purlin web has a noggin on both faces in the same row, hold both cleats tight to the web (a helper pushes the far one with a block), then drive 2 long screws from one side through all three plies (8.5, inside the #5 point's 4.5 to 12.5). None from the other side.",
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
    C("stiffener", "Door-post stiffener", ["stf", "ns"], f"50 × 50, 3 mm folded, about {STIFF['L']:.0f} long; 3 × 12-24 × 25 hex screws, #5 point",
      [("stiffener leg", STIFF["t"]), ("noggin web", T_STD)],
      f"Three in each x = 0 noggin beside the doors, at |y| {', '.join(th(y) for y in STIFF['y'][:-1])} and {th(STIFF['y'][-1])}: a door post on the front wall line "
      f"(|y| {th(WALL['front_y'][0])} to {th(WALL['front_y'][1])}) sits over one; the one at {th(STIFF['y'][0])} is for a post further in, which moves the pan notch and the front track (RDM's hold point). Cut to the clear height measured inside the first rolled pieces (about {STIFF['L']:.0f}), heel sniped 8 × 8 both ends; tapped tight. Screws 25 from the heel at 55, 110 and 165 up.",
      "On the bench, before the noggin is cleated in: slide them in from the coped end.",
      V("Door-post stiffeners", 5, (30, 1500, Z_S + 110), 25, 58, 620, "Top flange cut away: three stiffeners standing inside the front-wall noggin beside the door.", cz=Z_P - 30))
    C("bearing", "Bearing stiffeners at the front end", ["bsl", "bsc", "bsls", "bscs"],
      f"25 × 25, 3 mm folded, about {BEAR['L']:.0f} long; 3 × 12-24 × 25 hex screws, #5 point, each",
      [("web", PT), ("stiffener leg", BEAR["t"])],
      "The rail purlins end 75 past C1's web, so a wheel on the apron end loads the purlin web right beside its cut end, where a 2.5 web can fold. "
      "One stiffener stands inside the end of each rail purlin, right over C1's web, and one inside C1, right under each rail purlin web: the wheel load "
      f"goes down steel on steel. Each is cut to the clear height measured inside the first rolled pieces (about {BEAR['L']:.0f}), heel sniped 8 × 8 both ends, then tapped tight.",
      "C1's four: in phase 2, through C1's open side, screws from behind C1. The rail purlins' four: on the bench, slid in from the front end, "
      "screws from outside above the fixed cleat.",
      V("Bearing stiffeners at C1", 3, (-640, 230, 230), 140, 20, 720,
        "From the front: the stiffener inside C1 under the rail purlin web, and the one inside the rail purlin's end over C1's web.", cy=290))
    C("box-edges", "Front closer and the wall noggins", ["nog"], "Noggins at x = −200 (closer), 0 (front wall), 11 100 (rear wall), 11 300 (closer)",
      [("noggin C220", T_STD)],
      "The insulated box runs x = −200 to 11 300. The front wall track stands on the x = 0 noggin, the rear wall track on the x = 11 100 noggin. "
      "The apron noggins and the front closer sit straight on C1 and C2 or hang on their cleats; the noggins under the walls and the cross rails hang on their cleats, tops flush with the purlins, and push the strips under them down 1.2. "
      "The rear closer sits on the strips over C21, 1.2 above the purlin tops: only the flashing and the outer insulation sit on it.",
      "—",
      V("Front of the insulated box", 6, (-100, -1300, Z_S + 80), 212, 34, 1700, "The apron (no insulation), the front closer at x = −200 and the front wall noggin at x = 0."))
    C("insul", "Insulation", ["soft", "wool1", "wool2"], f"Soft stone-wool roll in each C; rigid slab {SLAB['T']} + {SLAB2['T']} between purlins",
      [("slab layer 1", SLAB["T"]), (f"slab layer 2 (rasped to {Z_W1 - Z_W0 - SLAB['T']:.1f})", Z_W1 - Z_W0 - SLAB["T"])],
      f"Slab cut square: tight to the web on the closed side, tight to the lips on the open side; notch layer 1 about 25 × 130 round each cleat. Joints staggered 600. The {Z_P - Z_ST:.1f} between the strips and the purlin tops is filled right up: "
      f"layer 1 {SLAB['T']}, layer 2 {SLAB2['T']}, rasped flush with the purlin tops with a board run along the purlins, because the floor pans lie on the wool. 0 to 2 below is fine; never proud, never pack slabs up. "
      f"No {SLAB2['T']} slabs? Two of {SLAB['T']} and a third layer of 25, rasped flush.",
      "Soft roll first, pushed in past the lips and cut round the nuts and stiffeners, then the slab.",
      V("Insulation, cut", 6, (2500, 900, Z_ST + 30), 202, 30, 1050, "Cut across the floor: soft roll packed inside each C; two layers of rigid slab between the purlins, joints staggered.", cx=2500),
      qty="{soft} N2 + {wool1} N1 (layer 1) + {wool2} N1b (layer 2)")
    # rails
    xr = plate_bolts(*V_SEGS[1])[1]
    xmid = (plate_bolts(*V_SEGS[1])[0] + xr) / 2
    C("baseplate", "V rail base bar to rail purlin", ["rns", "rn", "bp", "run"], f"M10 × 40 bolt, 30 OD × 3 washer, sleeve 16 OD × {SLEEVE['L']:g} (slots only), steel rivnut",
      [("sleeve (slotted holes)", SLEEVE["L"]), ("rivnut head", RIVNUT_HEAD)],
      f"The {BASE_W} × {BASE_T} bar sits on two loose 2.5 strips with {RIV_CLR} holes that drop over the rivnut heads. Bolts {BASE_BOLT_Y} off the rail line on the flange side, 50 from each end, 500 max apart. Middle bolt of each hot bar: round {FIX_HOLE}, tight (the fixed point). The rest: {HOT_SLOT[1]} × {HOT_SLOT[0]} slots with a sleeve standing on the rivnut head, so the bolt is tight and the bar slides under the washer with {SLEEVE_FLOAT:g} to spare: a 0.3 feeler passes between the washer and the bar. Mark the slotted rivnuts through a centring slug in the slot; at bolting (10 to 25 °C) every sleeve sits within ±1 of its slot centre. High-temperature threadlocker (230 °C or more), about 25 Nm.",
      "From above. Rivnuts set at the end of phase 3, before the strips and the soft roll.",
      VL("V rail bolt, cut", 7, (xr, V_LANE + 30, Z_P + 16), 158, 14, 330, "Cut through a slotted bolt: rivnut, the two packer strips, sleeve through the bar's slot, 30 OD washer. The V rail stands on the bar over the flat of the purlin flange.", cx=xr),
      under_head=[W10H], L=40, qty="{rns} F5 sliding (with F5s) + {rn} F5 fixed; {bp} A8 on {run} A13 packers")
    C("vrail", "V rail to base bar", ["vr", "weld"], "Stitch weld 50 long at 200 centres, both toes, staggered",
      [("rail toe", VT)],
      f"Rail {VLEG} × {VLEG} × {VT} angle, apex up, its apex {-BASE_Y0} in from the bar's web-side edge. The toes are square-cut, so it stands on its inner toe corners and the apex is {V_H:.1f} above the bar (measure the first one). The stitches fill the groove under each toe and must not stand proud of the leg tips: the rack wheel's rim passes 4.7 above the bar right beside them. Every toe gets a weld within 10 of each rail end. These are the only welds in the floor.",
      "In the shop.",
      VL("V rail welds", 7, (3000, V_LANE, Z_V - 12), 222, 38, 420, "Stitch welds under both toes of the rail, staggered."),
      qty="{vr} A9 + {weld} stitch welds")
    xf = (F_SEGS[1][0] + F_SEGS[1][1]) / 2 + F_BOLT_DX
    C("flat", "Flat lane rail", ["frb", "fr", "fch"], "M10 × 50 countersunk socket screw into a steel rivnut",
      [("flat rail", FRT), ("channel", FPK["t"]), ("gap in the channel", FPK["h"] - FPK["t"] - RIVNUT_HEAD), ("rivnut head", RIVNUT_HEAD)],
      f"The {FRW} × {FRT} bar lies on a {FPK['w']} × {FPK['h']} channel folded from 3 mm sheet, legs down on the purlin flange. Bolts {F_BOLT_Y} off the rail line, five a piece at {F_BOLT_DX} centres: the middle one round and tight, the others in {F_SLOT[1]} × {F_SLOT[0]} slots through rail and channel, countersunk at three centres 4 apart (4 travel each way), nipped up and backed off a quarter turn. All heads flush or below. Nothing beside this rail stands higher than the pans: the rack wheels' flanges hang 10 below its top and pass 15 above them.",
      "From above. Rivnuts set at the end of phase 3.",
      VL("Flat rail, cut at a bolt", 7, (xf, F_LANE, Z_P + 12), 158, 14, 300, "Cut through a flat rail bolt: rivnut in the purlin flange, the folded channel over it, the flat bar with the countersunk head flush.", cx=xf),
      L=50, qty="{fr} A19 on {fch} A21, {frb} F10")
    C("crossrail", "Transfer car cross rail", ["xr", "xrs", "nog"], "M6 × 16 countersunk socket screw into a countersunk-head steel rivnut",
      [("cross rail", XR["t"])],
      f"{XR['w']} × {XR['t']} flat, y = {th(XR['y0'])} to {th(XR['y1'])}, flat on a row of three noggins at x = {', '.join(th(x) for x in XR_X)}. Eleven screws, alternately {XR['sx']} either side of the centre line; the one at y = 0 round and tight, ten in countersunk slots along the rail. The transfer car's key bars and stops screw or weld to these rails: see its own pack. Roll the car gently on to its stops: one M6 screw holds each rail lengthways.",
      "From above, after the noggins.",
      VL("Cross rail", 7, (XR_X[0], 420, Z_P + 5), 215, 32, 900, "The cross rail on its noggins, passing through the gap in the V rail."),
      qty="{xr} A20 with {xrs} F9")
    C("gap", "V rail gap at a cross rail", ["xr", "vr", "bp"], "Nothing fixed here: the transfer car's own filler stands in the gap",
      [("cross rail", XR["t"])],
      f"The V rail, its base bar and packer stop {V_GAP} either side of each cross rail's middle: a {2 * V_GAP} gap for the car's wheels. The car (its pack, rev D) carries four hinged fillers, {CARFIL['L']} long, that drop into the gaps by themselves "
      f"when it is right across: {V_GAP - CARFIL['L'] // 2} clear each end, standing on the cross rail on two {CARFIL['t']} edges 47 apart. So keep the cross rail clean and every screw head flush. {GAP_RULE}",
      "From above.",
      VL("V rail gap", 7, (XR_X[1], V_LANE + 10, Z_P + 20), 235, 34, 420, "The gap in the V rail at a cross rail. The transfer car's own filler, not shown, drops in here."))
    C("door", "Door line rail joint", ["vrc", "bpc"], "15 gap, square cut",
      [("base bar", BASE_T)],
      "Both lane rails: the oven's start at x = 12; the apron rails end at x = −3. Ends square, lined up and level, rail-head edges broken 2 × 45°.",
      "From above. The rivnuts under the apron rails are set at the end of phase 3, with all the others.",
      VL("Door joint", 8, (4, 200, Z_V - 27), 205, 40, 620, "The oven's rail and the apron rail meet at the door line with a 15 mm square gap."))
    C("stop", "Rear end stop", ["stop", "stb"], f"Four M16 × 35 bolts a stop, 2 washers, normal nuts",
      [("stop angle", STOP["t"]), ("purlin web", PT)],
      f"{STOP['a']} × {STOP['b']} × {STOP['t']} angle, {STOP['z1'] - STOP['z0']} long, standing on end. The {STOP['a']} leg is bolted flat to the purlin web's outer face, nuts inside the C; the {STOP['b']} leg points over the purlin, square across the wheel path, face at x = {th(STOP['x'])}, cut away below the pans. Top {STOP['z1']}: at least 10 above the wheel axle. A knock pulls on the web, not on the thin top flange, and there is no weld. A buffer goes on its face or on each rack (see the engineer's hold point).",
      "Before the wool: bolt it up with the noggins in phase 5 and cut the slabs round it.",
      VL("Rear end stop", 7, (STOP["x"] + 30, 1170, Z_P + 40), 210, 30, 720, "End stop post bolted to the purlin web, its face above the wheel axle."), L=35)
    C("pans", "Floor pans", ["pan", "pann"], "3 mm sheet, loose",
      [("pan", PAN_T)],
      f"The pans' long edges lie on the purlin flanges: at L5 and L6 two pans butt over the middle of the flange with a {PAN_BUTT} gap; at the V rail they tuck under the base bar both sides; at the flat rail they stop 4 clear of its channel. Runs 2 to 4 stop at the cross rails, 3 clear. The outer runs lap 50 end to end, door-end piece on top, with an 80 upstand 6 clear of the wall track; at each lap the upper piece's last 50 is notched {PAN_LAP_TRIM} in from the upstand face. Pans run x = {th(PANX0)} to {th(PANX1)}. No sealant to the walls. After laying or cleaning, set each one back so its edges are on steel.",
      "Laid by hand, before the lane rails.",
      V("Pan lap and upstand", 7, (PANX0 + PAN_L - PAN_LAP / 2, -1860, Z_P + 16), 62, 30, 640, "Pan end lap and the 80 upstand on the outer run, at the wall line."))
    C("pan-notch", "Outer pan notched at the front wall", ["pann", "trkf"], "Notch x < 60, |y| > 1 490 (R10 inside corner)",
      [("pan", PAN_T)],
      f"The first piece of each outer run is notched so the front wall and its track stand on the x = 0 noggin, not on a loose pan: 10 clear of the wall's inside face and of the door edge. Notch the flat blank before folding: {PAN_NOTCH['x'] - PANX0:g} along x by {PAN_OUT + PAN_UP - BEND_DED - PAN_NOTCH['y']:.0f} across, measured from the upstand edge, leaving a tongue {PAN_NOTCH['y'] + PANS[0][1]:g} (right) or {PAN_NOTCH['y'] - PANS[-1][0]:g} (left) wide; R10 inside corner. The upstand then starts at x = 60 and the tongue runs out through the door opening.",
      "Cut before folding and laying.",
      V("Pan notch at the front wall", 9, (30, 1640, Z_P + 11), 18, 30, 900, "Inside the oven at the front corner: the notched pan, the front wall track and the side wall track.", tint=.05))
    C("chq", "Apron plate", ["chq", "cs"], "12-24 × 25 wafer-head screw, 4 per plate",
      [("apron plate", CHQ_T), ("noggin top flange", T_STD)],
      f"3 mm sheet between and beside the apron rails, tucked under the V rail's base bar, x = {str(CHQ_X[0]).replace('-', '−')} to {str(CHQ_X[1]).replace('-', '−')}, on the apron noggins and the front closer. 10 gap to the pans.",
      "From above.",
      VL("Apron", 8, (-400, 0, Z_P + 4), 145, 38, 1650, "3 mm plates between the rails in front of the doors, on the apron noggins."))
    C("covers", "Apron corner and threshold covers", ["cpc", "cpl", "cpcs", "cpls", "tcv", "tcs"],
      "12-24 × 25 wafer-head screws through the plates (F3a); 12-24 × 25 hex through the ledge (F3c)",
      [("two 3 mm layers", CORNER["t"]), ("flange", T_STD)],
      "Beside the apron, in front of the wall beside each door, the frame would be open down to the slab. Two loose layers of 3 mm sheet each side close it at "
      "cross purlin level, a step down from the apron: they lie on C1's top flange, the base edge purlin's top flange and a 50 × 50 × 3 ledge screwed to "
      "the front closer's outside face. Up on the front closer, a 6 mm chequer threshold cover lies over the wool in front of the wall, 3 above the apron plates, screwed to the closer's and the wall purlin's top flanges. Paint the edges yellow where the apron and the threshold covers drop to the corner covers.",
      "From above. The ledge first, square and level with the cross purlin tops.",
      V("Apron corner and threshold covers", 8, (-380, 1700, 260), 200, 38, 1900,
        "The corner cover down at cross purlin level beside the apron, on its ledge; the threshold cover up on the front closer in front of the wall."),
      qty="{cpc} S9a on {cpl} A17 ledges ({cpcs} F3a + {cpls} F3c); {tcv} S9b ({tcs} F3a)")
    C("rear", "Rear end", ["nog", "cp"], "Rear wall noggin x = 11 100, rear closer x = 11 300 riding on C21",
      [("noggin C220", T_STD)],
      "C21 is turned round, flush with the rear end, and has no cleats: the top purlins just rest on it (at the last support the purlins only ever push down) and slide over it as they grow. The last cleats are at C20. The rear closer sits on the strips over C21 (1.2 above the purlin tops), not screwed down, cleated to the purlins it moves with: no cleat at the edge purlins. "
      f"Keep {REAR_FREE} clear behind x = {th(X1)}: the purlin ends, the closer and the rear flashing move out up to about {GROW_END:.0f} when hot.",
      "—",
      V("Rear end", 5, (11180, 1450, Z_S), 205, 44, 1250, "Rear wall noggin, rear closer and the turned C21 under them, with the top flanges cut away.", cz=Z_P - 30))
    C("wall", "Side wall on the floor", ["trk", "tsf", "gsk", "fls"], "Wall base track 1.2 galv, glass-fibre gasket 50 × 3, 10g wafer screws at 600",
      [("track", TRACK["t"]), ("gasket", GASKET)],
      "Side track screwed to the wall purlin top flange at y = ±1 925, at most 600 apart. It runs from x = 0 to 11 150, 50 past the rear wall, in two 5 575 lengths butted at x = 5 575 with a screw 25 each side of the joint; the gasket runs the same length. The panel stands loose in it on the gasket, so the floor can slide under the wall either way. The edge flashing caps the edge purlin, laps up loose behind the cladding and runs down over the open sides of the edge purlin and the base edge purlin to 2 below the base frame. "
      "Mice: the gap under the hem (2 to 15, with the packs) and the slots under C2 let them into the floor. If that matters in your building, rivet a 25 brush strip "
      "(rated 90 °C or more) along the outside of every hem, and a 0.55 kick strip with the same brush along C2's bottom lip.",
      "From above, before the panels.",
      V("Side wall on the floor, cut", 9, (3000, 1980, 300), 186, 8, 1500, "Cut across the floor with the oven on: the wall panel in its track on the wall purlin, the outer insulation, and the edge flashing down over both edge purlins to the slab.", cx=3000),
      qty="{trk} S12 (4 side, 1 rear) + {tsf} F3b + 2 N3 side gaskets + {fls} S10")
    C("front-wall", "Front wall on the floor (fixed point)", ["trkf", "tsfa", "tsl", "stf"],
      f"Front track S12f, 2.5 galv: {len(TRACK_F['sy'])} wafer screws (F3a) into the x = 0 noggin, and 2 per face into the panel (F3f) to locate it",
      [("track", TRACK_F["t"]), ("gasket", GASKET)],
      f"The front wall beside the doors stands in its 2.5 track on the x = 0 noggin, over the stiffeners: the one place the oven is fixed to the floor, "
      f"right where the floor hardly moves. The side and rear walls drag on their gaskets as the floor grows and shrinks, up to about 10 kN along the oven, "
      f"both ways every heat cycle; the 2.5 track legs hold that by bearing on the panel, so the leg screws only locate it. The front wall stands "
      f"{Z_WALL_F - Z_WALL:.1f} higher than the side walls (RDM's hold point).",
      "From both faces.",
      V("Front wall base, cut", 9, (25, 1600, Z_P), 92, 8, 650, "Cut along the front wall beside the door: the track on the x = 0 noggin, a stiffener inside it, the threshold cover in front.", cy=1600),
      qty="{trkf} S12f + {tsfa} F3a + 8 F3f (2 per face) + 2 N3 + {stf} A12")
    C("rear-wall", "Rear wall on the floor (sliding)", ["trk", "tsl", "flr"], "Rear track screwed to the panel only (7 on the outside face)",
      [("track", TRACK["t"]), ("gasket", GASKET)],
      "The rear track sits loose on the x = 11 100 noggin flange, so the floor slides under the rear wall. At the rear wall the oven and the floor move up to about 10 to 20 relative to each other, either way: the oven ahead while heating, the floor ahead while cooling. The side tracks run 50 past the rear wall for this. Pans stop 18 short of the rear track. The rear flashing is screwed to the rear closer only and moves with it; "
      f"it runs down over the end of C21 to {Z_P - FLASH['down_r']:.0f} above the bottom of the base frame, about {Z_P - FLASH['down_r'] + SHIM:.0f} above the slab, so it never touches it.",
      "From outside, before the outer insulation.",
      V("Rear wall base, cut", 9, (11160, 600, Z_P + 20), 92, 12, 800, "Cut across the rear: the rear wall in its loose track on the noggin, the pan end, the rear closer and its flashing.", cy=600),
      qty="1 S12 + 7 F3f (legs) + 1 N3 + {flr} S11 with 9 F3f")
    return out


OVERALL = [
    dict(name="Whole floor", stage=8, p=[-6.2, 6.4, 10.8], t=[5.2, 0, 0], note="Everything in the floor, built. Tap any part, or pick one from the parts list."),
    dict(name="From the door", stage=8, p=[-7.5, 3.4, 0], t=[3.5, 0, 0], note="Standing in the booth, looking in through the oven door: the V rail and the flat rail are on the right, in line with the booth's oven lane. The transfer car (its own pack, not shown) carries the first load across to the left."),
    dict(name="Base frame", stage=2, p=[-4.2, 4.6, 7.6], t=[4.2, 0, 0], note="Phases 1 and 2: 21 cross purlins and the 2 base edge purlins on their packs, the full-height edge brackets and the crossing cleats bolted to the punched holes. Nothing is fixed to the slab: the weight holds it."),
    dict(name="Top purlins", stage=3, p=[-4.2, 4.6, 7.6], t=[4.2, 0, 0], note=f"Phase 3: the {sum(1 for L in LONG if L[4] != 'edge')} rail and wall purlins straight on the cross purlins against leg B of the cleats (bolted in phase 4, after the strips); "
         f"the {sum(1 for L in LONG if L[4] == 'edge')} edge purlins screwed down to the base edge purlins."),
    dict(name="Strips", stage=4, p=[-4.2, 4.6, 7.6], t=[4.2, 0, 0], note="Phase 4: the 1.2 strips in the bays between the top purlins, screwed to the cross purlins; then the top purlins bolted down: leg B bolts, sleeves and the fixed-crossing screws."),
    dict(name="Noggins", stage=5, p=[-4.2, 4.6, 7.6], t=[4.2, 0, 0], note="Phase 5: the noggins, their cleats and the door-post stiffeners."),
    dict(name="Insulated", stage=6, p=[-4.2, 4.6, 7.6], t=[4.2, 0, 0], note="Phase 6: soft roll in every C and two layers of rockwool slab."),
    dict(name="Rails and pans", stage=7, p=[-4.2, 4.6, 7.6], t=[4.2, 0, 0], note="Phase 7: floor pans, the V rail and the flat rail, the four cross rails, end stops and the threshold covers."),
    dict(name="With the oven", stage=9, p=[-6.6, 5.4, 10.9], t=[5.2, 1.0, 0], note="Wall tracks, flashing and the oven walls and outer insulation, see-through, standing on the floor."),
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


def shelf_sheets(pieces, W_, L_):
    """How many W_ x L_ sheets the rectangles (a, b) need, packed in shelves across the width (either way round)."""
    sheets, left = 0, sorted((tuple(sorted(p, reverse=True)) for p in pieces), reverse=True)
    while left:
        sheets, used, rest = sheets + 1, 0, []
        while left:
            shelf_h, x, nxt = None, 0, []
            for a, b in left:
                fits = [(w, h) for w, h in ((b, a), (a, b)) if x + w <= W_ and used + h <= L_ and (shelf_h is None or h <= shelf_h)]
                if fits:
                    w, h = fits[0]
                    shelf_h = h if shelf_h is None else shelf_h
                    x += w + KERF
                else:
                    nxt.append((a, b))
            if shelf_h is None:
                assert used > 0, f"piece too big for a {W_} x {L_} sheet"
                rest = nxt
                break
            used += shelf_h + KERF
            left = nxt
        left = rest
    return sheets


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
def _plates():
    return ", ".join(f"{v:g}" for v in PACK_PLATES[:-1]) + f" and {PACK_PLATES[-1]:g}"


def schedules(db):
    by = {}
    for p in db.parts:
        by.setdefault(db.types[p["t"]]["key"], []).append(p)
    n = lambda k: len(by.get(k, []))

    def box_len(k):
        out = {}
        for p in by.get(k, []):
            b = p["b"][0]
            L = round(max(b[1] - b[0], b[3] - b[2]))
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
    a7_pieces = [NOG_CLEAT["L"]] * n("ncl") + [stf_L] * n("stf") + [CORNER["ledge"]["y1"] - CORNER["ledge"]["y0"]] * n("cpl")
    a8_pieces = [L for L, q in list(hot.items()) + list(cold_bp.items()) for _ in range(q)]
    a9_pieces = [L for L, q in list(vr.items()) + list(cold_vr.items()) for _ in range(q)]
    nb = dict(A2=bars([CL["H"]] * n("xcf") + [EDGE_CL["L"]] * n("ecl")), A3=bars([CL["H"]] * n("xcs")), A7=bars(a7_pieces), A8=bars(a8_pieces),
              A9=bars(a9_pieces), A19=bars([L for k in ("fr", "frc") for L, q in box_len(k).items() for _ in range(q)]), A20=bars([L for L, q in box_len("xr").items() for _ in range(q)]))
    coil_m = (n("cp") * 2 * CP_HALF + (n("lp") + n("bep")) * (X1 - X0) + (n("wp") + n("ep")) * (X1 - XT) + sum(nog_pieces_) + 6000) / 1000
    hy = sorted(cross_hole_y(w, d) for w, d, *_ in LONG)
    CUT = [("A1", "C220 x 70 x 20 x 2.5, rolled from the 400 coil", 2 * CP_HALF, n("cp"),
            "Cross purlins C1-C21, all the same. Punch 18 hole pairs (43 in from top and bottom, 134 apart) at y = " + ", ".join(f"+-{h:g}" for h in hy if h > 0) +
            " (from the middle), i.e. " + ", ".join(f"{h + CP_HALF:g}" for h in hy) + " from one end", "from the coil")]
    ehx = ", ".join(str(round(xw - d * EDGE_CL["g"] - X0)) for xw, d in zip(CPX, CP_DIR))
    CUT.append(("A14", "C220 x 70 x 20 x 2.5, rolled from the 400 coil", X1 - X0, n("bep"), "Base edge purlins, one each side. Punch hole pairs at " + ehx + " from the front end (both holes used: the edge brackets)", "from the coil"))
    CUT.append(("A15", "75 x 75, 3 mm strip folded", EDGE_CL["L"], n("ecl"), f"Edge brackets, cross purlin to base edge purlin: two round 18 holes in each leg, {EDGE_CL['g']} from the heel, {HOLE_IN - EDGE_CL['z0']} and {PD - HOLE_IN - EDGE_CL['z0']} up", "in-house, your 3 mm"))
    CUT.append(("A2", "75 x 75, 3 mm strip folded", CL["H"], n("xcf"), f"Fixed crossing cleats, C1 and C2: leg A cut away above 73; round 18 holes {CL['g']} from the heel, leg A {Z_HA - CL['z0']:.0f} up, leg B {Z_HB - CL['z0']:.0f} up; handed: {n('xcf') // 2} as drawn, {n('xcf') // 2} mirror image", "in-house, your 3 mm"))
    CUT.append(("A3", "125 x 75, 3 mm strip folded", CL["H"], n("xcs"), f"Sliding crossing cleats, C3-C20: 75 leg cut away above 73, round 18 hole {CL['g']} from the heel {Z_HA - CL['z0']:.0f} up; 125 leg: {CL_SLIDE['slot_w']} slot {Z_HB - CL['z0']:.0f} up, centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel; handed: {n('xcs') // 2} as drawn, {n('xcs') // 2} mirror image", "in-house, your 3 mm"))
    hx = lambda w, d: ", ".join(str(round(cl + CP_DIR[k] * 0 + (-CP_DIR[k]) * (CL["g"] if k in FIXED_CPS else CL_SLIDE["cold"]) - w)) for k, cl in enumerate(CPX) if k in CLEATED_CPS and w <= cl - 1)
    CUT.append(("A4", "C220 x 70 x 20 x 2.5, rolled from the 400 coil", X1 - X0, n("lp"), "Rail purlins L3-L6. Punch hole pairs at " + hx(X0, 0) + " from the front end", "from the coil"))
    CUT.append(("A5", "C220 x 70 x 20 x 2.5, rolled from the 400 coil", X1 - XT, n("wp"), "Wall purlins L2, L7. Punch hole pairs at " + hx(XT, 0) + " from the front end", "from the coil"))
    CUT.append(("A16", "C220 x 70 x 20 x 2.5, rolled from the 400 coil", X1 - XT, n("ep"), "Edge purlins L1, L8, no holes: they sit on the base edge purlins, screwed down at 600", "from the coil"))
    for i, ((L, cope), q) in enumerate(sorted(nogs.items(), key=lambda kv: (-kv[0][0], kv[0][1]))):
        CUT.append((f"A6{chr(97 + i)}", "C220 x 70 x 20 x 2.5 (no holes)", L, q, f"Noggin, {cope}. Measure web to web on site and cut 6 short", "from the coil, plus one 6 m spare" if i == 0 else ""))
    CUT.append(("A7", "50 x 50, 3 mm strip folded", NOG_CLEAT["L"], n("ncl"), "Noggin cleats, one each end (none at the edge purlins on the rear closer); 4.5 pilot holes 32 from the heel, two per leg", "in-house, your 3 mm"))
    CUT.append(("A17", "50 x 50, 3 mm strip folded", CORNER["ledge"]["y1"] - CORNER["ledge"]["y0"], n("cpl"), "Corner cover ledges on the front closer, one each side of the apron", "in-house, your 3 mm"))
    def rows_(mk, sec, d, use, first=""):
        for i, (L, q) in enumerate(sorted(d.items(), reverse=True)):
            CUT.append((f"{mk}{"abdefgh"[i] if mk[-1].isdigit() and len(d) > 1 else ''}", sec, L, q, use, first if i == 0 else ""))
    rows_("A8", f"{BASE_W} x {BASE_T} flat", hot, f"Hot V rail base bar. Middle hole round {FIX_HOLE}, the rest {HOT_SLOT[1]} x {HOT_SLOT[0]} slots, {BASE_BOLT_Y - BASE_Y0} in from the web-side edge", f"{nb['A8']} x 6 m, with A8c")
    rows_("A8c", f"{BASE_W} x {BASE_T} flat", cold_bp, f"Apron V rail base bar. Round {FIX_HOLE} holes")
    rows_("A9", f"{VLEG} x {VLEG} x {VT} angle", vr, "Hot V lane rail, square ends, stitch welded to its base bar", f"{nb['A9']} x 6 m, with A9c")
    rows_("A9c", f"{VLEG} x {VLEG} x {VT} angle", cold_vr, "Apron V lane rail")
    rows_("A13", f"{RUNNER['w']} x 2.5 strip from the coil", {L: 2 * q for L, q in runs.items()}, f"V rail packers, two strips a bar, {RIV_CLR} holes at the bolt centres", "in-house, your 2.5 coil")
    rows_("A13c", f"{RUNNER['w']} x 2.5 strip from the coil", {L: 2 * q for L, q in cold_run.items()}, f"Apron V rail packers, two strips, {RIV_CLR} holes")
    rows_("A19", f"{FRW} x {FRT} flat", box_len("fr"), f"Flat lane rail: five holes {F_BOLT_DX} apart, {FRW / 2 + F_BOLT_Y:g} in from the web-side edge; middle 11 round, the rest {F_SLOT[1]} x {F_SLOT[0]} slots, all countersunk 20", f"{nb['A19']} x 6 m, with A19c")
    rows_("A19c", f"{FRW} x {FRT} flat", box_len("frc"), "Apron flat lane rail: three 11 holes 230 apart, countersunk 20")
    rows_("A21", f"{FPK['w']} x {FPK['h']} channel, 3 mm strip folded", box_len("fch"), f"Flat rail channel, holes as its rail, {F_BOLT_Y - FPK['y0']} in from the web-side edge, not countersunk", "in-house, your 3 mm")
    rows_("A21c", f"{FPK['w']} x {FPK['h']} channel, 3 mm strip folded", box_len("fchc"), "Apron flat rail channel, three 11 holes", "in-house, your 3 mm")
    rows_("A20", f"{XR['w']} x {XR['t']} flat", box_len("xr"), f"Transfer car cross rails: eleven M6 countersunk holes, {XR['sx']} either side of the centre line in turn; the middle one round 6.6, ten slotted 6.6 x 12", f"{nb['A20']} x 6 m")
    CUT.append(("A10", f"{STOP['a']} x {STOP['b']} x {STOP['t']} angle", STOP["z1"] - STOP["z0"], n("stop"), f"End stop posts: four 18 holes in the {STOP['a']} leg; the {STOP['b']} leg cut away for the bottom {STOP['cut'] - STOP['z0']}. Both the same hand: heel on the right, seen from the outside of the {STOP['a']} leg", "from the booth's spare 150 x 75 x 10 bar"))
    CUT.append(("A12", "50 x 50, 3 mm strip folded", stf_L, n("stf"), "Door-post stiffeners inside the x = 0 noggins; cut to the clear height measured in the first rolled pieces, heel sniped 8 x 8; three 4.5 pilot holes in one leg; handed", "in-house, your 3 mm"))
    CUT.append(("A18", "25 x 25, 3 mm strip folded", round(BEAR["L"]), n("bsc") + n("bsl"), f"Bearing stiffeners at the front end: {n('bsl')} inside the rail purlins over C1's web, {n('bsc')} inside C1 under the rail purlin webs; cut to the clear height measured in the first rolled pieces, heel sniped 8 x 8; three 4.5 pilot holes in one leg; handed, two hole patterns (C1 and RP)", "in-house, your 3 mm"))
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
    PANROWS = []
    PAN_MARK, _c = {}, {}
    for key in sorted(pans, key=lambda k: (k[2], -k[0], -k[1], k[3])):          # runs 2 to 4: S3 (wide), S4, S7; outer runs S5a, S5, S6
        w, L, up, notch = key
        base = ("S5a" if notch else "S5" if L == PAN_L else "S6") if up else {round(PANS[3][1] - PANS[3][0]): "S3", round(PANS[1][1] - PANS[1][0]): "S4", round(PANS[2][1] - PANS[2][0]): "S7"}[w]
        _c[base] = _c.get(base, 0) + 1
        PAN_MARK[key] = f"{base}-{_c[base]}"
    for (w, L, up, notch), q in sorted(pans.items(), key=lambda kv: (-kv[0][0], -kv[0][1], kv[0][3])):
        mk = PAN_MARK[(w, L, up, notch)]
        full = up and L == PAN_L
        blank = w + PAN_UP - BEND_DED if up else w
        desc = f"{w} wide" + (f" + {PAN_UP} upstand (blank about {blank:.0f})" if up else "") + f" x {L}"
        if notch:
            tg = PAN_NOTCH["y"] - (PAN_OUT - w)
            desc += (f"; at the door end notch the flat blank {PAN_NOTCH['x'] - PANX0:.0f} along by {blank - tg:.0f} across from the upstand edge, "
                     f"leaving a {tg:.0f} tongue, R10 inside corner, before folding")
        if L == round(PANX1 - PAN_X[-1][0]) and not up and w != round(PANS[3][1] - PANS[3][0]):
            desc += f"; notched {STOP['a'] + 6} x {STOP['t'] + 8} in the rail-side edge for the end stop, starting {STOP['x'] - 3 - PAN_X[-1][0]:g} from the front end"
        if full:
            desc += f"; rear corner of the blank notched {PAN_LAP} x {blank - (w - PAN_LAP_TRIM):.0f} at the upstand edge (lap)"
        use = "Floor pan" + (", outer run" if up else "") + (", first piece" if notch else "") + ("" if full or not up else ", rear piece" if up else "")
        SHEET.append((mk, "3 mm sheet, yours", desc, q, use))
        PANROWS.append((round(blank), L, q))
    pan_pieces = [(w, L) for (w, L, q) in PANROWS for _ in range(q)]
    pan_nest = {f"{W_} x {L_}": len(nest_sheets(pan_pieces, W_, L_)) for W_, L_ in ((1250, 3000), (1500, 3000))}
    chq = {}
    for p in by.get("chq", []):
        b = p["b"][0]; key = (round(b[3] - b[2]), round(b[1] - b[0])); chq[key] = chq.get(key, 0) + 1
    tc = TCOVER
    SHEET.append(("S9b", "6 mm chequer plate", f"{tc['y1'] - tc['y0']:.0f} x {tc['x1'] - tc['x0']:.0f}, {len(tc['sy']) + len(tc['sa'])} holes 6.5 dia", n("tcv"),
                  "Threshold covers in front of the wall beside the doors"))
    SHEET.append(("S9a", "3 mm sheet, yours, two layers each", f"{CORNER['y1'] - CORNER['y0']:.0f} x {CORNER['x1'] - CORNER['x0']:.0f}, {n('cpcs') // n('cpc')} holes 6.5 dia", n("cpc"),
                  "Corner covers beside the apron, at cross purlin level"))
    SHEET.append(("S9", "3 mm sheet, yours", ", ".join(f"{w} x {L} ({q} off)" for (w, L), q in chq.items()) + f", {n('cs') // sum(chq.values())} holes 6.5 dia each", sum(chq.values()), "Apron plates between and beside the rails"))
    fl = FLASH
    fls_L = sorted({round(p["b"][0][1] - p["b"][0][0]) for p in by.get("fls", [])})
    g_side = fl["up"] + fl["top"] + fl["down"] + fl["hem"]
    SHEET.append(("S10", f"0.55 galv flashing, girth {g_side:.0f}", f"{' / '.join(str(L) for L in fls_L)} long: 100 up, 25 across, {fl['down']:.0f} down, 10 hem", n("fls"),
                  "Side edge flashing over the open sides of the edge purlin and the base edge purlin, to 2 below the base frame, lapped 100, screwed to the edge purlin's top and bottom lips and the base edge purlin's bottom lip"))
    SHEET.append(("S10a", f"0.55 galv flashing, girth {fl['top'] + Z_C + 2 + fl['hem']:.0f}", f"{XT - X0:.0f} long: 25 across, {Z_C + 2:.0f} down, 10 hem", n("fla"),
                  "Apron edge flashing over the base edge purlin in front of the box, screwed to its top and bottom lips"))
    SHEET.append(("S11", f"0.55 galv flashing, girth {fl['up'] + fl['down_r'] + fl['hem']:.0f}", f"{2 * EDGE + 2 * fl['ret']:.0f} long incl. 2 x {fl['ret']} returns: 100 up, {fl['down_r']:.0f} down, 10 hem", n("flr"), f"Rear edge flashing, down over C21 to {Z_P - fl['down_r']:.0f} above the bottom of the base frame (it moves with the purlins, so it stays off the slab), screwed to the rear closer only"))
    trk = {}
    for p in by.get("trk", []):
        lab = p["l"].split(",")[0]
        L = round(max(b[1] - b[0] for b in p["b"]) if "Side" in lab else max(b[3] - b[2] for b in p["b"]))
        trk[(lab, L)] = trk.get((lab, L), 0) + 1
    trk_total = sum(L * q for (lab, L), q in trk.items())
    trkf_L = round(max(abs(p["b"][0][3] - p["b"][0][2]) for p in by.get("trkf", [])))
    SHEET.append(("S12", "1.2 galv folded U, 52 inside x 40 legs (girth about 135)", ", ".join(f"{lab.lower()} {L} ({q} off)" for (lab, L), q in sorted(trk.items(), key=lambda kv: -kv[0][1])), sum(trk.values()),
                  f"Wall base track, {trk_total / 1000:.1f} m. Side tracks: inner leg cut away for x < {TRACK['cut0']} and x > " + f"{TRACK['cut1']:,}".replace(",", " ")))
    SHEET.append(("S12f", f"{TRACK_F['t']:g} galv folded U, 52 inside x 40 legs (girth about 135)", f"front wall track {trkf_L} ({len(by.get('trkf', []))} off)",
                  len(by.get("trkf", [])), "Front wall tracks beside the doors, on the x = 0 noggin: the oven's fixed point"))
    # insulation
    pieces = []
    for k in ("wool1", "wool2"):
        for p in by.get(k, []):
            b = p["b"][0]; pieces.append(((b[1] - b[0]), (b[3] - b[2])))
    area = sum(L * W_ for L, W_ in pieces) / 1e6
    slabs1 = slabs2 = slab_count()                 # the same lanes in both layers
    slabs = slabs1 + slabs2
    soft_m = db.types[db.tix["soft"]]["len"] / 1000
    gsk_m = db.types[db.tix["gsk"]]["len"] / 1000
    lanes = ", ".join(f"{w:.0f}" for w in sorted({round(yb - ya) for j, ya, yb, s in wool_bays()}))
    INSUL = [("N1", f"Rockwool slab {SLAB['T']} mm, 140 kg/m3 or denser, {SLAB['L']} x {SLAB['W']} (layer 1)", f"{slabs1} slabs", f"Bays {lanes} wide, cut lane by lane: bays just over 600 from slabs cut across (no slivers), their offcuts for the narrow bays; 2 or 3 slabs for end trims. Cut square: tight to the web on the closed side, tight to the lips on the open side; notch round each crossing cleat"),
             ("N1b", f"Rockwool slab {SLAB2['T']} mm, 140 kg/m3 or denser, {SLAB2['L']} x {SLAB2['W']} (layer 2)", f"{slabs2} slabs", f"The same lanes, joints staggered 600 from layer 1. The floor pans lie on it: rasp it flush with the purlin tops (0 to 2 below, never proud). No {SLAB2['T']}? Two of {SLAB['T']} plus a 25 layer, rasped flush"),
             ("N2", "Soft stone-wool roll, unfaced, 50 mm, about 40 kg/m3", f"{math.ceil(soft_m * 0.44 * 1.1)} m2", f"Fill inside every purlin and noggin: {soft_m:.0f} m of C, cut 220 wide, folded double, cut round the nuts and stiffeners"),
             ("N3", "Glass-fibre gasket tape 50 x 3, rated 550 C or more", f"{math.ceil(gsk_m * 1.1 / 5) * 5} m", f"Under every wall panel, inside the track: {gsk_m:.1f} m")]
    # fixings
    m16 = n("cb") + n("ecb") + n("pb") + n("pbw") + n("stb")
    FIX = [("F1", "M16 x 35 bolt, galv (grade 4.6 or 8.8), normal nut", m16, f"Cleats to the cross purlins ({n('cb')}), top purlins to their cleats ({n('pb') + n('pbw')}), edge brackets ({n('ecb')}), end stops ({n('stb')}). All done up tight"),
           ("F1a", "M16 flat washer 34 OD x 3", 2 * m16 - n("slv"), "Under every head and nut, except under the heads of the sliding bolts"),
           ("F1w", "M16 oversize washer 50 OD x 3", n("slv"), "Under the head of each sliding bolt, on the sleeve: spans the 28 slot"),
           ("F1t", f"Sleeve {SLEEVE_X['od']} OD x 3.2 wall (DN20 CHS), {SLEEVE_X['L']} long, ends square and deburred", n("slv"), "In the slot of each sliding cleat, standing on the purlin web"),
           ("F3a", "12-24 x 25 wafer-head self-drilling screw, #5 point", n("cs") + n("nso") + n("nps") + n("tcs") + n("cpcs") + n("tsfa"), f"Apron plates ({n('cs')}), cleat screws driven from outside ({n('nso')}), apron front noggin to C1 ({n('nps')}), threshold covers ({n('tcs')}), corner covers ({n('cpcs')}), front wall tracks to the noggin ({n('tsfa')})"),
           ("F3b", "10g-16 x 16 wafer-head self-drilling screw, #3 point", n("ss") + n("tsf"), f"Strips to the cross purlins ({n('ss')}), wall track to the floor ({n('tsf')}); stacks 3.7"),
           ("F3c", "12-24 x 25 hex self-drilling screw, #5 point", n("ns") + n("eps") + n("fxs") + n("bsls") + n("bscs") + n("cpls"), f"Noggin cleats (2 per leg, 32 from the heel) and door-post stiffeners (3 each), {n('ns')}; edge purlins down to the base edge purlins at 600, {n('eps')}; top purlins down to C1 and C2 at the fixed crossings (2 each), {n('fxs')}; bearing stiffeners at the front end (3 each), {n('bsls') + n('bscs')}; corner cover ledges (3 each), {n('cpls')}"),
           ("F3e", "12-24 x 32 hex self-drilling screw, #5 point", n("ns3"), "Back-to-back cleats: through cleat, purlin web and cleat, from one side"),
           ("F3f", "10g-16 x 16 hex self-drilling screw", n("tsl"), "Wall track legs into the panels, edge flashings to the purlin lips, rear flashing to the rear closer web"),
           ("F5", "M10 x 40 bolt 8.8 + 30 OD x 3 washer + M10 steel rivnut (knurled, open end)", n("rn") + n("rns") + n("rnc"), f"V rail base bars, {BASE_BOLT_Y} off the rail line on the flange side; high-temperature threadlocker (230 C or more), about 25 Nm"),
           ("F5s", f"Sleeve 16 OD x 11 ID x {SLEEVE['L']:g} long (steel tube), ends square", n("rns"), "In the 17 x 30 slots of the hot base bars, standing on the rivnut head"),
           ("F9", "M6 x 16 countersunk socket screw + countersunk-head M6 steel rivnut", n("xrs"), "Transfer car cross rails to their noggins, eleven a rail, heads flush"),
           ("F10", "M10 x 50 countersunk socket screw + M10 steel rivnut (knurled, open end)", n("frb") + n("frbc"), "Flat lane rail and its channel to the purlin, heads flush; high-temperature threadlocker"),
           ("F7", f"Steel pack 75 x 75 (plates {_plates()} mm)", n("shim"), "Under each cross purlin at every top purlin line inside the edges, and under the base edge purlins at every cross purlin. At most six plates per pack. Plate quantities from the slab survey, plus 15 %"),
           ("F8", "High-temp silicone, 260 C+", "4 tubes", "Only where nothing moves, and only outside: the front tracks' outer legs to the front panels, the side flashing laps. Never inside the oven or between the pans and the walls: silicone craters powder coat")]
    n_outer = sum(q for (w, L, up, notch), q in pans.items() if up)
    chq_pieces = [(round(b[0][3] - b[0][2]), round(b[0][1] - b[0][0])) for k in ("tcv",) for p in by.get(k, []) for b in [p["b"]]]
    chq_sheets = shelf_sheets(chq_pieces, 1200, 2400)
    ORDER = [("C220 x 70 x 20 x 2.5 off your 400 x 2.5 coil (cross purlins, base edge purlins, top purlins, noggins and a 6 m spare), m", round(coil_m)),
             ("  that is about this much coil, kg (7.85 kg/m)", round(coil_m * 7.85)),
             ("Brackets A2, A3, A7, A12, A15, A17 and A18: folded in-house from your 3 mm strip, to the files in brackets-dxf", n("xcf") + n("xcs") + n("ncl") + n("stf") + n("ecl") + n("bsc") + n("bsl") + n("cpl")),
             (f"End stops A10: from the booth's spare 150 x 75 x 10 angle, mm in all (check there is enough)", 2 * (STOP["z1"] - STOP["z0"]) + 10),
             (f"26.9 x 3.2 CHS (DN20), one 1.5 m length (sleeves, {n('slv')} x {SLEEVE_X['L']:g} plus cuts)", 1),
             (f"{BASE_W} x {BASE_T} flat x 6 m (V rail base bars)", nb["A8"]), (f"{VLEG} x {VLEG} x {VT} angle x 6 m (V rail)", nb["A9"]),
             (f"{FRW} x {FRT} flat x 6 m (flat rail)", nb["A19"]), (f"{XR['w']} x {XR['t']} flat x 6 m (cross rails)", nb["A20"]),
             (f"Pack plates 75 x 75, {_plates()} mm, sheared from your offcuts", "from the slab survey"),
             ("Finish: nothing is hot-dip galvanised. After cutting, holing and welding, you coat the bare steel parts yourselves (spray or similar); a coating on parts inside the hot box must be rated 200 °C or more: " + ", ".join(sorted({T["mk"].rstrip("abcdefghijklmnopqrstuvwxyz") for T in db.types
                if T["mk"] and T["mk"][0] == "A" and "C220" not in T["n"]}, key=lambda m: int(m[1:]))) + ", the covers, pans and the pack plates", "all"),
             ("1.2 galv sheet 1250 x 3000 (strips)", strip_sheets),
             ("3 mm sheet 1250 x 3000 (pans), yours", pan_nest["1250 x 3000"]), ("or 3 mm sheet 1500 x 3000 (pans), yours", pan_nest["1500 x 3000"]),
             ("6 mm chequer plate offcut, about 600 x 500 (the two threshold covers)", 1), (f"Rockwool slab {SLAB['L']} x {SLAB['W']} x {SLAB['T']} (layer 1)", slabs1),
             (f"Rockwool slab {SLAB2['L']} x {SLAB2['W']} x {SLAB2['T']} (layer 2)", slabs2), ("Soft stone-wool roll 50 mm, m2", math.ceil(soft_m * 0.44 * 1.1)),
             (f"Wall base track S12, 1.2 galv U, folded in 6 m lengths: order once RDM answers hold point {HP['rdm']}", math.ceil(trk_total / 5800) + 1),
             (f"Front wall tracks S12f, 2.5 galv U, 52 inside, 40 legs, {trkf_L} long, folded: order once RDM answers hold point {HP['rdm']}", n("trkf")),
             ("Side flashing S10, 0.55 galv, folded 6 m lengths", n("fls")), ("Apron flashing S10a, 0.55 galv, folded 0.5 m lengths", n("fla")),
             ("Rear flashing S11, 0.55 galv, folded 4.5 m length", n("flr")),
             ("Glass-fibre gasket tape 50 x 3, m", math.ceil(gsk_m * 1.1 / 5) * 5),
             (f"Fold the {n_outer} outer pans (S5, S5a, S6): an {PAN_UP} upstand on 2 990 x 3 needs a 3 m press brake; cut and notch them once RDM answers hold point {HP['rdm']}", n_outer),
             ("Construction adhesive, cartridges (a dab under every pack)", 3),
             ("High-temperature threadlocker, 230 C or more, bottles (rail bolts)", 1),
             ("HOT SURFACE labels (front closer, both sides of the doors, and each apron rail)", 2 + len(VR)),
             ("Spare self-drilling screws: 10 % of each of F3a to F3f, rounded up to whole boxes", "10 %"),
             ("Spare M16 sets (bolt, two washers, nut)", 20), ("Spare sleeves F1t and 50 OD washers", 10), ("Spare M10 rivnuts", 10), ("Spare M6 countersunk rivnuts", 6)]
    TOOLS = [("Right-angle drill, or a right-angle head no more than 75 long, 1/4 hex", "edge purlin screws inside the C, noggin cleat screws in the narrow bays, apron front noggin screws into C1, fixed-crossing screws at C1 and C2"),
             ("Stubby magnetic 5/16 setters, no more than 30 long", "3"),
             ("Hex extensions 150 and 250", "strip screws in the narrow bays, from above"),
             ("24 ring spanners and 1/2 drive 24 sockets", "2 of each: M16 nuts inside the C, reached between the lips"),
             ("Podgers, 16", "2"),
             (f"Heavy-duty M10 steel rivnut tool and a {RIVNUT_HOLE:g} drill (or the rivnut maker's size)", "1"),
             ("Torque wrench 0 to 60 Nm", "1: rail bolts"),
             ("Feeler gauge 0.3", "1: the sliding crossings at closing up, and the V rail bolts"),
             ("Laser or water level, 20 m steel tape, string line", "1 each"),
             ("Ratchet strap, 12 m or more", "1: pulling the frame square"),
             ("Quick-grip clamps", "2: a rail to its rail purlin's top flange while you mark its rivnuts"),
             ("Crawl boards: 19 ply 2 400 x 600, or 2.4 m planks", "4: from phase 4 on, kneel only on boards spanning at least two top purlins")]
    LISTQ = {k: n(k) for k in ("cp", "bep", "ecl", "ecb", "xcf", "xcs", "lp", "wp", "ep", "eps", "nog", "ncl", "stf", "bsc", "bsl", "bpc", "vrc", "stop", "strip", "pan", "pann",
                               "chq", "cpc", "cpl", "cpcs", "cpls", "tcv", "tcs", "cb", "pb", "pbw", "fxs", "bscs", "bsls", "slv", "ss", "cs", "ns", "ns3", "nso", "nps", "rn", "rns", "rnc", "shim",
                               "run", "runc", "fr", "frc", "fch", "fchc", "frb", "frbc", "xr", "xrs", "stb", "trk", "trkf", "tsf", "tsfa", "tsl", "fls", "fla", "flr")}
    LISTQ.update(bp=sum(hot.values()), vr=sum(vr.values()))
    ORDERD = dict(ORDER)
    return dict(CUT=CUT, SHEET=SHEET, INSUL=INSUL, FIX=FIX, ORDER=ORDER, ORDERD=ORDERD, TOOLS=TOOLS, LISTQ=LISTQ, slabs=slabs, slabs1=slabs1, slabs2=slabs2, area=area, pan_nest=pan_nest, bars=nb,
                strip_sheets=strip_sheets, coil_m=coil_m)


# ---------------------------------------------------------------- site rules: (phase, text); the documents print them in their phases
def site_rules():
    nut = 14                                         # half across the corners of an M16 nut, rounded up
    xs_nog = (round(X_FIX + nut), round(CPX[2] - CP_DIR[2] * CL_SLIDE["cold"] - nut))
    return [
        (4, "From here on, kneel or stand only on crawl boards spanning at least two top purlins. A strip, the wool or a single purlin flange will not take "
            f"a person, and the drop is about {round(Z_P - Z_ST, -1):.0f} onto steel edges. Lay the strips from the middle bay outward."),
        (5, f"The two x = 0 noggins between the wall purlins and the outer rail purlins (coped both ends) go in without their cleats: lower each at about 40° "
            f"between x = {_sp(xs_nog[0])} and {_sp(xs_nog[1])}, clear of the leg B nuts, swing it square, then slide the cleats in through the open sides "
            "of the purlins. Screw their noggin legs, and their purlin legs at the wall purlins. At the outer rail purlins the purlin legs take the "
            "back-to-back screws, driven from the wider bay once the middle noggins are in. The door-post stiffeners can go in first."),
        (len(PHASES), "HOT SURFACE at the door threshold: while the oven runs, and for about an hour after, the apron rails and plates run at about 60 to 150 °C and the pan edges "
            "inside the door at about 50 to 140 °C. Put the HOT labels on the front closer and on each apron rail, and wear gloves there."),
        (len(PHASES), "V rail gaps: " + GAP_RULE + " A rack wheel drops up to 11 into an empty gap. If the car is out of the oven, no rack goes past the first gap. Order of work: the car's pack, rev D."),
        (len(PHASES), "Running rule: preheat the oven empty and roll the racks out before you switch off, so no racks sit on the rails while the floor "
            "heats up or cools down. The engineer's hold point explains why."),
    ]


# ---------------------------------------------------------------- hold points: one wording for the plans, the manual and the page
REV_G_PAN = 332.2                    # rev G top of pans: tells RDM how much higher the floor is now


def _sp(v):
    """12000 -> '12 000', -1200 -> '−1 200' (spaced thousands, real minus)."""
    s = f"{v:,.0f}" if abs(v - round(v)) < 1e-9 else f"{v:,.1f}"
    return s.replace(",", " ").replace("-", "−")


HP = dict(owner=1, slab=2, punch=3, rdm=4, square=5, close=6, heat=7, order=8, rack=9, eng=10)     # hold point numbers


def holds(db=None):
    """The hold points as (number, when, text). Each document formats them its own way; every number comes from the model.
    The engineer's is always the last one."""
    db = db or build()
    cnt = {T["key"]: T["count"] for T in db.types}
    rail = " and ".join(f"±{_sp(y)}" for y in sorted({abs(l[0]) for l in LONG if l[4] == "rail"}))
    wall = _sp(max(abs(l[0]) for l in LONG if l[4] == "wall"))
    f3f = sum(1 for p in db.parts if p["l"].startswith("Front track leg screw"))
    stop_top = STOP["z1"]
    fixed = " and ".join(f"C{k + 1}" for k in FIXED_CPS)
    c_fix = f"C{FIXED_CPS[-1] + 1}"
    plates = ", ".join(f"{v:g}" for v in PACK_PLATES[:-1]) + f" and {PACK_PLATES[-1]:g}"
    diag = math.hypot(X1 - X0, 2 * BEP_W)
    acc = (CL_SLIDE["c0"] + 2, math.floor(CL_SLIDE["c1"] - GROW_C20 - 2))
    n_rn = cnt["rn"] + cnt["rns"] + cnt["rnc"] + cnt["frb"] + cnt["frbc"]
    H = HP
    post_s = [s for s in STIFF["y"] if s >= WALL["front_y"][0]]           # stiffeners under the front wall line
    post_in = min(STIFF["y"]) - STIFF["leg"]                             # how far in a post can stand if the pan notch moves
    apron = max(b[5] for p in db.parts if p["t"] == db.tix["chq"] for b in p["b"]) + SHIM   # apron top above the slab
    return [
        (H["owner"], "before anything is rolled and punched",
         f"Your rack wheel gauge and wheel loads, the wheel OD and groove-root diameter, the rack mass and push speed, how close two wheels on one rail can come "
         f"(two racks back to back count), and RDM's side wall line. The racks reach the apron rails, about {Z_V + SHIM:.0f} above the slab, on the booth "
         f"floor's oven lane: its V rail ({V_LANE} right of the oven centreline, looking in) and flat rail ({_sp(F_LANE)} right) meet the apron rails at x = {_sp(X0)} level (V apex {Z_V:.0f}, flat top {Z_F:g} above the packs) and in line, both within 1, with a 12 gap; "
         f"and no booth rail inside the door swing stands higher than the apron apex. The rails suit rack rev B's wheels: V wheel 125 with a 90° groove 20 deep, 50 wide; flat wheel 125 tread, 100 between flanges 10 deep. Measure the first ones. The punched holes fix the rail purlin webs at y = {rail} and the wall purlin webs at ±{wall}, under the "
         f"outside face of RDM's side walls (|y| {_sp(WALL['side'][0])} to {_sp(WALL['side'][1])}), so settle these before you punch. My rough checks allow "
         f"about 1 t per wheel, and racks of up to 4 t pushed at no more than 0.3 m/s (a slow walk; a powered tug must be speed-limited). The wheel size sets the end stops: the stop top ({stop_top:.0f}) must stand at least 10 above the wheel axle."),
        (H["slab"], "slab, before phase 1",
         f"Survey the slab under the floor (x = {_sp(X0)} to {_sp(X1)}, |y| up to {_sp(EDGE)}) before any pack goes down. Chalk the frame outline and "
         f"the web lines first, to find the {cnt['shim']} pack spots. Then: its thickness and strength from 2 cores, one mid-slab and one at a joint or "
         f"edge, and whether there is a damp-proof membrane; a plan of every joint, saw cut and crack with the pack spots on it; levels at every pack "
         f"spot, and at 300 centres along the flashing lines (grind any bump that would come within 2 of a hem). "
         f"Pick a datum spot for a {SHIM:g} pack: a spot up to {SHIM - PACK_MIN:g} higher takes a thinner pack (down to {PACK_MIN:g}) and anything "
         f"higher is ground; a spot up to {PACK_MAX - SHIM:g} lower takes a thicker one (up to {PACK_MAX:g}); any lower, stop and ask. Write each pack size in the pack table on the plans and order the plates from it. Send the survey and your rack data (hold point {H['owner']}) to the engineer (hold point {H['eng']}): they need them before you roll the rest of the purlins."),
        (H["punch"], "first pieces off the roll-former, before you roll the rest",
         f"Roll and punch one rail purlin (A4) and one base edge purlin (A14). Lay them side by side, webs up, front ends flush. At {fixed} their hole pairs "
         f"line up within 1; at C3 to C20 the A4 pair sits {CL_SLIDE['cold'] - CL['g']} further back, within 3. Check a wall purlin (A5) the same way, its "
         f"front end {XT - X0} back. Out? Fix the length setting and try again. Paint FRONT on the front end of every A4, A5 and A14 as it comes off: a "
         f"right-hand piece is the same part turned upside down, never end for end. Measure the clear height between the flanges inside the A4 and write it down: the A12 and A18 stiffeners are cut to it (about {BEAR['L']:.0f}). Measure the inside radius of a web-to-flange bend on an offcut and "
         f"send it to the engineer (hold point {H['eng']}): they sign off before you roll the rest."),
        (H["rdm"], "RDM doors and walls, before phase 5",
         f"Door posts: each stands on the front wall line (|y| {_sp(WALL['front_y'][0])} to {_sp(WALL['front_y'][1])}) over a stiffener ("
         f"{' or '.join(_sp(s) for s in post_s)} out from the centreline); one further in (down to {_sp(post_in)}) moves the pan notch and the front track, so say "
         f"so before the pans are cut. Doors: the rails run under the whole swing, {Z_V - Z_WALL:.1f} above the wall underside, so the door bottoms clear them by "
         f"at least {DOOR_CLR} ({Z_V + DOOR_CLR:.0f} above the packs); seal the {Z_V + DOOR_CLR - Z_PAN:.0f} gap to the pans with a flexible skirt on each leaf "
         f"(PTFE-coated glass-fibre cloth, 260 °C or more, slit over each rail; not silicone, which craters powder coat) or RDM's own sill, not a drop seal or a short brush. The door weight. "
         f"RDM's own floor channel? It would replace our tracks. Front wall: the oven's fixed point. The side and rear walls drag on their gaskets as the floor "
         f"grows and shrinks, up to about 10 kN along the oven, both ways every heat cycle, so the front wall stands in a 2.5 track (S12f) whose legs bear on "
         f"the panels, {Z_WALL_F - Z_WALL:.1f} higher than the side walls: OK? If not, RDM restrains the front wall for ±10 kN. The panel skins: what are they, "
         f"and may we screw into them? The side and rear walls slide 10 to 20 a cycle on their gaskets: OK? The floor is about {round(Z_PAN - REV_G_PAN)} "
         f"higher than the first drawings RDM saw: rail tops about {Z_V:.0f} above the packs, wall tops about {_sp(round(Z_WALL + WALL['H'] + SHIM, -1))} above the slab."),
        (H["square"], "frame square and level, before phase 4",
         f"Before any strip goes down, because after that the packs and the leg A bolts are out of reach. Square: the two diagonals between the web backs "
         f"of the base edge purlins at their ends (x = {_sp(X0)} and {_sp(X1)}, y = ±{_sp(BEP_W)}), equal within {SQUARE_TOL}, about {_sp(round(diag))} each. Set them "
         f"before the {cnt['ecb']} edge bracket bolts are tight and check again now; pull it square with a ratchet strap corner to corner. Level: cross "
         f"purlin tops within ±{LEVEL_TOL} over 12 m, rail purlin tops within ±{RAIL_LEVEL_TOL:g} of the level line at every crossing. Every pack in full "
         f"bearing, at most {PACK_MAX_PLATES} plates, glued. All {cnt['ecb']} edge bracket bolts and {cnt['cb']} leg A bolts tight and paint-marked."),
        (H["close"], "closing up, before phase 6",
         f"Before the wool goes in. All {cnt['pb'] + cnt['pbw']} leg B bolts tight and paint-marked; at each sliding crossing the nut is tight on the sleeve "
         f"and a 0.3 feeler passes between the cleat and the 50 OD washer. Measure each sliding bolt's centre from the heel of its cleat and write it down: "
         f"{acc[0]} to {acc[1]} is right; outside that, stop and ask. All {cnt['fxs']} fixed-crossing screws in. All {n_rn} rivnuts set."),
        (H["heat"], "RDM, before the first heat-up",
         "Is the oven rated for 180 °C? RDM's drawing says 30–80 °C, so confirm the seals, fans and controls. And its fume exhaust: ask for the bleed rate and "
         "whether it can be throttled. At full flow the 70 kW heater may not reach 180 °C."),
        (H["order"], "when ordering",
         f"Gasket rated 550 °C or more. Rail bolt threadlocker rated 230 °C or more. M16 × {BOLT_L} galv bolts, grade 4.6 or 8.8, with normal nuts. "
         f"F3c 12-24 × {NS_L} hex with a #5 point. Rockwool slab thickness tolerance −1/+3 (EN 13162 T5) or tighter. Pack plates of {plates} by thickness "
         "from the slab survey, plus 15 %. Every cut, holed or welded steel part (angles, flats, plates, rails, stops, covers and pack "
         "plates) comes bare, not galvanised: you coat the bare steel parts yourselves (spray or similar); a coating on parts inside the hot box must be rated 200 °C or more."),
        (H["rack"], f"first rack, before the roll test in phase {next(i + 1 for i, p in enumerate(PHASES) if 'roll test' in p)}",
         f"No rack goes on the rails until the booth floor's rails are joined and have their own end stops; until then bar off the apron front (a temporary rail stop needs the "
         f"engineer). The corner covers are on. A step onto the apron, about {apron:.0f} above the slab (3 risers of about "
         f"{apron / 3:.0f}, at most {RISER_MAX}; treads 280 or more), stands outside the door swing. The buffers are on the end stops. Paint "
         f"witness marks on the slab at the four corners of the base frame and read them monthly for the first year: more than {MOVE_MAX} of movement, stop "
         f"and call the engineer."),
        (H["eng"], "engineer, before you roll the rest of the purlins and before loading racks",
         f"This is a concept design with rough hand checks, good to about 1 t per wheel. Have it signed off with your real rack data (hold point {H['owner']}). "
         f"The engineer checks: (1) the {PT:g} webs and flanges where each top purlin sits straight on a cross purlin, with no plate between: one wheel, and "
         f"two wheels within about 450 of one crossing (racks back to back), using the bend radius from hold point {H['punch']}. A rough guide: it passes "
         "with a bend radius of 2.5 or less; 3.75 or less if no two wheels on a rail come within 300; 5 or less if they stay 600 apart. If not: bumpers on "
         "the racks that keep wheels on a rail 600 apart (the cheapest), or proof-load one crossing made from two 600 offcuts to 1.5 × the biggest wheel "
         "reaction (no fold, under 2 set), or stiffeners at the crossings where racks park. The rail purlins' cut ends over C1 already have A18 bearing "
         f"stiffeners; where a crossing falls short (C21, under the rear ends, is the next closest), the engineer details stiffeners like them for it (a top purlin slides up to {GROW_C20:.0f} over its cross purlin when hot). (2) The fixed point, {c_fix} ({fixed.split(' and ')[0]} adds little along the oven): the {cnt['xcf']} fixed cleats and "
         f"{cnt['fxs']} fixed-crossing screws hold 0.3 to 0.5 × the sum of every support force on a purlin, not just its weight. A hot purlin bows and "
         "presses hard on its end crossings: about 10 kN a rail purlin with no racks, 15 kN at the first heat-up, plus the wheel loads. Check both ways: "
         f"as the floor heats, the top purlins push {c_fix} toward the door and the strips pull it back; as it cools, they pull {c_fix} toward the rear and "
         f"the strips can't push, so only {c_fix}'s own packs and the base edge purlins hold it (through the cross purlins bending sideways, which is soft at "
         f"the rail lines). Check the wall purlins "
         f"too, with the gasket drag and the front wall (hold point {H['rdm']}). The simplest fix if it is short is the running rule: preheat the oven "
         f"empty and roll the racks out before you switch off. If that rule can't be kept, the engineer designs a horizontal brace in the "
         f"{fixed.split(' and ')[0]}–{c_fix} bay. (3) The end stops: a buffer on each stop face or on each rack (a steel spring, or a rubber rated "
         "for 200 °C that is not silicone, such as FKM), so a knock reaches each stop as no more than about 4.5 kN: a spring needs about 40 of stroke for "
         "4 t at 0.3 m/s. Check the stop post, its four M16 bolts and the purlin web for that, and that the last rack in still clears the doors with "
         f"the buffers on. (4) That the floor, which is not fixed to the slab, stays put on its {cnt['shim']} packs under rack pushes and knocks, and what "
         "it does in an earthquake (unanchored, it may slide a few mm): flexible exhaust and power connections (±50) and chocked parked racks, or, where "
         f"the site needs it, four seismic stops at the base edge purlin ends with 10 clear, that never touch in normal use, designed after the slab "
         f"survey and clear of the flashings. (5) The slab, from the survey (hold point {H['slab']}): the engineer accepts it, "
         "limits the wheel loads, or orders pads. Where the slab is under 125 thick or under 25 MPa, or a rail-line pack spot is within 150 of a joint or crack: "
         "saw-cut 500 × 500, break out, recompact and cast a 200 thick pad flush with the slab. Where a pack lands on a working crack, repair the slab. "
         f"(6) The ends of the floor when hot: a rail purlin runs hotter at its top than at its bottom, so it bows and tries to lift off C{FIXED_CPS[-1] + 2} "
         f"and C{len(CPX) - 1}. Nothing holds the cross purlins down, so the last few at each end lift with it, from a few tenths to a few mm depending on how "
         f"much hotter the top flange runs (more at the first heat-up). Check the rail level (±{RAIL_LEVEL_TOL:g}) when hot, and that the packs there don't walk. "
         f"(7) C{len(CPX)}, which has no cleats, takes the biggest press from that bow and the full slide: check the drag and the roll on it both ways "
         f"(its edge brackets hold it, and the strips only while the floor heats). (8) The wall purlins sit under the wall base, not the pans, so they run "
         f"cooler and grow less than the rail purlins: check the x = {_sp(next(r[0] for r in NOG if r[4] == 'under rear wall'))} noggin and the rear closer's cleats for the difference at the rear (a few mm). (9) The rails: the four cross rails on their noggin flanges under the loaded transfer car, the V and flat rails' bolts, the car's fillers standing on the cross rails on two 3 mm edges, and the 3 mm folded cleats in place of 6."),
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
