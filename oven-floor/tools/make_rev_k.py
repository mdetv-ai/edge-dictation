#!/usr/bin/env python3
"""Rev K (cost-cut) parts list and in-house bracket drawings.

Rev K = rev J (lane V rail and flat rail, four cross rails: made in another chat, its model is not in this folder)
with the cost cuts listed in rev-K/README.md. Until the rev J model is merged here this script builds rev K's list
from two sources: the frame rows of this folder's rev H model (rev J left the frame alone) and the rev J rail-layer
rows typed in below from Oven-floor-and-extraction-parts-GROK.csv.

Writes rev-K/oven-floor-parts-revK-GROK.csv, rev-K/brackets-dxf/*.dxf and rev-K/summary.json.
usage: python3 tools/make_rev_k.py
"""
import csv, json, math, os, sys
import ezdxf
from ezdxf.enums import TextEntityAlignment

here = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(here)
sys.path.insert(0, R); sys.path.insert(0, here)
import make_dxf as M       # noqa: E402

OUT = os.path.join(R, "rev-K")
PACK = "Oven floor platform rev K"
RHO = 7.85e-6
INH, STK, BUY, OFF = "In-house: do not price", "Stock steel, cut to length", "Bought item", "Offcut you have: do not price"
T = 3                                                       # every cleat, bracket and stiffener: your 3 mm strip, folded in-house
rows = []


def add(mark, desc, how, t, q, L, W, each, use):
    rows.append([PACK, mark, desc, how, f"{t:g}" if t != "" else "", q, f"{L:g}" if L != "" else "", f"{W:g}" if W != "" else "",
                 f"{each:.2f}" if each != "" else "", f"{each * q:.1f}" if each != "" else "", use])


# ---------------------------------------------------------------- brackets: 3 mm, folded in-house
QTY = {"Noggin cleat": 82}                                  # rev J: 58 + 24 for the four cross-rail noggin rows
for p in M.PARTS:
    p["t"] = T
    p["qty"] = QTY.get(p["name"], p["qty"])
    p["stock"] = f"{T} strip folded to {p['a']} x {p['b']}"
    p["notes"] = [s.replace("58", "82") if p["mark"] == "A7" else s for s in p["notes"]]
PARTS = [p for p in M.PARTS if p["mark"] != "A10"]
PARTS.append(M.part("A17", "Corner cover ledge", 2, f"50 x 50 x {T} angle", 50, 50, 810,
                    notes=["No holes: 3 F3c screws through it on site.", "Not handed."]))
PARTS[-1]["stock"] = f"{T} strip folded to 50 x 50"
M.PARTS = PARTS
M.REV = "K"
M.OUT = os.path.join(OUT, "brackets-dxf")
M.COMMON = ["FOLD IN-HOUSE from your 3 mm strip: one 90 deg fold, inside radius about 3. Left: the folded part opened out, outside faces,",
            "outside sizes after folding (these govern); holes and slots measured from the outside face of the other leg. Right: the flat blank,",
            "drawn from the outside face (fold away from you): a guide, set it for your own press. Not galvanised: coat them yourselves.",
            "Oven floor platform, rev K (cost cut): every cleat and bracket was 6 mm and is now 3 mm. Hole positions are unchanged.",
            "Sliding cleat sleeves (26.9 x 3.2 CHS) are now 4.5 long: 1.5 longer than the 3 mm leg."]


def blank(p):
    ba, bd = M.bend(p["t"])
    w = p["a"] + p["b"] - bd
    area = w * p["L"]
    if p["cutA"]:
        area -= (p["a"] - bd / 2) * (p["L"] - p["cutA"]) + (ba / 2 + p["t"]) * p["t"]
    if p["snipe"]:
        area -= 2 * (p["snipe"] - bd / 2) * p["snipe"]
    area -= len(p["holes"]) * math.pi * (p["dia"] / 2) ** 2
    area -= sum((x1 - x0) * wd + math.pi * (wd / 2) ** 2 for x0, x1, _, wd in p["slots"])
    return round(w, 1), area * p["t"] * RHO


