#!/usr/bin/env python3
"""DXF drawings of the brackets and cleats, for cutting and drilling outside: one file a part, plus all on one sheet.

Every number comes from the model (geom.py / plans.py), the same as the fab sheet (08).
Each part is folded in-house from 3 mm strip (one 90 degree fold, inside radius about 3); the end stop A10 is cut from rolled angle.
Two views a part: the folded part opened out (outside faces, outside sizes after folding: these govern) and the
flat blank with the bend line (a guide, bend deduction from K = 0.33; set it for your own press).
Layers: CUT (outline), HOLES (holes and slots), HEEL (heel line), BEND (bend line), DIMS, TEXT. Units mm, 1:1.

usage: python3 tools/make_dxf.py [OUTDIR]     (default: brackets-dxf/ next to this folder's parent)
"""
import math, os, re, sys
import ezdxf
from ezdxf.enums import TextEntityAlignment

here = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(here)
sys.path.insert(0, R)
import plans as P  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, "brackets-dxf")
CL, FIX, SL, E, NC, ST, BR, SP = P.CL, P.CL_FIX, P.CL_SLIDE, P.EDGE_CL, P.NOG_CLEAT, P.STIFF, P.BEAR, P.STOP
ZA, ZB, HA = P.Z_HA - CL["z0"], P.Z_HB - CL["z0"], CL["a_top"] - CL["z0"]
HOLE = P.HOLE
REV = P.REV


def part(mark, name, qty, stock, legA, legB, L, holes=(), slots=(), cutA=None, snipe=0, notes=(), dia=None, legs=("A", "B")):
    """legA to the left of the heel (x < 0), legB to the right, length up the drawing (y).
    holes: (x, y) centres, diameter HOLE. slots: (x0, x1, y, width), x0/x1 the end centres.
    cutA: leg A cut away above this height. snipe: heel notch this deep at both ends."""
    t = int(re.search(r"x (\d+) angle", stock).group(1))
    stock = re.sub(r"(\d+) x (\d+) x (\d+) angle", r"\3 strip folded to \1 x \2", stock)
    return dict(mark=mark, name=name, qty=qty, stock=stock, t=t, a=legA, b=legB, L=L, holes=list(holes), slots=list(slots),
                cutA=cutA, snipe=snipe, notes=list(notes), dia=dia or HOLE, legs=legs)


# Screw positions from the model. The screws are 12-24 self-drilling (F3c/F3a/F3e). The brackets get
# pilot holes the screw thread still bites in, whichever side the screw is driven from (some go in
# from behind the purlin web, and back-to-back cleats take one screw through both).
PILOT = 4.5
G12, Z12 = P._stf_screws()
_bs = lambda k: [round(z) for z in k]
BSC_Z = [round(z - 2.5 + 0.01) for z in BR["zc"]]                    # in C1: stiffener bottom on C1's bottom flange, 2.5 up
BSL_Z = [round(z - P.Z_S - 2.5 + 0.01) for z in BR["zs"]]            # in a rail purlin: from the purlin underside, less its flange
BS_G = 14
PIL = f"pilot holes {PILOT} for the 12-24 self-drilling screws (the screw still drills the purlin)"


