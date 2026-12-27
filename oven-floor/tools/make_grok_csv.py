#!/usr/bin/env python3
"""Parts list for pricing, no fixings: oven-floor-parts-GROK.csv, one row per part size.

Every size and quantity comes from the model (plans.CUT / plans.SHEET and the bracket data in make_dxf).
usage: python3 tools/make_grok_csv.py
"""
import csv, math, os, re, sys

here = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(here)
sys.path.insert(0, R); sys.path.insert(0, here)
import plans as P          # noqa: E402
import make_dxf as M       # noqa: E402

PACK = f"Oven floor platform rev {P.REV}"
RHO = 7.85e-6              # kg per mm3
INH, STK, LAS, FOLD, BUY = ("In-house: do not price", "Stock steel, cut to length", "Laser cut plate", "Laser cut and folded", "Bought item")
OFF = "Offcut you have: do not price"
CHQ = 50.0                 # kg per m2, 6 mm chequer plate
rows = []


def add(mark, desc, how, t, q, L, W, each, use):
    rows.append([PACK, mark, desc, how, f"{t:g}" if t != "" else "", q, f"{L:g}" if L != "" else "", f"{W:g}" if W != "" else "",
                 f"{each:.2f}" if each != "" else "", f"{each * q:.1f}" if each != "" else "", use])


def blank(p):
    """Flat blank width and net weight of a folded bracket, from the drawing data."""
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


BR = {}
for p in M.PARTS:
    BR.setdefault(p["mark"], []).append(p)
short = lambda s: re.split(r"[:;.]", s)[0].strip()

for mark, item, L, q, use, _ in P.CUT:
    L, q = float(L), int(q)
    if item.startswith("C220"):
        add(mark, "C220 x 70 x 20 x 2.5 C purlin, rolled from 400 wide coil", INH, 2.5, q, L, 400, L * 7.85 / 1000, short(use))
    elif mark in BR:
        for p in BR[mark]:
            w, kg = blank(p)
            note = ""
            hand = f"; handed {p['qty'] // 2} + {p['qty'] // 2}" if any("HANDED" in s for s in p["notes"]) else ""
            add(mark, f"{p['name']}: {p['stock']}, flat blank {w} x {p['L']}", INH, p["t"], p["qty"], p["L"], w, kg,
                short(use) + hand + note + ". DXF in oven-floor-brackets.zip")
    elif mark == "A10":
        add(mark, item + ", four 18 holes, one leg part cut away", OFF, 10, q, L, 225, L * 17.0 / 1000, short(use) + ". DXF in oven-floor-brackets.zip")
    elif mark == "A22":
        add(mark, item + ", sawn off finished rail", OFF, 10, q, L, 100, L * (7.85 + 2.18) / 1000, "Loose rail filler. Comes out of the A8 and A9 bars")
    elif "strip from the coil" in item:
        add(mark, "60 x 2.5 packer strip off your coil, 20 holes", INH, 2.5, q, L, 60, L * 60 * 2.5 * RHO, short(use))
    elif "channel" in item:
        w = round(P.FPK["w"] + 2 * P.FPK["h"] - 2 * M.bend(3)[1], 1)
        add(mark, f"{item}, flat blank {w}", INH, 3, q, L, w, L * w * 3 * RHO, short(use))
    else:
        a, b, c = [int(v) for v in re.findall(r"\d+", item)[:3]] if "angle" in item else [int(v) for v in re.findall(r"\d+", item)[:2]] + [0]
        kgm = {"30 x 30 x 5 angle": 2.18}[item] if c else a * b * RHO * 1000
        add(mark, item, STK, c or b, q, L, a, kgm * L / 1000, short(use) + ("" if mark.startswith("A9") else ". Holes and slots drilled in-house: plan sheets 08 and 14"))