# ---------------------------------------------------------------- the end stop: an angle offcut, bolted
STOP = dict(a=75, b=150, t=10, L=140, hx=(32.5, 62.0), hy=(90, 120), d=11)


def stop_dxf(path):
    doc = M.new_doc(); msp = doc.modelspace(); s = STOP
    msp.add_lwpolyline([(-s["a"], 0), (s["b"], 0), (s["b"], s["L"]), (-s["a"], s["L"])], close=True, dxfattribs={"layer": "CUT"})
    msp.add_line((0, 0), (0, s["L"]), dxfattribs={"layer": "HEEL", "linetype": "DASHED"})
    for x in s["hx"]:
        for y in s["hy"]:
            msp.add_circle((-x, y), s["d"] / 2, dxfattribs={"layer": "HOLES"})
    D = dict(dimstyle="BR")
    hd = lambda x0, x1, y, base: msp.add_linear_dim(base=(0, base), p1=(x0, y), p2=(x1, y), angle=0, **D).render()
    vd = lambda y0, y1, x, base: msp.add_linear_dim(base=(base, 0), p1=(x, y0), p2=(x, y1), angle=90, **D).render()
    hd(-s["a"], 0, 0, -14); hd(0, s["b"], 0, -14); vd(0, s["L"], s["b"], s["b"] + 14)
    hd(-s["hx"][0], 0, s["L"], s["L"] + 14); hd(-s["hx"][1], 0, s["L"], s["L"] + 26)
    vd(0, s["hy"][0], -s["a"], -s["a"] - 14); vd(0, s["hy"][1], -s["a"], -s["a"] - 26)
    tx = lambda t_, x, y, h=4: msp.add_text(t_, height=h, dxfattribs={"layer": "TEXT"}).set_placement((x, y), align=TextEntityAlignment.MIDDLE_CENTER)
    tx("FOOT (75 leg)", -s["a"] / 2, 20, 3.5); tx("UPRIGHT (150 leg)", s["b"] / 2, s["L"] / 2, 3.5)
    y = -60
    for line in ["A10  REAR RAIL END STOP  -  2 off",
                 "150 x 75 x 10 angle, 140 long, cut from the spray booth's spare bar. Opened out, outside faces. Not folded: it is rolled angle.",
                 "75 leg down as the foot, 150 leg up, face toward the door at x = 10 800. Top 608 above the packs.",
                 f"Four {s['d']} holes in the foot for M10: {s['hx'][0]:g} and {s['hx'][1]:g} from the heel, {s['hy'][0]} and {s['hy'][1]} from the end shown at the bottom.",
                 "The bottom end as drawn is 70 on the web side of the rail line: the holes land 20 and 50 from the rail line, over the purlin's top flange.",
                 "Bolted, not welded: 4 x M10 x 40 with flange heads through the foot, the 3 mm base plate and 13 spacers into M10 rivnuts in the purlin flange.",
                 "Both the same (not handed). Oven floor platform, rev K."]:
        msp.add_text(line, height=4 if line.startswith("A10") else 3, dxfattribs={"layer": "TEXT"}).set_placement((-s["a"], y)); y -= 7
    for e in msp.query("DIMENSION"):
        e.dxf.layer = "DIMS"
    doc.saveas(path + ".tmp"); os.replace(path + ".tmp", path)