PARTS = [
    part("A2", "Fixed crossing cleat", P.n("xcf"), f"{CL['a']} x {FIX['b']} x {CL['t']} angle", CL["a"], FIX["b"], CL["H"],
         holes=[(-CL["g"], ZA), (CL["g"], ZB)], cutA=HA,
         notes=[f"Leg A cut away above {HA}.", f"Round {HOLE} holes {CL['g']} from the heel: leg A {ZA} up, leg B {ZB} up.",
                f"HANDED: {P.n('xcf') // 2} as drawn, {P.n('xcf') // 2} mirror image."]),
    part("A3", "Sliding crossing cleat", P.n("xcs"), f"{CL['a']} x {SL['b']} x {CL['t']} angle ({CL['a']} leg = leg A)", CL["a"], SL["b"], CL["H"],
         holes=[(-CL["g"], ZA)], slots=[(SL["c0"], SL["c1"], ZB, SL["slot_w"])], cutA=HA,
         notes=[f"Leg A ({CL['a']}) cut away above {HA}; round {HOLE} hole {CL['g']} from the heel, {ZA} up.",
                f"Leg B ({SL['b']}): {SL['slot_w']} wide slot {ZB} up, end centres {SL['c0']} and {SL['c1']} from the heel.",
                f"HANDED: {P.n('xcs') // 2} as drawn, {P.n('xcs') // 2} mirror image."]),
    part("A15", "Edge bracket", P.n("ecl"), f"{E['a']} x {E['a']} x {E['t']} angle", E["a"], E["a"], E["L"],
         holes=[(s * E["g"], z - E["z0"]) for s in (-1, 1) for z in E["zh"]],
         notes=[f"Two round {HOLE} holes in each leg, {E['g']} from the heel, {E['zh'][0] - E['z0']} and {E['zh'][1] - E['z0']} up."]),
    part("A7", "Noggin cleat", P.n("ncl"), f"{NC['leg']} x {NC['leg']} x {NC['t']} angle", NC["leg"], NC["leg"], NC["L"], dia=PILOT, legs=("N", "P"),
         holes=[(-NC["gauge"], z) for z in NC["zn"]] + [(NC["gauge"], z) for z in NC["zp"]],
         notes=[f"Leg N (on the noggin web): {PIL}, {NC['gauge']} from the heel, {NC['zn'][0]} and {NC['zn'][1]} up.",
                f"Leg P (on the purlin web): same, {NC['zp'][0]} and {NC['zp'][1]} up. Not handed: turn over for the other side."]),
    part("A12", "Door-post stiffener", P.n("stf"), f"{ST['leg']} x {ST['leg']} x {ST['t']} angle", ST["leg"], ST["leg"], round(ST["L"]), snipe=P.SNIPE or 0,
         dia=PILOT, holes=[(-G12, z) for z in Z12],
         notes=[f"Nominal {round(ST['L'])} long: cut to the clear height measured in the first rolled purlins. Heel sniped {P.SNIPE} x {P.SNIPE} both ends.",
                f"Leg A only: {len(Z12)} {PIL}, {G12:g} from the heel, {' / '.join(map(str, Z12))} up from the bottom end.",
                f"HANDED: {P.n('stf') // 2} as drawn, {P.n('stf') // 2} mirror image (same blank, folded the other way)."]),
    part("A18", "Bearing stiffener in C1", P.n("bsc"), f"{BR['leg']} x {BR['leg']} x {BR['t']} angle", BR["leg"], BR["leg"], round(BR["L"]), snipe=P.SNIPE18 or 0,
         dia=PILOT, holes=[(-BS_G, z) for z in BSC_Z],
         notes=[f"Nominal {round(BR['L'])} long: cut to the clear height measured in the first rolled purlins. Heel sniped {P.SNIPE18} x {P.SNIPE18} both ends.",
                f"Leg A (the flat leg, on C1's web) only: 3 {PIL}, {BS_G} from the heel, {' / '.join(map(str, BSC_Z))} up from the bottom end.",
                "Mark these 'C1': the ones in the rail purlins have holes higher up.",
                f"HANDED: {P.n('bsc') // 2} as drawn, {P.n('bsc') // 2} mirror image (same blank, folded the other way)."]),
    part("A18", "Bearing stiffener in rail purlin", P.n("bsl"), f"{BR['leg']} x {BR['leg']} x {BR['t']} angle", BR["leg"], BR["leg"], round(BR["L"]), snipe=P.SNIPE18 or 0,
         dia=PILOT, holes=[(-BS_G, z) for z in BSL_Z],
         notes=[f"Nominal {round(BR['L'])} long: cut to the clear height measured in the first rolled purlins. Heel sniped {P.SNIPE18} x {P.SNIPE18} both ends.",
                f"Leg A (the flat leg, on the purlin web) only: 3 {PIL}, {BS_G} from the heel, {' / '.join(map(str, BSL_Z))} up from the bottom end.",
                "Mark these 'RP': the ones in C1 have holes lower down.",
                f"HANDED: {P.n('bsl') // 2} as drawn, {P.n('bsl') // 2} mirror image (same blank, folded the other way)."]),
    part("A17", "Corner cover ledge", P.n("cpl"), "50 x 50 x 3 angle", 50, 50, 810, notes=["No holes: 3 F3c screws through it on site. Not handed."]),
]
COMMON = ["FOLD IN-HOUSE from your 3 mm strip: one 90 deg fold, inside radius about 3. Left: the folded part opened out, outside faces,",
          "outside sizes after folding (these govern); holes and slots measured from the outside face of the other leg. Right: the flat blank,",
          "drawn from the outside face (fold away from you), a guide only: set it for your own press. NOT GALVANISED: coat them yourselves.",
          f"Oven floor platform, rev {REV}. Check against plan sheet 08 (fab) before cutting.",
          "The pilot holes in A7, A12 and A18 are extra to sheet 08 (it shows the screws driven on site), at the same screw positions."]