for mark, item, size, q, use in P.SHEET:
    q = int(q)
    if mark == "S9":                                             # two sizes on one line in the model
        for (a, b, n) in re.findall(r"(\d+) x (\d+) \((\d+) off\)", size):
            add(mark, "3 mm sheet, 4 holes 6.5", INH, 3, int(n), int(a), int(b), int(a) * int(b) * 3 * RHO, use)
    elif mark == "S9a":
        a, b = map(int, re.match(r"(\d+) x (\d+)", size).groups())
        add(mark, "3 mm sheet, 6 holes 6.5, TWO LAYERS each cover", INH, 3, q * 2, a, b, a * b * 3 * RHO, short(use))
    elif "chequer" in item:
        a, b = map(int, re.match(r"(\d+) x (\d+)", size).groups())
        add(mark, "6 mm chequer plate, 6 holes 6.5", LAS, 6, q, a, b, a * b * CHQ / 1e6, short(use))
    elif mark in ("S12", "S12f"):
        t = float(item.split()[0])
        for nm, L, n in re.findall(r"([a-z ]+?) (\d+) \((\d+) off\)", size):
            add(mark, f"{t:g} mm folded U track, 52 inside x 40 legs ({nm.strip()})", INH, t, int(n), int(L), 135, int(L) * 135 * t * RHO, short(use))
    elif "flashing" in item:
        g = int(re.search(r"girth (\d+)", item).group(1)); L = int(re.match(r"(\d+)", size).group(1))
        add(mark, f"0.55 mm folded flashing, girth {g}", INH, 0.55, q, L, g, L * g * 0.55 * RHO, short(use))
    else:
        t = float(item.split()[0])
        m = re.search(r"blank about (\d+)\) x (\d+)", size)
        W, L = (int(m.group(1)), int(m.group(2))) if m else map(int, re.match(r"(\d+)(?: wide)? x (\d+)", size).groups())
        d = f"{t:g} mm sheet" + (", folded 80 upstand, notched" if m else ", notched for the end stop" if "notched" in size else "") if t > 2 else f"{t:g} mm strip"
        add(mark, d, INH, t, q, L, W, L * W * t * RHO, short(use))

npk = int(next(r for r in P.FIX if r[0] == "F7")[2])
for t in P.PACK_PLATES[::-1]:
    add("F7", f"Pack plate 75 x 75 x {t}", INH, t, npk * 2, 75, 75, 75 * 75 * t * RHO,
        f"Packs under the frame at {npk} spots. ALLOWANCE of two of each per spot: real numbers of each thickness come from the slab survey, plus 15 %")
ins = {r[0]: r for r in csv.reader(open(os.path.join(R, "oven-floor-cutting-list.csv"))) if r and r[0] in ("N1", "N1b", "N2", "N3")}
add("N1", "Rockwool slab 100 mm, 140 kg/m3 or denser, 1200 x 600", BUY, 100, int(ins["N1"][3].split()[0]), 1200, 600, 1.2 * 0.6 * 0.1 * 140, "Insulation layer 1, between the top purlins")
add("N1b", "Rockwool slab 120 mm, 140 kg/m3 or denser, 1200 x 600", BUY, 120, int(ins["N1b"][3].split()[0]), 1200, 600, 1.2 * 0.6 * 0.12 * 140, "Insulation layer 2, under the floor pans")
add("N2", "Soft stone-wool roll, unfaced, 50 mm, about 40 kg/m3. Quantity is m2", BUY, 50, int(ins["N2"][3].split()[0]), "", "", 0.05 * 40, "Fill inside every purlin and noggin")
add("N3", "Glass-fibre gasket tape 50 x 3, rated 550 C or more. Quantity is metres", BUY, 3, 30, "", 50, "", "Under every wall panel, inside the track")

out = os.path.join(R, "oven-floor-parts-GROK.csv")
with open(out + ".tmp", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Pack", "Mark", "Description", "How it is made", "Thickness mm", "Quantity", "Length mm", "Width mm", "Weight each kg", "Weight total kg", "What it is for"])
    w.writerows(rows)
os.replace(out + ".tmp", out)
tot = {}
for r in rows:
    if r[9]:
        tot[r[3]] = tot.get(r[3], 0) + float(r[9])
print(len(rows), "rows ->", out)
for k, v in tot.items():
    print(f"  {k}: {v:.0f} kg")