# ---------------------------------------------------------------- the frame rows: from this folder's model (rev J did not touch them)
src = list(csv.reader(open(os.path.join(R, "oven-floor-parts-GROK.csv"))))
head, old = src[0], src[1:]
NOG_J = {"992": 20, "739": 8, "394": 10, "149": 4}          # rev J noggin counts by length (12 more for the cross-rail rows)
for r in old:
    mark, desc, how, t, q, L, W, each, tot, use = r[1:]
    if mark in ("A1", "A14", "A4", "A5", "A16") or mark.startswith("A6"):
        q = NOG_J[L] if mark.startswith("A6") else int(q)
        add("A6" if mark.startswith("A6") else mark, desc, INH, float(t), q, float(L), float(W), float(each), use)
    elif mark == "S1" or mark in ("S12", "S12f", "S10", "S10a", "S11"):
        add(mark, desc, INH, float(t), int(q), float(L), float(W), float(each), use)
    elif mark == "N3":
        add(mark, desc, BUY, float(t), int(q), "", float(W), "", use)

for p in PARTS:
    w, kg = blank(p)
    hand = f" Handed {p['qty'] // 2} + {p['qty'] // 2}." if any("HANDED" in s for s in p["notes"]) else ""
    add(p["mark"], f"{p['name']}: {p['stock']}, {p['L']} long, flat blank {w} x {p['L']}", INH, T, p["qty"], p["L"], w, kg,
        "Was 6 mm bought in (3 mm for A7, A12, A17, A18): now folded in-house from your 3 mm strip." + hand + " DXF in rev-K/brackets-dxf")

# ---------------------------------------------------------------- rail layer: rev J's pieces, rev K's make-up
# base plate: was 180 x 10 flat on a 30 x 8 runner. Now a 3 mm tray (180 top, 12 lips down, blank 192.5) on a 30 x 15 runner: the tray top,
# and so every rail top, stays where rev J has it.
TRAY_W = 180 + 2 * 12 - 2 * M.bend(3)[1]
A8 = [(2994, 2, "flat-rail line, door end, in two lengths (your sheet is 3 000 long)"), (2444, 2, "flat-rail line, rear end, in two lengths"),
      (2588, 1, "V-rail line"), (2330, 2, "V-rail line"), (1388, 1, "V-rail line"), (1030, 1, "V-rail line, rear: carries an end stop"), (930, 1, "V-rail line"),
      (697, 2, "apron")]
for L, q, where in A8:
    add("A8", f"Rail base plate: 3 mm sheet folded to a tray, 180 top with a 12 lip down each edge, flat blank {TRAY_W:.1f} x {L}", INH, 3, q, L, round(TRAY_W, 1),
        L * TRAY_W * 3 * RHO, f"Was 180 x 10 flat. {where.capitalize()}. Slots 17 x 30 and one round 13 hole as before, 50 off the rail line.")
A13 = [(5968, 1), (4868, 1), (2568, 1), (2310, 2), (1368, 1), (1010, 1), (910, 1), (677, 2)]
for L, q in A13:
    add("A13", "Runner 30 x 15 flat (40 x 15 if 30 x 15 is not listed), centred under the rail", STK, 15, q, L, 30, L * 30 * 15 * RHO,
        "Was 30 x 8, welded. Now 15 thick, so the 3 mm plate's top stays at the old level; screwed to the plate, not welded. Drilled and tapped.")
A9 = [(2588, 1), (2330, 2), (1388, 1), (930, 1), (920, 1), (697, 1)]
for L, q in A9:
    add("A9", "V lane rail, 25 x 25 x 5 angle, apex up", STK, 5, q, L, 25, L * 2.05 / 1000, "As rev J. Stitch welded to its base plate: the only welds left.")
for L, q in [(5988, 1), (4778, 1), (697, 1)]:
    add("A19", "Flat lane rail, 50 x 10 flat bar, countersunk for M8 at 500 centres", STK, 10, q, L, 50, L * 50 * 10 * RHO,
        "As rev J, but bolted through the plate into the runner, not welded.")
add("A20", "Platform cross rail, 60 x 5 flat bar, 2 260 long", STK, 5, 4, 2260, 60, 2260 * 60 * 5 * RHO, "As rev J: unchanged.")
add("A10", "End stop: 150 x 75 x 10 angle, 140 long, four 11 holes in the 75 foot", OFF, 10, 2, 140, 225, 140 * 17.0 / 1000,
    "Was 100 x 100 x 10, welded. Cut from the spray booth's spare 150 x 75 x 10 bar; bolted with 4 x M10 into rivnuts. DXF in rev-K/brackets-dxf")

