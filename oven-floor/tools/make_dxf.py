#!/usr/bin/env python3
"""DXF drawings of the brackets and cleats, for cutting and drilling outside: one file a part, plus all on one sheet.

Every number comes from the model (geom.py / plans.py), the same as the fab sheet (08).
Each angle is drawn opened out: both legs laid flat side by side, outside faces up, the heel line between them.
This is a cutting and drilling picture of angle stock, not a sheet-metal unfold: cut it from the angle named.
Layers: CUT (outline), HOLES (holes and slots), HEEL (heel line), DIMS, TEXT. Units mm, 1:1.

usage: python3 tools/make_dxf.py [OUTDIR]     (default: brackets-dxf/ next to this folder's parent)
"""
import math, os, sys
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
REV = "H"


def part(mark, name, qty, stock, legA, legB, L, holes=(), slots=(), cutA=None, snipe=0, notes=()):
    """legA to the left of the heel (x < 0), legB to the right, length up the drawing (y).
    holes: (x, y) centres, diameter HOLE. slots: (x0, x1, y, width), x0/x1 the end centres.
    cutA: leg A cut away above this height. snipe: heel notch this deep at both ends."""
    return dict(mark=mark, name=name, qty=qty, stock=stock, a=legA, b=legB, L=L, holes=list(holes), slots=list(slots),
                cutA=cutA, snipe=snipe, notes=list(notes))


PARTS = [
    part("A2", "Fixed crossing cleat", P.n("xcf"), f"{CL['a']} x {FIX['b']} x {CL['t']} angle", CL["a"], FIX["b"], CL["H"],
         holes=[(-CL["g"], ZA), (CL["g"], ZB)], cutA=HA,
         notes=[f"Leg A cut away above {HA}.", f"Round {HOLE} holes {CL['g']} from the heel: leg A {ZA} up, leg B {ZB} up.",
                f"Handed: {P.n('xcf') // 2} as drawn, {P.n('xcf') // 2} mirror image."]),
    part("A3", "Sliding crossing cleat", P.n("xcs"), f"{CL['a']} x {SL['b']} x {CL['t']} angle ({CL['a']} leg = leg A)", CL["a"], SL["b"], CL["H"],
         holes=[(-CL["g"], ZA)], slots=[(SL["c0"], SL["c1"], ZB, SL["slot_w"])], cutA=HA,
         notes=[f"Leg A ({CL['a']}) cut away above {HA}; round {HOLE} hole {CL['g']} from the heel, {ZA} up.",
                f"Leg B ({SL['b']}): {SL['slot_w']} wide slot {ZB} up, end centres {SL['c0']} and {SL['c1']} from the heel.",
                f"Handed: {P.n('xcs') // 2} as drawn, {P.n('xcs') // 2} mirror image."]),
    part("A15", "Edge bracket", P.n("ecl"), f"{E['a']} x {E['a']} x {E['t']} angle", E["a"], E["a"], E["L"],
         holes=[(s * E["g"], z - E["z0"]) for s in (-1, 1) for z in E["zh"]],
         notes=[f"Two round {HOLE} holes in each leg, {E['g']} from the heel, {E['zh'][0] - E['z0']} and {E['zh'][1] - E['z0']} up."]),
    part("A7", "Noggin cleat", P.n("ncl"), f"{NC['leg']} x {NC['leg']} x {NC['t']} angle", NC["leg"], NC["leg"], NC["L"],
         notes=["No holes: self-drilling screws on site."]),
    part("A12", "Door-post stiffener", P.n("stf"), f"{ST['leg']} x {ST['leg']} x {ST['t']} angle", ST["leg"], ST["leg"], round(ST["L"]), snipe=P.SNIPE or 0,
         notes=[f"Nominal {round(ST['L'])} long: cut to the clear height measured in the first rolled purlins.",
                f"Heel sniped {P.SNIPE} x {P.SNIPE} both ends. No holes: screws on site."]),
    part("A18", "Bearing stiffener", P.n("bsc") + P.n("bsl"), f"{BR['leg']} x {BR['leg']} x {BR['t']} angle", BR["leg"], BR["leg"], round(BR["L"]), snipe=P.SNIPE18 or 0,
         notes=[f"Nominal {round(BR['L'])} long: cut to the clear height measured in the first rolled purlins.",
                f"Heel sniped {P.SNIPE18} x {P.SNIPE18} both ends. No holes: screws on site."]),
    part("A10", "Rear rail end stop", P.n("stop"), f"{SP['leg']} x {SP['leg']} x {SP['t']} angle", SP["leg"], SP["leg"], SP["L"],
         notes=["No holes. Welded across the rail base plate in the shop."]),
]
COMMON = ["Opened-out view of the outside faces, heel line dashed: cut from the angle named, not folded.",
          "Holes and slots measured on the outside face. Hot-dip galvanised after cutting and drilling.",
          f"Oven floor platform, rev {REV}. Check against plan sheet 08 (fab) before cutting."]