K = 0.33


def bend(t):
    """Bend allowance and deduction for one 90 degree fold, inside radius t."""
    ba = math.pi / 2 * (t + K * t)
    return ba, 2 * (t + t) - ba


def draw_flat(msp, p, ox, oy):
    """Flat blank, bend centre line at x = 0, drawn from the outside face. Returns the blank's half widths."""
    a, b, L, cut, sn, t = p["a"], p["b"], p["L"], p["cutA"], p["snipe"], p["t"]
    ba, bd = bend(t)
    h = ba / 2
    xa, xb = -(a - bd / 2), b - bd / 2
    sf = sn - bd / 2 if sn else 0             # the snipe is 'sn' along each outside face: less on the blank
    pts = [(xa, 0)] + ([(-sf, 0), (0, sn), (sf, 0)] if sn else []) + [(xb, 0), (xb, L)]
    if cut:                                   # the fold stops at the cut: a relief t wide through the bend; above it the
        pts += [(0, L), (0, cut + t), (h + t, cut + t), (h + t, cut), (xa, cut)]   # edge is on the bend line, inside the heel face
    else:
        pts += ([(sf, L), (0, L - sn), (-sf, L)] if sn else []) + [(xa, L)]
    msp.add_lwpolyline([(x + ox, y + oy) for x, y in pts], close=True, dxfattribs={"layer": "CUT"})
    msp.add_line((ox, oy + sn), (ox, oy + (cut if cut else L - sn)), dxfattribs={"layer": "BEND", "linetype": "DASHDOT"})
    fx = lambda x: math.copysign(abs(x) - bd / 2, x)
    for x, y in p["holes"]:
        msp.add_circle((fx(x) + ox, y + oy), p["dia"] / 2, dxfattribs={"layer": "HOLES"})
    for x0, x1, y, w in p["slots"]:
        r = w / 2; x0, x1 = fx(x0), fx(x1)
        msp.add_line((x0 + ox, y + r + oy), (x1 + ox, y + r + oy), dxfattribs={"layer": "HOLES"})
        msp.add_line((x0 + ox, y - r + oy), (x1 + ox, y - r + oy), dxfattribs={"layer": "HOLES"})
        msp.add_arc((x1 + ox, y + oy), r, -90, 90, dxfattribs={"layer": "HOLES"})
        msp.add_arc((x0 + ox, y + oy), r, 90, 270, dxfattribs={"layer": "HOLES"})
    D = dict(dimstyle="BR")
    hd = lambda x0, x1, y, base: msp.add_linear_dim(base=(ox, oy + base), p1=(x0 + ox, oy + y), p2=(x1 + ox, oy + y), angle=0, **D).render()
    vd = lambda y0, y1, x, base: msp.add_linear_dim(base=(ox + base, oy), p1=(x + ox, y0 + oy), p2=(x + ox, y1 + oy), angle=90, **D).render()
    hd(xa, xb, 0, -28); hd(xa, 0, 0, -14); hd(0, xb, 0, -14)
    vd(0, L, xb, xb + 14)
    xs = sorted(set(fx(x) for x, _ in p["holes"]) | set(v for x0, x1, _, _ in p["slots"] for v in (fx(x0), fx(x1))))
    for i, x in enumerate(xs):
        hd(0, x, L, L + 14 + 12 * i)
    if cut:
        vd(0, cut, xa, xa - 14); vd(cut, cut + t, h + t, xb + 28); hd(0, h + t, cut, cut - 10)
    tx = lambda s_, x, y, hh=3.5: msp.add_text(s_, height=hh, dxfattribs={"layer": "TEXT"}).set_placement((x + ox, y + oy), align=TextEntityAlignment.MIDDLE_CENTER)
    nh = len(xs)
    tx("FLAT BLANK (guide)", (xa + xb) / 2, L + 26 + 12 * nh, 4)
    tx(f"bend line: fold 90 deg, inside R {t}", (xa + xb) / 2, L + 19 + 12 * nh, 2.5)
    return xa, xb, bd


