"""Full part database for the oven floor: every plate, section, cleat, bolt, washer, nut, screw,
rivnut, slot, weld and insulation piece, placed in 3D.  The 3D model, the cutting-list counts and
the clash check all come from here.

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

    def add(self, key, label, boxes=(), cyls=(), prisms=(), length=None, through=()):
        t = self.tix[key]
        self.types[t]["count"] += 1
        if length:
            self.types[t]["len"] += length
        self.parts.append(dict(t=t, l=label, b=[list(b) + ([0] * (7 - len(b))) for b in boxes],
                               c=[list(c) + ([0] * (9 - len(c))) for c in cyls], p=list(prisms), through=list(through)))
        return len(self.parts) - 1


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


def build():
    db = DB()
    # ------------------------------------------------------------ context
    db.T("slab", None, "Concrete slab", "Existing floor. Shown 6 mm below the steel for the shims and grout.", 0, "slab")
    db.add("slab", "", boxes=[bx(-1600, 12100, -3000, 3000, -160, -6)])

    # ------------------------------------------------------------ phase 1: I-beams, anchor tabs, shims
    db.T("hb", "A1", "125 × 125 I-beam (yours)", "Along each long side, outer flange edge flush with the platform edge at y = ±2 175. Full 12 000.", 1, "beam")
    db.T("tab", "A11", "Anchor tab 100 × 80 × 10 plate", "Welded to the inner bottom-flange tip of the beam, between two PFCs, so the anchor hole can be drilled straight down. The beam's top flange is directly above its bottom flange, which leaves no room for a drill.", 1, "cleat")
    db.T("anc", "F2", "M12 chemical anchor stud, nut and washer", "Through the anchor tab into the slab. Drill and fix before the sheet goes on.", 1, "bolt")
    db.T("shim", "F7", "Steel shim pack 75 × 75", "Under the beams at each PFC and anchor, and under each PFC at every purlin line. Grout fills the gap afterwards.", 1, "shim")
    hb = HB
    for side, c in (("left (y −)", -BEAM_C), ("right (y +)", BEAM_C)):
        a = hb["b"] / 2
        db.add("hb", f"Beam {side}", boxes=[bx(X0, X1, c - a, c + a, 0, hb["tf"]), bx(X0, X1, c - hb["tw"] / 2, c + hb["tw"] / 2, hb["tf"], hb["h"] - hb["tf"]),
                                            bx(X0, X1, c - a, c + a, hb["h"] - hb["tf"], hb["h"])], length=X1 - X0)
        s = 1 if c > 0 else -1
        inner_tip = c - s * a
        for i in ANCHOR_BAYS:
            xm = PFCX[i] + PFC["b"] + (PFCX[i + 1] - PFCX[i] - PFC["b"]) / 2
            t = ANCHOR_TAB
            y0, y1 = inner_tip - s * t["y"], inner_tip
            db.add("tab", f"Anchor tab, bay {i + 1}, {side}", boxes=[bx(xm - t["x"] / 2, xm + t["x"] / 2, y0, y1, 0, t["t"])])
            ya = inner_tip - s * t["hole_in"]
            cyl = [("z", xm, ya, -55, 6, 110, 18, "bolt", 0), ("z", xm, ya, t["t"] + 6, 6, 12, 18, "bolt", 0)]
            cyl += [("z", xm, ya, t["t"] + 1.25, 12, 2.5, 18, "wash", 0), ("z", xm, ya, t["t"] + 2.5 + 5.4, 10.39, 10.8, 6, "bolt", 0)]
            db.add("anc", f"Anchor, bay {i + 1}, {side}", cyls=cyl, through=["tab", "slab", "shim"])
            db.add("shim", f"Shim at anchor, bay {i + 1}, {side}", boxes=[bx(xm - 37.5, xm + 37.5, c - 37.5, c + 37.5, -6, 0)])

    # ------------------------------------------------------------ phase 2: PFC cross members and cleats
    db.T("pfc", "A2", "125 PFC cross member, cut 4 090", "Between the beams every 600, toes to the rear. C21 is turned round, back flush with the beam ends.", 2, "pfc")
    db.T("cleat", "A3", "PFC end cleat, 150 × 90 × 8 angle, 80 long", "Inside the PFC channel. The 150 leg bolts to the PFC web; the 90 leg bolts to the beam web. 80 long so it clears the root fillets of both sections.", 2, "cleat")
    db.T("cb", "F1", "M12 × 40 bolt, grade 8.8, nut and 2 washers", "PFC end cleats: 2 through the PFC web and 2 through the beam web at each end.", 2, "bolt")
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
                # head on the back of the PFC web, nut inside on the cleat leg
                db.add("cb", f"{name} cleat to PFC web", cyls=bolt_stack("x", (xb, y, 62.5), d, 40, p["tw"] + ct["t"], M12), through=["pfc", "cleat"])
            for zz in CLEAT_BEAM_Z:
                x = xi + d * CLEAT_BEAM_GAUGE
                outer = s * (BEAM_C + HB["tw"] / 2)
                db.add("cb", f"{name} cleat to beam web", cyls=bolt_stack("y", (x, outer, zz), -s, 40, HB["tw"] + ct["t"], M12), through=["hb", "cleat"])
        for y in (-BEAM_C, BEAM_C):
            db.add("shim", f"Shim under beam at {name}", boxes=[bx(xb + d * 32.5 - 37.5, xb + d * 32.5 + 37.5, y - 37.5, y + 37.5, -6, 0)])
        for w, dd, xa, xe, role, t in LONG:
            if role in ("rail", "wall"):
                yc = w + dd * PB_BOLT_Y
                db.add("shim", f"Shim under {name} at purlin line y = {w:g}", boxes=[bx(xb + d * 32.5 - 37.5, xb + d * 32.5 + 37.5, yc - 37.5, yc + 37.5, -6, 0)])

    # ------------------------------------------------------------ phase 3: sheet
    db.T("sheet", "S1", "1.2 mm galv sheet 1 250 × 3 000", "Laid lengthwise. End joints land on the middle of a PFC flange. Side laps 40, clear of every purlin.", 3, "sheet", unit="sheet")
    db.T("sheetc", "S2", "1.2 mm galv sheet, cut", "Cut to width (1 115 or 855) or to length (2 967.5) from 1 250 × 3 000 sheets.", 3, "sheet", unit="sheet")
    db.T("ss", "F3a", "12-24 × 25 wafer-head self-drilling screw", "1.2 sheet to PFC top flange at 300 centres, and to the beam top flange along the edges. Kept clear of the purlin strips.", 3, "screw")
    db.T("st", "F3b", "10g-16 × 16 wafer-head stitching screw", "Sheet side laps at 300 centres.", 3, "screw")
    strips = []
    for w, d, xa, xb_, role, t in LONG:
        strips.append(tuple(sorted((w, w + d * PB))))
    for ri, (ya, yb) in enumerate(SHEET_ROWS):
        z0 = Z_B + (0.25 if ri % 2 else 0)
        for ci, (xa, xe) in enumerate(SHEET_COLS):
            full = abs((yb - ya) - 1250) < 1 and abs((xe - xa) - 3000) < 1
            db.add("sheet" if full else "sheetc", f"Row {ri + 1}, sheet {ci + 1}: {yb - ya:g} × {xe - xa:g}", boxes=[bx(xa, xe, ya, yb, z0, z0 + SHEET_T)])
    joints = [c[0] for c in SHEET_COLS[1:]]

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
                db.add("ss", f"Sheet screw on C{k + 1}", cyls=screw("z", (xr, y, Z_S), -1, 25, 7.5, 2.5, 2.7), through=["sheet", "sheetc", "pfc"])
    for s in (-1, 1):
        for x in range(int(SHEET_X0 + 150), int(X1), 300):
            db.add("ss", "Sheet screw into beam flange", cyls=screw("z", (x, s * 2070, Z_S), -1, 25, 7.5, 2.5, 2.7), through=["sheet", "sheetc", "hb"])
    for (a0, a1), (b0, b1) in zip(SHEET_ROWS[:-1], SHEET_ROWS[1:]):
        ym = (b0 + a1) / 2
        for x in range(int(SHEET_X0 + 150), int(X1), 300):
            db.add("st", "Lap stitch", cyls=screw("z", (x, ym, Z_S + 0.25), -1, 16, 6.5, 2.0, 2.4), through=["sheet", "sheetc"])

    # ------------------------------------------------------------ phases 4 + 5: purlins, bolts, slots, noggins
    db.T("lp", "A4", "Rail purlin C20024, 12 000", "Web on the rail line, so wheel load goes straight down the web into each PFC.", 4, "purl")
    db.T("wp", "A5", "Wall purlin C20019, 11 500", "Web under the outside face of the side wall. The wall panel sits on its top flange.", 5, "purl")
    db.T("ep", "A5", "Edge purlin C20019, 11 500", "Web flush with the outside of the beam. Closes the side of the insulation box.", 5, "purl")
    db.T("pb", "F1", "M12 × 40 bolt, 30 OD washer, washer, lock nut", "Purlin to PFC, through the purlin bottom flange, the sheet and the PFC top flange. Head inside the C; nut under the PFC flange.", 4, "bolt")
    db.T("pbw", "F1", "M12 × 40 bolt, 30 OD washer, washer, lock nut", "Wall purlin to PFC. Same as the rail purlins.", 5, "bolt")
    db.T("slot", None, "14 × 40 slot / 14 hole in the purlin", "Slot along the purlin so it can grow toward the rear. Round hole at C2, the fixed point.", 4, "hole")
    db.T("eb", "F4", "M10 × 40 bolt, nut and washers", "Edge purlin to the beam top flange at 600, nut under the outer half of the flange.", 5, "bolt")
    db.T("nog", "A6", "Noggin C20019", "Between purlin webs, web to web less 6. Coped where it meets the open side of a purlin.", 5, "nog")
    db.T("ncl", "A7", "Noggin cleat 50 × 50 × 3 angle, 150 long", "One each end, 4 screws into the noggin web and 4 into the purlin web.", 5, "cleat")
    db.T("ns", "F3c", "12-24 × 20 hex self-drilling screw", "Noggin cleats: 8 per cleat.", 5, "screw")
    db.T("nps", "F3d", "12-24 × 32 wafer-head self-drilling screw", "Where a noggin sits on a PFC (rows x = -700 and 11 300): through the noggin bottom flange and the sheet into the PFC flange.", 5, "screw")
    for li, (w, d, xa, xe, role, t) in enumerate(LONG):
        key = {"rail": "lp", "wall": "wp", "edge": "ep"}[role]
        db.add(key, f"L{li + 1} at y = {w:g}", boxes=c_section(w, d, xa, xe, Z_S, t), length=xe - xa)
        if role in ("rail", "wall"):
            yb = w + d * PB_BOLT_Y
            for k, (xb, dd) in enumerate(zip(PFCX, PFC_DIR)):
                xc = xb + dd * 32.5
                if xc < xa or xc > xe:
                    continue
                at = (xc, yb, Z_S + t)
                db.add("pb" if role == "rail" else "pbw", f"L{li + 1} to C{k + 1}" + (" (tight: fixed point)" if k == FIXED_PFC else " (slotted, snug)"),
                       cyls=bolt_stack("z", at, -1, 40, t + SHEET_T + PFC["tf"] + 0.25 * 0, M12, head_washer="hw", nut="lock"), through=["lp", "wp", "sheet", "sheetc", "pfc", "slot"])
                if k == FIXED_PFC:
                    db.add("slot", f"L{li + 1} round hole at C2", cyls=[("z", xc, yb, Z_S + t + 0.15, 7, 0.3, 18, "hole", 0)])
                else:
                    db.add("slot", f"L{li + 1} slot at C{k + 1}", boxes=[bx(xc - 20, xc + 20, yb - 7, yb + 7, Z_S + t + 0.05, Z_S + t + 0.35, "hole")])
        if role == "edge":
            yb = w + d * EDGE_BOLT_Y
            for k in range(len(PFCX) - 1):
                xm = PFCX[k] + 300 + 32.5
                if xm < xa or xm > xe:
                    continue
                db.add("eb", f"L{li + 1} to beam flange, bay {k + 1}", cyls=bolt_stack("z", (xm, yb, Z_S + t), -1, 40, t + SHEET_T + HB["tf"], M10), through=["ep", "sheet", "sheetc", "hb"])
    # noggins
    dirs = [l[1] for l in LONG]
    for (xw, fd, i0, i1, nm) in NOG:
        for j in range(i0, i1):
            wa, wb = WEBS[j], WEBS[j + 1]
            da, dbb = dirs[j], dirs[j + 1]
            # face of each neighbouring purlin web that faces the gap
            ta, tb = LONG[j][5], LONG[j + 1][5]
            fa = wa + (ta if da > 0 else 0)
            fb = wb - (tb if dbb < 0 else 0)
            ya, yb = fa + 3, fb - 3
            cope_a, cope_b = da > 0, dbb < 0
            L = yb - ya
            db.add("nog", f"Noggin {nm}, x = {xw:g}, between y = {wa:g} and {wb:g} ({L:.0f} long" +
                   (", coped " + ("both ends" if cope_a and cope_b else ("one end")) if cope_a or cope_b else "") + ")",
                   boxes=c_section_y(xw, fd, ya, yb, Z_S, T_STD, cope_a, cope_b), length=L)
            for k, (xb2, d2) in enumerate(zip(PFCX, PFC_DIR)):
                pa, pe = sorted((xb2, xb2 + d2 * PFC["b"]))
                na, ne = sorted((xw + fd * T_STD, xw + fd * PB))
                if min(pe, ne) - max(pa, pe if False else pa) > 30 and min(pe, ne) - max(na, pa) > 30:
                    xm = (max(na, pa) + min(pe, ne)) / 2
                    f0 = ya + (COPE["back"] if cope_a else 0) + 40
                    f1 = yb - (COPE["back"] if cope_b else 0) - 40
                    cand = [f0, (f0 + f1) / 2, f1] if f1 - f0 > 300 else [(f0 + f1) / 2]
                    for yy in [c for c in cand if abs(c) < PFC_HALF - 20]:
                        db.add("nps", f"Noggin {nm} to C{k + 1}", cyls=screw("z", (xm, yy, Z_S + T_STD), -1, 32, 7.5, 2.5, 2.7), through=["nog", "sheet", "sheetc", "pfc"])
            nc = NOG_CLEAT
            zc0 = Z_S + (PD - nc["L"]) / 2
            for side, yface, sgn in (("a", fa, 1), ("b", fb, -1)):
                xi = xw + fd * T_STD
                legN = bx(xi, xi + fd * nc["t"], yface + sgn * 0, yface + sgn * nc["leg"], zc0, zc0 + nc["L"])
                legP = bx(xi, xi + fd * nc["leg"], yface, yface + sgn * nc["t"], zc0, zc0 + nc["L"])
                db.add("ncl", f"Cleat, noggin {nm} at y = {(wa if side == 'a' else wb):g}", boxes=[legN, legP])
                cy = []
                for zz in (zc0 + 35, zc0 + nc["L"] - 35):
                    for off in (17, 37):
                        cy += screw("x", (xi + fd * nc["t"], yface + sgn * off, zz), -fd, 20, 4.6, 5, 2.7, hexhead=True)
                        cy += screw("y", (xi + fd * off, yface + sgn * nc["t"], zz), -sgn, 20, 4.6, 5, 2.7, hexhead=True)
                for i in range(0, len(cy), 2):
                    db.add("ns", f"Cleat screw, noggin {nm}", cyls=cy[i:i + 2], through=["ncl", "nog", "lp", "wp", "ep"])

    # ------------------------------------------------------------ phase 6: insulation
    db.T("soft", "N2", "Soft stone-wool roll inside the C", "Unfaced loft roll, folded double and pushed in past the lips, before the slab goes down.", 6, "soft", unit="m")
    db.T("wool1", "N1", "Rockwool slab 100 mm, layer 1", "Cut square to fit between purlins: tight to the web on the closed side, tight to the lips on the open side.", 6, "wool", unit="piece")
    db.T("wool2", "N1", "Rockwool slab 100 mm, layer 2", "Joints staggered 600 from layer 1.", 6, "wool", unit="piece")
    for li, (w, d, xa, xe, role, t) in enumerate(LONG):
        x0 = max(xa, XT + T_STD) + 0.5
        y0, y1 = sorted((w + d * (t + 0.5), w + d * (PB - t - 0.5)))
        db.add("soft", f"Inside L{li + 1}", boxes=[bx(x0, xe - T_STD - 0.5, y0, y1, Z_S + t + 0.5, Z_P - t - 0.5)], length=xe - x0)
    for (xw, fd, i0, i1, nm) in NOG:
        if xw < XT:
            continue
        for j in range(i0, i1):
            wa, wb = WEBS[j], WEBS[j + 1]
            x0, x1 = sorted((xw + fd * (T_STD + 0.5), xw + fd * (PB - T_STD - 0.5)))
            db.add("soft", f"Inside noggin {nm}", boxes=[bx(x0, x1, wa + 80, wb - 80, Z_S + 2.5, Z_P - 2.5)], length=abs(wb - wa))
    # gaps across y between purlins
    gaps = []
    for j in range(7):
        wa, da, ta = WEBS[j], dirs[j], LONG[j][5]
        wb, dbb, tb = WEBS[j + 1], dirs[j + 1], LONG[j + 1][5]
        ya = wa + (PB if da > 0 else 0)
        yb = wb - (PB if dbb < 0 else 0)
        gaps.append((j, ya, yb))
    # x segments between noggin rows for each gap
    rows = sorted([(xw, fd, i0, i1) for (xw, fd, i0, i1, nm) in NOG if xw >= XT], key=lambda r: r[0])
    slab_pieces = []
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
        W = yb - ya
        across = [W] if W <= SLAB["W"] else [SLAB["W"], W - SLAB["W"]]
        for layer in (1, 2):
            z0 = Z_W0 + (layer - 1) * SLAB["T"]
            acr = across if layer == 1 else list(reversed(across))
            for xa, xe in segs:
                start = xa
                xs = [xa]
                step0 = SLAB["L"] if layer == 1 else SLAB["L"] / 2
                x = xa + step0
                while x < xe - 1:
                    xs.append(x)
                    x += SLAB["L"]
                xs.append(xe)
                y = ya
                for wy in acr:
                    for a, b in zip(xs[:-1], xs[1:]):
                        db.add("wool1" if layer == 1 else "wool2", f"Layer {layer}, gap {j + 1}: {b - a:.0f} × {wy:.0f}",
                               boxes=[bx(a + 0.5, b - 0.5, y + 0.5, y + wy - 0.5, z0 + 0.2, z0 + SLAB["T"] - 0.2)])
                        slab_pieces.append((layer, b - a, wy))
                    y += wy

    # ------------------------------------------------------------ phase 7: pans, base plates, rails, welds, rivnuts, stops
    db.T("pan", "S3–S8", "3 mm galv floor pan", "Laid loose between the rails. Long edges tuck 18 under the base plates and slide. Outer runs turn up 80 at the wall.", 7, "pan", unit="piece")
    db.T("bp", "A8", "Rail base plate 180 × 10", "Centred on the purlin web. Bolted on the purlin-flange side only, clear of the rail.", 7, "plate")
    db.T("vr", "A9", "V rail, 50 × 50 × 6 angle, apex up", "Stitch welded to the base plate in the shop.", 7, "rail")
    db.T("weld", None, "Stitch weld 50 long", "Rail toe to base plate, both sides at 200 centres, staggered.", 7, "weld")
    db.T("rn", "F5", "M10 × 35 bolt, steel rivnut, 4 mm spacer washer", "Base plate to purlin top flange at 500 centres, 58 off the rail line on the flange side. The spacer leaves the slot the pan edge slides in.", 7, "bolt")
    db.T("stop", "A10", "End stop, 100 × 100 × 10 angle, 140 long", "Shop welded across the base plate at the rear. Its face is above the wheel axle.", 7, "cleat")
    x_pan = [PANX0, PANX0 + 3000, PANX0 + 5950, PANX0 + 8900, PANX1]
    for ri, (ya, yb) in enumerate(PANS):
        for k in range(4):
            a = x_pan[k] - (50 if k else 0)
            b = x_pan[k + 1]
            lift = 0.3 if k % 2 == 0 else 0
            B = [bx(a, b, ya, yb, Z_P + lift, Z_P + PAN_T + lift)]
            if ri == 0:
                B.append(bx(a, b, ya, ya + PAN_T, Z_P, Z_P + PAN_UP))
            if ri == len(PANS) - 1:
                B.append(bx(a, b, yb - PAN_T, yb, Z_P, Z_P + PAN_UP))
            db.add("pan", f"Run {ri + 1}, piece {k + 1}: {b - a:.0f} long × {yb - ya:.0f} wide" + (" + 80 upstand" if ri in (0, len(PANS) - 1) else ""), boxes=B)
    for li, (w, d, xa, xe, role, t) in enumerate(LONG):
        if role != "rail":
            continue
        for (p0, p1, hot) in ((HOT0, HOT_SPLICE, True), (HOT_SPLICE, HOT1, True), (COLD0, COLD1, False)):
            ph = 7 if hot else 8
            key_bp, key_vr = ("bp", "vr") if hot else ("bpc", "vrc")
            if not hot:
                db.T("bpc", "A8c", "Cold rail base plate 180 × 10, 697", "On the apron. Bolted tight: it stays cold.", 8, "plate")
                db.T("vrc", "A9c", "Cold V rail, 697", "Apron rail, lined up with the hot rail across a 15 gap.", 8, "rail")
                db.T("rnc", "F5", "M10 × 35 bolt, rivnut, spacer (apron)", "Cold base plate to purlin.", 8, "bolt")
            db.add(key_bp, f"Base plate on L{li + 1}, x {p0:g} to {p1:g}", boxes=[bx(p0, p1, w - BASE_W / 2, w + BASE_W / 2, Z_PLB, Z_PLT)], length=p1 - p0)
            r1 = min(p1, HOT_RAIL1) if hot and p1 == HOT1 else p1
            poly = [(w - 35.4, Z_PLT), (w, Z_V), (w + 35.4, Z_PLT), (w + 27, Z_PLT), (w, Z_V - 8.5), (w - 27, Z_PLT)]
            db.add(key_vr, f"V rail on L{li + 1}, x {p0:g} to {r1:g}", prisms=[dict(x0=p0, x1=r1, poly=poly)], length=r1 - p0)
            # welds
            x = p0 + 25
            k = 0
            while x + 25 < r1:
                for s in (-1, 1):
                    xw = x + (100 if (s > 0 and k % 1 == 0) else 0)
                    if xw + 25 > r1:
                        continue
                    db.add("weld", f"Weld, L{li + 1}", boxes=[bx(xw - 25, xw + 25, w + s * 35.4, w + s * 40.4, Z_PLT, Z_PLT + 5, "weld")])
                x += 200
                k += 1
            # rivnuts and bolts on the flange side
            yb = w + d * BASE_BOLT_Y
            for x in plate_bolts(p0, p1):
                cyl = [("z", x, yb, Z_P + RIVNUT_HEAD / 2, 9.5, RIVNUT_HEAD, 18, "rivnut", 0), ("z", x, yb, Z_P - t - 8, 6.5, 16, 18, "rivnut", 0),
                       ("z", x, yb, Z_P + RIVNUT_HEAD + SPACER / 2, 12, SPACER, 18, "wash", 0)]
                cyl += [("z", x, yb, Z_PLT + 3.2, 9.24, 6.4, 6, "bolt", 0), ("z", x, yb, Z_PLT - 35 / 2, 5, 35, 18, "bolt", 0)]
                db.add("rn" if hot else "rnc", f"Base plate bolt on L{li + 1} at x = {x:g}", cyls=cyl, through=["bp", "bpc", "lp", "pan"])
        st = STOP
        xs = st["x"]
        db.add("stop", f"End stop on L{li + 1}", boxes=[bx(xs, xs + st["t"], w - st["L"] / 2, w + st["L"] / 2, Z_PLT, Z_PLT + st["leg"]),
                                                        bx(xs, xs + st["leg"], w - st["L"] / 2, w + st["L"] / 2, Z_PLT, Z_PLT + st["t"])])

    # ------------------------------------------------------------ phase 8: apron chequer plate
    db.T("chq", "S9", "6 mm chequer plate infill", "Between the rail base plates in front of the doors, on the apron noggins and the front closer.", 8, "chq")
    db.T("cs", "F3a", "12-24 × 25 wafer-head screw (chequer plate)", "Four per plate into the noggin flanges.", 8, "screw")
    for ya, yb in CHQ:
        db.add("chq", f"Chequer plate {yb - ya:.0f} × {CHQ_X[1] - CHQ_X[0]:.0f}", boxes=[bx(CHQ_X[0], CHQ_X[1], ya, yb, Z_P, Z_P + 6)])
        for xx in (X0 + 40, CHQ_X[1] - 35):
            for yy in (ya + 30, yb - 30):
                db.add("cs", "Chequer plate screw", cyls=screw("z", (xx, yy, Z_P + 6), -1, 25, 7.5, 2.5, 2.7), through=["chq", "nog"])

    # ------------------------------------------------------------ phase 9: oven context (not on the cutting list)
    db.T("panel", None, "Oven wall panel (RDM, existing)", "50 mm panels standing on the wall purlins and noggins. Shown see-through.", 9, "oven")
    db.T("outer", None, "Outer insulation 200 mm (yours, later)", "Stands on the rockwool between the wall and edge purlins.", 9, "outer")
    zt = Z_P
    H = 2500
    for s in (-1, 1):
        db.add("panel", "Side wall", boxes=[bx(0, 11100, s * 1900, s * 1950, zt, zt + H)])
        db.add("outer", "Side outer insulation", boxes=[bx(-200, 11300, s * 1950, s * 2150, zt, zt + H + 100)])
        db.add("panel", "Front wall beside the doors", boxes=[bx(0, 50, s * 1500, s * 1950, zt, zt + H)])
    db.add("panel", "Rear wall", boxes=[bx(11050, 11100, -1900, 1900, zt, zt + H)])
    db.add("outer", "Rear outer insulation", boxes=[bx(11100, 11300, -1950, 1950, zt, zt + H + 100)])
    return db


# ---------------------------------------------------------------- clash check
FASTENER_TYPES = {"anc", "cb", "pb", "pbw", "eb", "ss", "st", "ns", "nps", "rn", "rnc", "cs", "slot", "weld"}
SOFT_TYPES = {"soft", "wool1", "wool2", "outer", "panel", "slab"}


def clashes(db, tol=0.4):
    """Box-vs-box overlaps between solid parts that should only touch.  Fasteners are checked only against
    parts they are not meant to pass through."""
    items = []
    for pi, p in enumerate(db.parts):
        T = db.types[p["t"]]
        if T["key"] in SOFT_TYPES:
            continue
        for b in p["b"]:
            items.append((b[0], b[1], b[2], b[3], b[4], b[5], pi))
        for c in p["c"]:
            ax, cx, cy, cz, r, L = c[0], c[1], c[2], c[3], c[4], c[5]
            h = L / 2
            items.append((cx - (h if ax == "x" else r), cx + (h if ax == "x" else r), cy - (h if ax == "y" else r), cy + (h if ax == "y" else r),
                          cz - (h if ax == "z" else r), cz + (h if ax == "z" else r), pi))
    items.sort(key=lambda b: b[0])
    out = {}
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
                pa, pb = db.parts[a[6]], db.parts[b[6]]
                ka, kb = db.types[pa["t"]]["key"], db.types[pb["t"]]["key"]
                if kb in pa["through"] or ka in pb["through"]:
                    continue
                if ka in FASTENER_TYPES and kb in FASTENER_TYPES:
                    continue
                if {ka, kb} <= {"sheet", "sheetc"} or (ka == kb == "pan"):
                    continue                                    # designed laps
                key = tuple(sorted((ka, kb)))
                out.setdefault(key, []).append((pa["l"], pb["l"], round(ox, 1), round(oy, 1), round(oz, 1)))
        active.append(b)
    return out


def W(x, y, z):
    """plan mm -> world metres (X = x, Y = z, Z = -y)"""
    return [round(x / 1000, 4), round(z / 1000, 4), round(-y / 1000, 4)]


VIEWS = [
    dict(name="Whole floor", stage=8, p=[-6.2, 6.4, -10.8], t=[5.2, 0, 0],
         note="Everything in the floor, built. Tap any part, or pick one from the parts list."),
    dict(name="Base frame", stage=2, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0],
         note="Phase 2: the two I-beams and 21 PFC cross members, with their end cleats, anchor tabs and shims."),
    dict(name="PFC end cleat", stage=2, close=True, p=W(250, 1650, 380), t=W(-50, 2060, 60),
         note="C2, right-hand end. The 80 long cleat sits inside the channel: 2 bolts through the PFC web, 2 through the beam web."),
    dict(name="Anchor tab", stage=2, close=True, p=W(30, 1600, 380), t=W(-367, 2010, 10),
         note="Tab welded to the inner bottom-flange tip of the beam, between two PFCs, so the anchor can be drilled straight down."),
    dict(name="Sheet joint and screws", stage=3, close=True, p=W(1950, -520, 560), t=W(2332, 0, 126),
         note="Sheet end joint on the middle of the C6 flange: a row of wafer-head screws each side of the joint. No screws where the purlins will land."),
    dict(name="Purlin bolt, cut", stage=4, close=True, cx=-68, p=W(-420, -560, 330), t=W(-68, -238, 140),
         note="Cut through the fixed bolt at C2: bolt head and 30 OD washer inside the C, sheet, PFC flange, washer and lock nut underneath."),
    dict(name="Purlin bolt in its slot", stage=4, close=True, p=W(820, -640, 260), t=W(532, -238, 140),
         note="Looking into the open side of a rail purlin at C3: the 30 OD washer over the 14 × 40 slot. The slot lets the purlin grow toward the rear."),
    dict(name="Noggin cope and cleats", stage=5, close=True, p=W(420, -1720, 520), t=W(30, -1230, 220),
         note="Front-wall noggin meeting the open side of a rail purlin: flanges cut back, web trimmed to 155 so it slides past the lips, cleat with 8 screws."),
    dict(name="Edge purlin bolt", stage=5, close=True, p=W(620, 2620, 60), t=W(232, 2137, 110),
         note="Edge purlin bolted through the sheet to the I-beam top flange. The nut is under the outer half of the flange, reached from outside."),
    dict(name="Insulation, cut", stage=6, close=True, cx=2500, p=W(1850, 300, 560), t=W(2500, 900, 200),
         note="Soft roll packed inside each C; two layers of rigid slab between the purlins, joints staggered."),
    dict(name="Rail and base plate, cut", stage=7, close=True, cx=612, p=W(260, 1450, 520), t=W(612, 1200, 330),
         note="Cut through a base-plate bolt: rivnut in the purlin top flange, 4 mm spacer, 180 × 10 plate, V rail welded on. The pan edge slides under the plate."),
    dict(name="Door joint", stage=8, close=True, p=W(-480, -250, 640), t=W(0, 200, 350),
         note="Hot rail and cold rail meet at the door line with a 15 mm gap."),
    dict(name="Rear end stop", stage=7, close=True, p=W(10300, 850, 760), t=W(10850, 1200, 400),
         note="End stop welded across the base plate, its face above the wheel axle."),
    dict(name="Apron", stage=8, close=True, p=W(-1650, -900, 1200), t=W(-400, 0, 330),
         note="Chequer plate between the rail base plates in front of the doors, on the apron noggins."),
    dict(name="With the oven", stage=9, p=[-6.6, 5.4, -10.9], t=[5.2, 1.0, 0],
         note="The oven walls and outer insulation, see-through, standing on the floor."),
]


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

    def C(id, name, keys, fastener, plies, check, access, view, under_head=(), under_nut=(), nut=None, L=None, note=""):
        e = dict(id=id, name=name, keys=keys, fastener=fastener, plies=[[n, t] for n, t in plies], check=check, access=access, view=view, note=note)
        if L:
            g, u, past = stack(L, plies, under_head, under_nut, nut)
            e["stack"] = [[n, t] for n, t in under_head] + [[n, t] for n, t in plies] + [[n, t] for n, t in under_nut] + ([[nut[0], nut[1]]] if nut else [])
            e["grip"], e["used"], e["past"], e["L"] = g, u, past, L
        else:
            e["grip"] = round(sum(t for _, t in plies), 1)
        out.append(e)
    W12, W12H, NUT12, LOCK12 = ("washer 24 OD", 2.5), ("heavy washer 30 OD", 3.0), ("nut M12", 10.8), ("lock nut M12 (all-metal)", 13.0)
    W10, NUT10 = ("washer", 2.0), ("nut M10", 8.4)
    p, hb, ct = PFC, HB, CLEAT
    # 1-2 PFC end cleat
    x_c2, y_web = PFCX[1], BEAM_C - HB["tw"] / 2
    C("cleat-pfc", "PFC end cleat to PFC web", ["cb"], "M12 × 40 bolt, grade 8.8, 2 washers, nut",
      [("PFC web", p["tw"]), ("cleat 150 leg", ct["t"])],
      "Bolts at 89 and 124 from the beam web face, 62.5 up (cleat centre). Hole 14 in both.",
      "Head on the back of the PFC web (outside the channel). Nut inside the channel on the cleat; ring spanner through the open side.",
      V("PFC end cleat", 2, (x_c2 + 45, y_web - 70, 62.5), -35, 24, 460, "C2, right-hand end. The 80 long cleat sits inside the channel: 2 bolts through the PFC web, 2 through the beam web."),
      under_head=[W12], under_nut=[W12], nut=NUT12, L=40)
    C("cleat-beam", "PFC end cleat to I-beam web", ["cb"], "M12 × 40 bolt, grade 8.8, 2 washers, nut",
      [("I-beam web", hb["tw"]), ("cleat 90 leg", ct["t"])],
      f"Bolts at gauge {CLEAT_BEAM_GAUGE} from the PFC web, {CLEAT_BEAM_Z[0]:g} and {CLEAT_BEAM_Z[1]:g} up. 40 apart. Cleat 80 long clears the root fillets (beam 10, PFC 8).",
      "Head on the outside face of the beam web, from outside the frame. Nut inside the channel, ring spanner through the open side.",
      V("Cleat, cut at mid height", 2, (x_c2 + 40, y_web - 60, 40), -60, 62, 420, "Cut at the cleat's mid height, looking down: PFC web, both cleat legs, the beam web and all four bolts.", cz=62.5),
      under_head=[W12], under_nut=[W12], nut=NUT12, L=40)
    # anchors and shims
    xm = PFCX[0] + PFC["b"] + (PFCX[1] - PFCX[0] - PFC["b"]) / 2
    tip = BEAM_C - HB["b"] / 2
    C("anchor", "Anchor tab to slab", ["tab", "anc"], "M12 chemical anchor stud, 110 embedded, washer and nut",
      [("anchor tab", ANCHOR_TAB["t"])],
      "Tab 100 × 80 × 10 welded to the inner bottom-flange tip with a 6 fillet both sides. Hole 14, 40 in from the tip. Drill 14 into the slab, 110 deep, blow out, inject, set the stud.",
      "Straight down from above, before the sheet. Nothing overhead: the tab sticks out 80 past the top flange.",
      V("Anchor tab", 2, (xm, tip - ANCHOR_TAB["hole_in"], 15), -40, 38, 440, "Tab welded to the inner bottom-flange tip of the beam, between two PFCs, so the anchor can be drilled straight down."))
    C("shims", "Shims and grout", ["shim"], "Steel shim packs 75 × 75, then non-shrink grout",
      [("shim pack (nominal)", 6)],
      "Under each beam at every PFC and anchor; under each PFC at every rail and wall purlin bolt line. Level the beam tops to ±2 over 12 m first.",
      "Packs go in from the side as the frame is levelled. Grout once everything is bolted.",
      V("Shims", 2, (PFCX[2] + 40, 1238, 2), -42, 9, 420, "Inside a bay, low down: shim packs under the PFC at the purlin bolt lines and under the beam. The 6 mm gap is grouted afterwards."))
    # sheet
    xj = SHEET_COLS[1][0]
    C("sheet-pfc", "1.2 sheet to PFC top flange", ["ss"], "12-24 × 25 wafer-head self-drilling screw, #5 point",
      [("1.2 sheet", SHEET_T), ("PFC top flange", p["tf"])],
      f"Steel {SHEET_T + p['tf']:g} thick, #5 point drills 4.5 to 12.5. 300 centres along each PFC, kept 12 clear of the purlin strips. At a sheet end joint: a row 16 each side of the joint.",
      "From above.",
      V("Sheet end joint", 3, (xj, -540, 120), 78, 13, 210, "Cut along the floor through a screw row: two sheet ends meet on the middle of the C6 flange, one screw row each side.", cy=-540))
    C("sheet-beam", "1.2 sheet to I-beam top flange", ["ss"], "12-24 × 25 wafer-head self-drilling screw, #5 point",
      [("1.2 sheet", SHEET_T), ("I-beam top flange", hb["tf"])],
      "Steel 10.2 thick. One row at y = ±2 070, 300 centres, between the wall and edge purlins.",
      "From above.",
      V("Sheet on the beam, cut", 3, (1532, 2070, 118), 72, 14, 260, "Cut along the floor through the edge screw row: sheet screwed into the I-beam top flange.", cy=2070))
    C("lap", "Sheet side lap", ["st"], "10g-16 × 16 wafer-head stitching screw",
      [("1.2 sheet", SHEET_T), ("1.2 sheet", SHEET_T)],
      "Laps 40 wide, stitched at 300 centres on the lap centre line. No lap falls under a purlin.",
      "From above.",
      V("Sheet side lap", 3, (SHEET_X0 + 150 + 300 * 10, -945, 124), 196, 14, 120, "Cut across a stitch screw: the two sheets overlap 40.", cx=SHEET_X0 + 150 + 300 * 10))
    # purlins
    yb4 = -200 - PB_BOLT_Y
    C("purlin-pfc", "Rail purlin to PFC (fixed at C2, slotted elsewhere)", ["pb"], "M12 × 40 bolt, grade 8.8, heavy washer 30 OD under the head, washer and all-metal lock nut",
      [("purlin bottom flange (C20024)", T_RAIL), ("1.2 sheet", SHEET_T), ("PFC top flange", p["tf"])],
      f"Bolt {PB_BOLT_Y} in from the purlin web, on the PFC flange centre. Purlin slot 14 × 40 along the purlin (hole 14 round at C2). Sheet and PFC holes 14 round. Snug, then back off a quarter turn so the purlin can slide.",
      "Head and washer inside the C, through the open side (38 in from the web, under the top flange). Nut under the PFC flange, inside the channel, from the open side.",
      V("Purlin bolt, cut", 4, (PFCX[1] + 32.5, yb4, 135), 208, 12, 330, "Cut through the fixed bolt at C2: bolt head and 30 OD washer inside the C, sheet, PFC flange, washer and lock nut underneath.", cx=PFCX[1] + 32.5),
      under_head=[W12H], under_nut=[W12], nut=LOCK12, L=40)
    C("slot", "Purlin slot (from above)", ["slot"], "14 × 40 slot in the purlin bottom flange",
      [("purlin bottom flange", T_RAIL)],
      "Slot along the purlin, centred on the bolt at 20 °C. Expected growth at 180 °C: about 1.9 mm per metre from C2, so up to ±20 at the rear end. The 30 OD washer covers the slot.",
      "Mark through the PFC holes, then cut the slots with the purlin off the frame.",
      V("Purlin bolt in its slot", 4, (PFCX[2] + 32.5, yb4, 128), 215, 58, 300, "Top of the purlin cut away: the 30 OD washer over the 14 × 40 slot at C3.", cz=215))
    yw = -1950 + PB_BOLT_Y
    C("wall-pfc", "Wall purlin to PFC", ["pbw"], "M12 × 40 bolt, grade 8.8, heavy washer 30 OD, washer, lock nut",
      [("purlin bottom flange (C20019)", T_STD), ("1.2 sheet", SHEET_T), ("PFC top flange", p["tf"])],
      "Same as the rail purlins. Wall purlins start at x = −200.",
      "As the rail purlins.",
      V("Wall purlin bolt, cut", 5, (PFCX[2] + 32.5, yw, 140), 200, 14, 420, "Cut through a wall purlin bolt at C3.", cx=PFCX[2] + 32.5),
      under_head=[W12H], under_nut=[W12], nut=LOCK12, L=40)
    xe = PFCX[1] + 300 + 32.5
    C("edge-beam", "Edge purlin to I-beam top flange", ["eb"], "M10 × 40 bolt, grade 8.8, 2 washers, nut",
      [("purlin bottom flange (C20019)", T_STD), ("1.2 sheet", SHEET_T), ("I-beam top flange", hb["tf"])],
      f"One per bay, mid-bay (x = PFC back + 332.5), {EDGE_BOLT_Y} in from the edge purlin web, which is 21 outside the beam web face. Washer edge clears the root fillet by about 1.",
      "Head inside the edge purlin C. Nut under the outer half of the beam top flange, from outside the platform.",
      V("Edge purlin bolt, cut", 5, (xe, 2085, 140), 192, 12, 560, "Cut through an edge purlin bolt: the I-beam, the sheet, the edge purlin and the bolt with its nut under the beam flange.", cx=xe),
      under_head=[W10], under_nut=[W10], nut=NUT10, L=40)
    # noggins
    C("nog-cope", "Noggin to purlin (coped end)", ["nog", "ncl", "ns"], "Cleat 50 × 50 × 3, 150 long; 8 × 12-24 × 20 hex self-drilling screws",
      [("cleat", NOG_CLEAT["t"]), ("noggin web (C20019)", T_STD)],
      "Coped where the noggin meets the open side of a purlin: flanges cut back 80, web trimmed to 155 so it slides past the 20 lips. 4 screws into the noggin web, 4 into the purlin web. Cleat to purlin web: 3 + 2.4 = 5.4 thick.",
      "From the open side of the noggin, before the insulation.",
      V("Noggin cope and cleats", 5, (40, -1255, 230), 205, 52, 430, "Top flanges cut away: a front-wall noggin coped past the lips of the rail purlin, with its cleat and 8 screws.", cz=300))
    C("nog-pfc", "Noggin on a PFC (front apron row and rear closer)", ["nps"], "12-24 × 32 wafer-head self-drilling screw, #5 point",
      [("noggin bottom flange", T_STD), ("1.2 sheet", SHEET_T), ("PFC top flange", p["tf"])],
      "Rows x = −700 and 11 300 sit right on a PFC. 3 screws per noggin (1 if short), kept 40 clear of the copes and the PFC ends.",
      "From inside the noggin C, through its open side.",
      V("Noggin on C21, cut", 5, (X1 - 33.5, 0, 125), 62, 16, 260, "Cut through a screw: the rear closer noggin sits on the turned C21, screwed through its flange and the sheet into the PFC flange.", cy=0))
    C("box-edges", "Front closer and the wall noggins", ["nog"], "Noggins at x = −200 (closer), 0 (front wall), 11 100 (rear wall), 11 300 (closer)",
      [("noggin C20019", T_STD)],
      "The insulated box runs x = −200 to 11 300. The front wall panel stands on the x = 0 noggin, the rear wall on the x = 11 100 noggin.",
      "—",
      V("Front of the insulated box", 6, (-100, -1300, 300), 212, 34, 1500, "The apron (no insulation), the front closer at x = −200 and the front wall noggin at x = 0."))
    # insulation
    C("insul", "Insulation", ["soft", "wool1", "wool2"], "Soft stone-wool roll in each C; 2 × 100 rigid slab between purlins",
      [("slab layer 1", 100), ("slab layer 2", 100)],
      "Slab cut square: tight to the web on the closed side, tight to the lips on the open side. Joints staggered 600. Top flush with the purlin tops.",
      "Soft roll first, pushed in past the lips, then the slab.",
      V("Insulation, cut", 6, (2500, 900, 220), 202, 30, 950, "Cut across the floor: soft roll packed inside each C; two layers of rigid slab between the purlins, joints staggered.", cx=2500))
    # rails
    xr = plate_bolts(HOT0, HOT_SPLICE)[1]
    C("baseplate", "Rail base plate to rail purlin", ["rn"], "M10 × 35 bolt into a steel rivnut, 4 mm spacer washer",
      [("base plate", BASE_T), ("spacer", SPACER), ("rivnut head", RIVNUT_HEAD)],
      f"Bolts {BASE_BOLT_Y} off the rail line on the purlin-flange side only, 500 centres, so the heads clear the rail toe and weld. About 19 of thread into the rivnut. The spacer leaves a 4 mm slot the 3 mm pan edge slides in (18 tuck).",
      "From above.",
      V("Rail and base plate, cut", 7, (xr, 1240, 345), 158, 14, 330, "Cut through a base-plate bolt: rivnut in the purlin top flange, 4 mm spacer, 180 × 10 plate, V rail welded on. The pan edge slides under the plate.", cx=xr))
    C("vrail", "V rail to base plate", ["vr", "weld"], "Stitch weld 50 long at 200 centres, both sides, staggered",
      [("rail toe", 6)],
      "Rail 50 × 50 × 6 angle, apex up, centred on the plate. Shop welded, then the plate and rail go on as one.",
      "In the shop.",
      V("V rail welds", 7, (3000, 1200, 372), 222, 38, 520, "Stitch welds both sides of the rail, staggered."))
    C("splice", "Rail joint at x = 6 012", ["bp", "vr"], "Butt joint of plate and rail",
      [("base plate", BASE_T)],
      "Plates and rails both joint at x = 6 012 (6 000 + 4 888). A bolt each side of the joint holds the plate ends level; grind the rail heads flush.",
      "From above.",
      V("Rail joint", 7, (HOT_SPLICE, 200, 372), 232, 36, 520, "The plate and rail joint at x = 6 012, with a bolt each side."))
    C("door", "Door line rail joint", ["vrc", "bpc"], "15 gap, cut 45° in plan",
      [("base plate", BASE_T)],
      "Hot rails start at x = 12; cold apron rails end at x = −3. The wheels roll across the 15 gap.",
      "From above.",
      V("Door joint", 8, (0, 200, 360), 205, 40, 620, "Hot rail and cold rail meet at the door line with a 15 mm gap."))
    C("stop", "Rear end stop", ["stop"], "100 × 100 × 10 angle, 140 long, shop welded across the base plate",
      [("base plate", BASE_T)],
      f"Face at x = {STOP['x']:g}; top at {Z_PLT + STOP['leg']:.0f}, above a 124 wheel's axle at about {Z_V + 62:.0f}. The hot rail stops 10 short of it.",
      "In the shop.",
      V("Rear end stop", 7, (STOP["x"] + 30, 1200, 420), 210, 30, 620, "End stop welded across the base plate, its face above the wheel axle."))
    C("pans", "Floor pans", ["pan"], "3 mm galv, loose",
      [("pan", PAN_T)],
      "Long edges tuck 18 under the base plates and slide. End laps 50, door-end piece on top. Outer runs turn up 80 at the wall.",
      "Laid by hand.",
      V("Pan lap and upstand", 7, (PANX0 + 3000, -1860, 345), 62, 30, 640, "Pan end lap and the 80 upstand on the outer run, at the wall line."))
    C("chq", "Apron chequer plate", ["chq", "cs"], "12-24 × 25 wafer-head screw, 4 per plate",
      [("chequer plate", 6), ("noggin top flange", T_STD)],
      "6 mm chequer plate between the cold base plates, on the apron noggins and the front closer.",
      "From above.",
      V("Apron", 8, (-400, 0, 333), 145, 38, 1650, "Chequer plate between the rail base plates in front of the doors, on the apron noggins."))
    C("rear", "Rear end", ["nog", "pfc"], "Rear wall noggin x = 11 100, rear closer x = 11 300 on C21 (turned)",
      [("noggin C20019", T_STD)],
      "C21 is turned round so its back is flush with the beam ends. The rear closer sits on it.",
      "—",
      V("Rear end", 5, (11180, 1450, 220), 205, 44, 1100, "Rear wall noggin, rear closer and the turned C21, with the top flanges cut away.", cz=300))
    C("wall", "Oven wall on the floor", ["wp", "panel"], "Wall panel on the wall purlin top flange",
      [("wall purlin top flange", T_STD)],
      "Side wall panels stand on the wall purlins (web under the panel's outside face). The 200 outer insulation stands on the rockwool between the wall and edge purlins.",
      "—",
      V("Wall on the floor, cut", 9, (3000, 1980, 420), 186, 8, 1100, "Cut across the floor with the oven on: wall panel on the wall purlin, outer insulation over the edge zone.", cx=3000))
    return out


OVERALL = [
    dict(name="Whole floor", stage=8, p=[-6.2, 6.4, -10.8], t=[5.2, 0, 0], note="Everything in the floor, built. Tap any part, or pick one from the parts list."),
    dict(name="Base frame", stage=2, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phases 1 and 2: the two I-beams and 21 PFC cross members, with their end cleats, anchor tabs and shims."),
    dict(name="Sheet", stage=3, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phase 3: the 1.2 sheet, 16 sheets, with every screw."),
    dict(name="Purlin frame", stage=5, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phases 4 and 5: eight long purlins, 30 noggins and their cleats."),
    dict(name="Insulated", stage=6, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phase 6: soft roll in every C and two layers of rockwool slab."),
    dict(name="Rails and pans", stage=7, p=[-4.2, 4.6, -7.6], t=[4.2, 0, 0], note="Phase 7: base plates, V rails, end stops and floor pans."),
    dict(name="With the oven", stage=9, p=[-6.6, 5.4, -10.9], t=[5.2, 1.0, 0], note="The oven walls and outer insulation, see-through, standing on the floor."),
]
CONNS = conns()
VIEWS = OVERALL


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
        cn.append(e)
    data = dict(mats=MATS, phases=PHASES, types=types, parts=parts, views=VIEWS, conns=cn)
    js = "window.OVEN_PARTS=" + json.dumps(data, separators=(",", ":")) + ";"
    open(path, "w").write(js)
    return len(js)


if __name__ == "__main__":
    db = build()
    print("parts", len(db.parts), "types", len(db.types))
    for T in db.types:
        print(f'{T["key"]:7} {str(T["mk"]):6} {T["count"]:5}  {T["len"]/1000:8.1f} m  {T["n"]}')
    cl = clashes(db)
    print("clash groups", len(cl))
    for k, v in sorted(cl.items(), key=lambda kv: -len(kv[1])):
        print(k, len(v), v[0])


# ---------------------------------------------------------------- schedules counted from the model
def schedules(db):
    by = {}
    for p in db.parts:
        by.setdefault(db.types[p["t"]]["key"], []).append(p)
    n = lambda k: len(by.get(k, []))

    def lens(k):
        out = {}
        for p in by.get(k, []):
            b = p["b"][0]
            L = round(b[1] - b[0]) if k not in ("nog",) else None
            out[L] = out.get(L, 0) + 1
        return out
    # noggins: length and cope pattern from the label
    nogs = {}
    for p in by.get("nog", []):
        lab = p["l"]
        L = int(lab.split("(")[1].split(" long")[0])
        cope = "coped both ends" if "both ends" in lab else ("coped one end" if "coped" in lab else "square ends")
        nogs[(L, cope)] = nogs.get((L, cope), 0) + 1
    hot = {}
    for p in by.get("bp", []):
        L = round(p["b"][0][1] - p["b"][0][0]); hot[L] = hot.get(L, 0) + 1
    vr = {}
    for p in by.get("vr", []):
        pr = p["p"][0]; L = round(pr["x1"] - pr["x0"]); vr[L] = vr.get(L, 0) + 1
    cold_bp = {round(p["b"][0][1] - p["b"][0][0]) for p in by.get("bpc", [])}
    cold_vr = {round(p["p"][0]["x1"] - p["p"][0]["x0"]) for p in by.get("vrc", [])}
    CUT = [("A1", "125 x 125 I-beam", X1 - X0, n("hb"), "Side beams (yours, no cut)", "have")]
    CUT.append(("A2", "125 PFC (125 x 65 x 4.7 web, 7.5 flange)", 2 * PFC_HALF, n("pfc"), "Cross members C1-C21", "11 x 9 m (2 per length) or 21 cut to length"))
    CUT.append(("A3", "150 x 90 x 8 angle", CLEAT["L"], n("cleat"), "PFC end cleats, inside the channel", "1 x 6 m"))
    CUT.append(("A4", "C20024 purlin (203 x 76 x 2.4)", X1 - X0, n("lp"), "Rail purlins L3-L6", f"{n('lp')} x 12 m"))
    CUT.append(("A5", "C20019 purlin (203 x 76 x 1.9)", X1 - XT, n("wp") + n("ep"), "Wall purlins L2, L7 and edge purlins L1, L8", f"{n('wp') + n('ep')} x 11.5 m"))
    for i, ((L, cope), q) in enumerate(sorted(nogs.items(), key=lambda kv: (-kv[0][0], kv[0][1]))):
        CUT.append((f"A6{chr(97 + i)}", "C20019 purlin", L, q, f"Noggin, {cope}. Measure web to web on site and cut 6 short", "4 x 6 m" if i == 0 else ""))
    CUT.append(("A7", "50 x 50 x 3 angle", NOG_CLEAT["L"], n("ncl"), "Noggin cleats, one each end", "2 x 6 m"))
    for i, (L, q) in enumerate(sorted(hot.items(), reverse=True)):
        CUT.append((f"A8{chr(97 + i)}", f"{BASE_W} x {BASE_T} flat", L, q, "Hot rail base plate" + (", door end" if i == 0 else ", rear end"), f"{n('bpc') + 4 if False else 8} x 6 m" if i == 0 else ""))
    for L in cold_bp:
        CUT.append(("A8c", f"{BASE_W} x {BASE_T} flat", L, n("bpc"), "Cold rail base plate, apron", ""))
    for i, (L, q) in enumerate(sorted(vr.items(), reverse=True)):
        CUT.append((f"A9{chr(97 + i)}", "50 x 50 x 6 angle", L, q, "Hot V rail" + (", door end" if i == 0 else ", rear end (stops 110 short of the plate for the end stop)"), "8 x 6 m" if i == 0 else ""))
    for L in cold_vr:
        CUT.append(("A9c", "50 x 50 x 6 angle", L, n("vrc"), "Cold V rail, apron", ""))
    CUT.append(("A10", f"{STOP['leg']} x {STOP['leg']} x {STOP['t']} angle", STOP["L"], n("stop"), "Rail end stops, shop welded across the base plate", "1 x 0.6 m"))
    CUT.append(("A11", f"{ANCHOR_TAB['x']} x {ANCHOR_TAB['y']} x {ANCHOR_TAB['t']} plate", ANCHOR_TAB["x"], n("tab"), "Anchor tabs welded to the inner bottom-flange tip of the beams", "1 x 1.5 m of 80 x 10 flat"))
    # sheet and pans
    sh = {}
    for p in by.get("sheet", []) + by.get("sheetc", []):
        b = p["b"][0]; key = (round(b[3] - b[2]), round((b[1] - b[0]) * 10) / 10)
        sh[key] = sh.get(key, 0) + 1
    SHEET = []
    for (w, L), q in sorted(sh.items(), key=lambda kv: (-kv[0][0], -kv[0][1])):
        full = w == 1250 and abs(L - 3000) < 1
        SHEET.append(("S1" if full else "S2", "1.2 mm galv sheet", f"{w} x {L:g}" + ("" if full else " (cut from 1250 x 3000)"), q, "Over the base frame" if full else "Cut sheet, over the base frame"))
    pans = {}
    for p in by.get("pan", []):
        b = p["b"][0]; w = round(b[3] - b[2]); L = round(b[1] - b[0]); up = len(p["b"]) > 1
        key = (w, L, up); pans[key] = pans.get(key, 0) + 1
    for i, ((w, L, up), q) in enumerate(sorted(pans.items(), key=lambda kv: (-kv[0][0], -kv[0][1]))):
        SHEET.append((f"S{3 + i}", "3.0 mm galv sheet", f"{w} wide" + (f" + {PAN_UP} upstand ({w + PAN_UP} girth)" if up else "") + f" x {L}", q, "Floor pan" + (", outer run" if up else "")))
    chq = {}
    for p in by.get("chq", []):
        b = p["b"][0]; key = (round(b[3] - b[2]), round(b[1] - b[0])); chq[key] = chq.get(key, 0) + 1
    SHEET.append(("S9", "6 mm chequer plate", ", ".join(f"{w} x {L} ({q} off)" for (w, L), q in chq.items()), sum(chq.values()), "Apron infill between the rail base plates"))
    # insulation
    area1 = sum(L * W for (layer, L, W) in [(1, 0, 0)] for _ in [0])
    pieces = []
    for k in ("wool1", "wool2"):
        for p in by.get(k, []):
            b = p["b"][0]; pieces.append(((b[1] - b[0]), (b[3] - b[2])))
    area = sum(L * W for L, W in pieces) / 1e6
    slabs = math.ceil(area / (SLAB["L"] * SLAB["W"] / 1e6) * 1.1)
    soft_m = sum(db.types[db.tix["soft"]]["len"] for _ in [0]) / 1000
    INSUL = [("N1", f"Rockwool slab {SLAB['T']} mm, 140 kg/m3 or denser, {SLAB['L']} x {SLAB['W']}", f"{slabs} slabs", f"{len(pieces)} pieces, {area:.1f} m2 over two layers, plus 10% cutting waste. Cut square: tight to the web on the closed side, tight to the lips on the open side"),
             ("N2", "Soft stone-wool roll, unfaced, 50 mm, about 40 kg/m3", f"{math.ceil(soft_m * 0.4 * 1.1)} m2", f"Fill inside every purlin and noggin: {soft_m:.0f} m of C, cut 200 wide, folded double")]
    # fixings
    FIX = [("F1", "M12 x 40 bolt, grade 8.8 galv", n("cb") + n("pb") + n("pbw"), f"PFC end cleats ({n('cb')}), purlins to PFCs ({n('pb') + n('pbw')}). 14 mm holes"),
           ("F1n", "M12 nut + 2 x M12 washer 24 OD", n("cb"), "PFC end cleat bolts"),
           ("F1a", "M12 heavy washer 30 OD x 3 + M12 washer 24 OD", n("pb") + n("pbw"), "Purlin-to-PFC bolts: 30 OD under the head over the slot"),
           ("F1b", "M12 all-metal lock nut (prevailing torque)", n("pb") + n("pbw"), "Purlin-to-PFC bolts: snug, back off a quarter turn, lock"),
           ("F2", "M12 x 160 chemical anchor stud, nut, washer + resin", n("anc"), "Through the anchor tabs"),
           ("F3a", "12-24 x 25 wafer-head self-drilling screw, heavy-section point", n("ss") + n("cs"), "Sheet to PFC and beam flanges at 300 c/c; chequer plate corners. Keep out of purlin and noggin strips"),
           ("F3b", "10g-16 x 16 wafer-head stitching screw", n("st"), "Sheet side laps at 300 c/c"),
           ("F3c", "12-24 x 20 hex self-drilling screw", n("ns"), "Noggin cleats, 8 per cleat"),
           ("F3d", "12-24 x 32 wafer-head self-drilling screw", n("nps"), "Noggins that sit on a PFC, through the noggin flange and sheet"),
           ("F4", "M10 x 40 bolt, nut, 2 washers", n("eb"), "Edge purlins to the beam top flange, one per bay"),
           ("F5", "M10 x 35 bolt + M10 steel rivnut + 4 mm spacer washer", n("rn") + n("rnc"), "Rail base plates to purlin top flange, 58 off the rail line on the flange side, 50 from each plate end, 500 max between"),
           ("F7", "Steel shim pack 75 x 75 (1, 2, 5 mm) + non-shrink grout", n("shim"), "Under the beams at every PFC and anchor, and under each PFC at every purlin line"),
           ("F8", "High-temp silicone, 260 C+", "8 tubes", "Pan upstands, sheet edges at the platform edge")]
    ORDER = [("125 PFC x 9 m (cut 2 x 4090 per length)", math.ceil(n("pfc") / 2)), ("150 x 90 x 8 angle x 6 m", 1), ("C20024 purlin x 12 m", n("lp")),
             ("C20019 purlin x 11.5 m", n("wp") + n("ep")), ("C20019 purlin x 6 m (noggins)", math.ceil(sum(L * q for (L, c), q in nogs.items()) / 5800)),
             ("50 x 50 x 3 angle x 6 m", math.ceil(n("ncl") * NOG_CLEAT["L"] / 5800)), (f"{BASE_W} x {BASE_T} flat x 6 m", 8), ("50 x 50 x 6 angle x 6 m", 8),
             (f"{STOP['leg']} x {STOP['leg']} x {STOP['t']} angle x 0.6 m", 1), ("80 x 10 flat x 1.5 m (anchor tabs)", 1),
             ("1.2 galv sheet 1250 x 3000", n("sheet") + n("sheetc")), ("3.0 galv sheet (pans), m2", round(sum((k[0] + (PAN_UP if k[2] else 0)) * k[1] * q for k, q in pans.items()) / 1e6 * 1.08, 1)),
             ("6 mm chequer plate 1200 x 2400", 1), (f"Rockwool slab {SLAB['L']} x {SLAB['W']} x {SLAB['T']}", slabs), ("Soft stone-wool roll 50 mm, m2", math.ceil(soft_m * 0.4 * 1.1))]
    # quantities shown in the 3D parts list
    LISTQ = {"hb": n("hb"), "pfc": n("pfc"), "cleat": n("cleat"), "lp": n("lp"), "wp": n("wp"), "ep": n("ep"), "nog": n("nog"), "ncl": n("ncl"),
             "bp": sum(hot.values()), "vr": sum(vr.values()), "bpc": n("bpc"), "vrc": n("vrc"), "stop": n("stop"), "tab": n("tab"),
             "sheet": n("sheet"), "sheetc": n("sheetc"), "pan": n("pan"), "chq": n("chq"), "wool1": None, "wool2": None,
             "cb": n("cb"), "pb": n("pb"), "pbw": n("pbw"), "anc": n("anc"), "ss": n("ss"), "cs": n("cs"), "st": n("st"), "ns": n("ns"), "nps": n("nps"),
             "eb": n("eb"), "rn": n("rn"), "rnc": n("rnc"), "shim": n("shim")}
    LISTQ = {k: v for k, v in LISTQ.items() if v is not None}
    return dict(CUT=CUT, SHEET=SHEET, INSUL=INSUL, FIX=FIX, ORDER=ORDER, LISTQ=LISTQ, slabs=slabs, area=area)