def draw(msp, p, ox=0.0, oy=0.0):
    a, b, L, cut, sn = p["a"], p["b"], p["L"], p["cutA"], p["snipe"]
    hA = cut if cut else L
    # outline: leg A (x -a..0, up to hA), leg B (0..b, full length); heel snipes as V notches at both ends
    pts = [(-a, 0)]
    pts += [(-sn, 0), (0, sn), (sn, 0)] if sn else [(0, 0)]
    pts += [(b, 0), (b, L)]
    pts += [(sn, L), (0, L - sn)] if sn else [(0, L)]
    if cut:
        pts += [(0, hA)]
    elif sn:
        pts += [(-sn, L)]
    pts += [(-a, hA)]
    msp.add_lwpolyline([(x + ox, y + oy) for x, y in pts], close=True, dxfattribs={"layer": "CUT"})
    msp.add_line((ox, oy + (sn if sn else 0)), (ox, oy + (hA if cut else L - sn)), dxfattribs={"layer": "HEEL", "linetype": "DASHED"})
    for x, y in p["holes"]:
        msp.add_circle((x + ox, y + oy), HOLE / 2, dxfattribs={"layer": "HOLES"})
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
    for x, y in hs:
        hd(0, x, y, -28 if y < L / 2 else L + 14) if True else None
        vd(0, y, x, (-a - 28) if x < 0 else (b + 28 + (14 if y > L / 2 else 0)))
    for x0, x1, y, w in p["slots"]:
        hd(0, x0, y, L + 14); hd(0, x1, y, L + 28)
        vd(0, y, x1, b + 28)
        vd(y - w / 2, y + w / 2, x1 + w / 2, b + 42)
    if sn:
        hd(0, sn, 0, -28); vd(0, sn, 0, -a - 14)
    # labels
    t = lambda s, x, y, h=3.5: msp.add_text(s, height=h, dxfattribs={"layer": "TEXT"}).set_placement((x + ox, y + oy), align=TextEntityAlignment.MIDDLE_CENTER)
    t("A", -a / 2, (hA if cut else L) - 10, 5); t("B", b / 2, L - 10, 5)
    lines = [f"{p['mark']}  {p['name'].upper()}  -  {p['qty']} off", p["stock"] + f", {p['L']} long"] + p["notes"]
    y = -50
    for s in lines:
        msp.add_text(s, height=4 if s is lines[0] else 3, dxfattribs={"layer": "TEXT"}).set_placement((ox - a, oy + y))
        y -= 7
    return y


def new_doc():
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    for name, col in (("CUT", 7), ("HOLES", 1), ("HEEL", 8), ("DIMS", 3), ("TEXT", 7)):
        doc.layers.add(name, color=col)
    ds = doc.dimstyles.new("BR")
    ds.dxf.dimtxt = 3; ds.dxf.dimasz = 2.5; ds.dxf.dimexe = 1.5; ds.dxf.dimexo = 1.5; ds.dxf.dimdec = 0
    ds.dxf.dimclrd = 3; ds.dxf.dimclre = 3; ds.dxf.dimclrt = 3; ds.dxf.dimtad = 1
    return doc


def notes(msp, x, y):
    for s in COMMON:
        msp.add_text(s, height=3, dxfattribs={"layer": "TEXT"}).set_placement((x, y)); y -= 6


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
        ox += p["a"] + p["b"] + 190
    notes(am, 0, -140)
    for e in am.query("DIMENSION"):
        e.dxf.layer = "DIMS"
    f = os.path.join(OUT, "all-brackets.dxf")
    allp.saveas(f + ".tmp"); os.replace(f + ".tmp", f)
    for p in PARTS:
        print(f"{p['mark']:4} {p['qty']:4} off  {p['stock']}, {p['L']} long, {len(p['holes'])} holes, {len(p['slots'])} slots")
    print("->", OUT)


if __name__ == "__main__":
    main()