def draw(msp, p, ox=0.0, oy=0.0):
    a, b, L, cut, sn = p["a"], p["b"], p["L"], p["cutA"], p["snipe"]
    hA = cut if cut else L
    # outline: leg A (x -a..0, up to hA), leg B (0..b, full length); heel snipes as V notches at both ends
    pts = [(-a, 0)]
    pts += [(-sn, 0), (0, sn), (sn, 0)] if sn else [(0, 0)]
    pts += [(b, 0), (b, L)]
    pts += [(sn, L), (0, L - sn)] if sn else [(0, L)]
    if cut:
        tt = p["t"]; e = bend(tt)[1] / 2
        pts[-1:] = [(e, L), (e, cut + tt), (3 * tt, cut + tt), (3 * tt, cut), (0, cut)]
    elif sn:
        pts += [(-sn, L)]
    pts += [(-a, hA)]
    msp.add_lwpolyline([(x + ox, y + oy) for x, y in pts], close=True, dxfattribs={"layer": "CUT"})
    msp.add_line((ox, oy + (sn if sn else 0)), (ox, oy + (hA if cut else L - sn)), dxfattribs={"layer": "HEEL", "linetype": "DASHED"})
    for x, y in p["holes"]:
        msp.add_circle((x + ox, y + oy), p["dia"] / 2, dxfattribs={"layer": "HOLES"})
        msp.add_line((x + ox - 6, y + oy), (x + ox + 6, y + oy), dxfattribs={"layer": "HEEL"})
        msp.add_line((x + ox, y + oy - 6), (x + ox, y + oy + 6), dxfattribs={"layer": "HEEL"})
    for x0, x1, y, w in p["slots"]:
        r = w / 2
        msp.add_line((x0 + ox, y + r + oy), (x1 + ox, y + r + oy), dxfattribs={"layer": "HOLES"})
        msp.add_line((x0 + ox, y - r + oy), (x1 + ox, y - r + oy), dxfattribs={"layer": "HOLES"})
        msp.add_arc((x1 + ox, y + oy), r, -90, 90, dxfattribs={"layer": "HOLES"})
        msp.add_arc((x0 + ox, y + oy), r, 90, 270, dxfattribs={"layer": "HOLES"})
    # dimensions
    D = dict(dimstyle="BR")
    def hd(x0, x1, y, base):
        msp.add_linear_dim(base=(ox, oy + base), p1=(x0 + ox, oy + y), p2=(x1 + ox, oy + y), angle=0, **D).render()
    def vd(y0, y1, x, base):
        msp.add_linear_dim(base=(ox + base, oy), p1=(x + ox, y0 + oy), p2=(x + ox, y1 + oy), angle=90, **D).render()
    hd(-a, 0, 0, -14); hd(0, b, 0, -14)
    vd(0, L, b, b + 14)
    if cut:
        vd(0, cut, -a, -a - 14)
    hs = sorted(set(p["holes"]), key=lambda t: (t[0], t[1]))
    gy = -42 if sn else -28
    for gx in sorted(set(x for x, _ in hs)):
        hd(0, gx, min(y for x, y in hs if x == gx), gy)
    for sg in (-1, 1):
        side = sorted((t for t in hs if (t[0] < 0) == (sg < 0)), key=lambda t: t[1])
        for i, (x, y) in enumerate(side):
            vd(0, y, x, (-a - 28 - 12 * i) if sg < 0 else (b + 28 + 12 * i))
    for x0, x1, y, w in p["slots"]:
        hd(0, x0, y, L + 14); hd(0, x1, y, L + 28)
        vd(0, y, x1, b + 28)
        vd(y - w / 2, y + w / 2, x1 + w / 2, b + 42)
    if sn:
        hd(0, sn, 0, -28); vd(0, sn, 0, -a - 14)
    # labels
    t = lambda s, x, y, h=3.5: msp.add_text(s, height=h, dxfattribs={"layer": "TEXT"}).set_placement((x + ox, y + oy), align=TextEntityAlignment.MIDDLE_CENTER)
    t(p["legs"][0], -a / 2, (hA if cut else L) - 10, 5); t(p["legs"][1], b / 2, L - 10, 5)
    nfold = len(set(x for x, _ in p["holes"]))
    t("FOLDED PART (outside sizes)", (b - a) / 2, L + 26 + 12 * max(nfold, 2 if p["slots"] else 0), 4)
    fa, fb, bd = draw_flat(msp, p, ox + b + 110 + (a - bend(p["t"])[1] / 2), oy)
    lines = [f"{p['mark']}  {p['name'].upper()}  -  {p['qty']} off", p["stock"] + f", {p['L']} long. Blank {fb - fa:.1f} wide (bend deduction {bd:.1f}, K {K})."] + p["notes"]
    if cut:
        lines.append(f"The fold stops at {cut}: relief {p['t']} wide, to {3 * p['t']} in from the heel face. Above it leg B's edge is on the blank's bend line,")
        lines.append(f"about {bd / 2:.0f} in from the heel face, so it stays clear of the cross purlin. Blanks are all the same: fold half one way, half the other.")
    y = -60
    for s in lines:
        msp.add_text(s, height=4 if s is lines[0] else 3, dxfattribs={"layer": "TEXT"}).set_placement((ox - a, oy + y))
        y -= 7
    return y