# ---------------------------------------------------------------- floor pans: 1.2 galv (was 3), lapped on L3 and L4 so the cover strips go
PT = 1.2
PANS = [("S5a", 677 + 75, 2990, 1, "left outer run, first piece, notched at the front wall, 80 upstand"),
        ("S5", 677 + 75, 2990, 2, "left outer run, 80 upstand"), ("S6", 677 + 75, 2355, 1, "left outer run, rear piece, 80 upstand"),
        ("S5a", 616 + 75, 2990, 1, "right outer run, first piece, notched at the front wall, 80 upstand"),
        ("S5", 616 + 75, 2990, 2, "right outer run, 80 upstand"), ("S6", 616 + 75, 2355, 1, "right outer run, rear piece, 80 upstand")]
for w, nm in ((1050, "run 2 (laps 50 on L3 and on L4)"), (393, "run 3 (laps 50 on L4)"), (852, "run 4")):
    PANS += [("S3", w, 2747, 1, nm), ("S3", w, 2334, 3, nm), ("S4", w, 1162, 1, nm)]
for mark, w, L, q, where in PANS:
    add(mark, f"Floor pan, {PT:g} mm galv sheet" + (", folded 80 upstand" if "upstand" in where else ""), INH, PT, q, L, w, L * w * PT * RHO,
        f"Was 3 mm. {where.capitalize()}.")

# ---------------------------------------------------------------- apron plates: your 3 mm sheet (was 6 mm chequer, laser cut)
for mark, L, w, q, nm in [("S9", 1177, 542, 1, "Apron infill, left"), ("S9", 814, 542, 1, "Apron infill"), ("S9", 542, 214, 1, "Apron infill"),
                          ("S9a", 873, 490, 4, "Corner cover, TWO LAYERS each (4 pieces for 2 covers)"), ("S9b", 454, 190, 2, "Threshold cover")]:
    add(mark, f"{nm}: 3 mm sheet, holes 6.5 drilled in-house", INH, 3, q, L, w, L * w * 3 * RHO, "Was 6 mm chequer plate, laser cut.")

# ---------------------------------------------------------------- packs: sheared from your offcuts
NPK = 168
for t, n in ((3, 400), (2.5, 170), (1.2, 340)):
    add("F7", f"Pack plate 75 x 75 x {t:g}, sheared from offcut sheet", INH, t, n, 75, 75, 75 * 75 * t * RHO,
        f"Packs at {NPK} spots, up to 6 plates a pack, thickest on top. ALLOWANCE: real numbers come from the slab survey, plus 15 %. Was 1, 2, 5 and 10 mm, the thick ones laser cut.")

os.makedirs(os.path.join(OUT, "brackets-dxf"), exist_ok=True)
M.main()
stop_dxf(os.path.join(OUT, "brackets-dxf", "A10-rear-rail-end-stop.dxf"))
out = os.path.join(OUT, "oven-floor-parts-revK-GROK.csv")
with open(out + ".tmp", "w", newline="") as f:
    w = csv.writer(f); w.writerow(head); w.writerows(rows)
os.replace(out + ".tmp", out)
tot, by = {}, {}
for r in rows:
    if r[9]:
        tot[r[3]] = tot.get(r[3], 0) + float(r[9])
        by[r[1]] = by.get(r[1], 0) + float(r[9])
json.dump(dict(rows=len(rows), by_how={k: round(v, 1) for k, v in tot.items()}, by_mark={k: round(v, 1) for k, v in by.items()}),
          open(os.path.join(OUT, "summary.json"), "w"), indent=1)
print(len(rows), "rows ->", out)
for k, v in tot.items():
    print(f"  {k}: {v:.0f} kg")
print({k: round(v, 1) for k, v in by.items()})