def new_doc():
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    for name, col in (("CUT", 7), ("HOLES", 1), ("HEEL", 8), ("BEND", 5), ("DIMS", 3), ("TEXT", 7)):
        doc.layers.add(name, color=col)
    ds = doc.dimstyles.new("BR")
    ds.dxf.dimtxt = 3; ds.dxf.dimasz = 2.5; ds.dxf.dimexe = 1.5; ds.dxf.dimexo = 1.5; ds.dxf.dimdec = 1; ds.dxf.dimzin = 8; ds.dxf.dimdsep = ord(".")
    ds.dxf.dimclrd = 3; ds.dxf.dimclre = 3; ds.dxf.dimclrt = 3; ds.dxf.dimtad = 1
    return doc


def notes(msp, x, y):
    for s in COMMON:
        msp.add_text(s, height=3, dxfattribs={"layer": "TEXT"}).set_placement((x, y)); y -= 6


def stop_dxf(path):
    """A10 end stop: rolled 150 x 75 x 10 angle, opened out from the outside faces. Heel at x = 0."""
    doc = new_doc(); msp = doc.modelspace(); s = SP
    H, cut = s["z1"] - s["z0"], s["cut"] - s["z0"]
    a, b, t = s["a"], s["b"], s["t"]
    msp.add_lwpolyline([(-a, 0), (0, 0), (0, cut), (b, cut), (b, H), (-a, H)], close=True, dxfattribs={"layer": "CUT"})
    msp.add_line((0, cut), (0, H), dxfattribs={"layer": "HEEL", "linetype": "DASHED"})
    zs = [z - s["z0"] for z in s["bz"]]
    for x in s["bx"]:
        for z in zs:
            msp.add_circle((-x, z), HOLE / 2, dxfattribs={"layer": "HOLES"})
    D = dict(dimstyle="BR")
    hd = lambda x0, x1, y, base: msp.add_linear_dim(base=(0, base), p1=(x0, y), p2=(x1, y), angle=0, **D).render()
    vd = lambda y0, y1, x, base: msp.add_linear_dim(base=(base, 0), p1=(x, y0), p2=(x, y1), angle=90, **D).render()
    hd(-a, 0, 0, -14); hd(0, b, cut, H + 14); vd(0, H, b, b + 28); vd(0, cut, b, b + 14)
    hd(-s["bx"][0], 0, 0, -26); hd(-s["bx"][1], 0, 0, -38); vd(0, zs[0], -a, -a - 14); vd(0, zs[1], -a, -a - 26)
    tx = lambda t_, x, y: msp.add_text(t_, height=3.5, dxfattribs={"layer": "TEXT"}).set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)
    tx(f"{a} LEG: ON THE PURLIN WEB", -a / 2, H - 20); tx(f"{b} LEG: FACE", b / 2, H - 20)
    y = -60
    for line in [f"A10  REAR RAIL END STOP  -  {P.n('stop')} off",
                 f"{a} x {b} x {t} angle, {H} long, cut from the spray booth's spare bar. Rolled angle, not folded. Opened out, outside faces.",
                 f"{a} leg: four {HOLE} holes, {s['bx'][0]} and {s['bx'][1]} from the heel, {zs[0]} and {zs[1]} up from the bottom end. M16 x 35, nuts inside the purlin.",
                 f"{b} leg: cut away for the bottom {cut}, flush with the inside face of the {a} leg. No weld. Both the same hand: as drawn.",
                 f"It stands on end behind the rail, the {b} leg pointing over the purlin, face at x = {s['x']}, top {s['z1']} above the packs.",
                 f"Oven floor platform, rev {REV}. Not galvanised."]:
        msp.add_text(line, height=4 if line.startswith("A10") else 3, dxfattribs={"layer": "TEXT"}).set_placement((-a, y)); y -= 7
    for e in msp.query("DIMENSION"):
        e.dxf.layer = "DIMS"
    doc.saveas(path + ".tmp"); os.replace(path + ".tmp", path)


def main():
    os.makedirs(OUT, exist_ok=True)
    allp = new_doc(); am = allp.modelspace(); ox = 0
    for p in PARTS:
        doc = new_doc(); msp = doc.modelspace()
        for e in list(msp):
            pass
        y = draw(msp, p)
        notes(msp, -p["a"], y - 4)
        for e in msp.query("DIMENSION"):
            e.dxf.layer = "DIMS"
        f = os.path.join(OUT, f"{p['mark']}-{p['name'].lower().replace(' ', '-')}.dxf")
        doc.saveas(f + ".tmp"); os.replace(f + ".tmp", f)
        draw(am, p, ox + p["a"] + 60, 0)
        ox += max(2 * (p["a"] + p["b"]) + 300, 460)
    notes(am, 0, -150)
    for e in am.query("DIMENSION"):
        e.dxf.layer = "DIMS"
    stop_dxf(os.path.join(OUT, "A10-rear-rail-end-stop.dxf"))
    f = os.path.join(OUT, "all-brackets.dxf")
    allp.saveas(f + ".tmp"); os.replace(f + ".tmp", f)
    for p in PARTS:
        print(f"{p['mark']:4} {p['qty']:4} off  {p['stock']}, {p['L']} long, {len(p['holes'])} holes, {len(p['slots'])} slots")
    print("->", OUT)


if __name__ == "__main__":
    main()
