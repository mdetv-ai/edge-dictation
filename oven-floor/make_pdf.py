"""Build the A3 plan-set HTML from plans.json (then printed to PDF with Chromium)."""
import json, html, os, sys
from plans import render
here = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(here, "plans.json")))
D = P["drawings"]
DATE, REV = "10 Dec 2026", "A"

def dwg(key, label=None):
    d = D[key]
    return (f'<figure style="width:{d["wmm"]:.1f}mm"><div style="width:{d["wmm"]:.1f}mm;height:{d["hmm"]:.1f}mm">'
            f'{render(d, style_attr=f"""style="width:{d["wmm"]:.1f}mm;height:{d["hmm"]:.1f}mm" """)}</div>'
            f'<figcaption><b>{html.escape(label or d["title"])}</b> &nbsp; scale 1:{d["sc"]} at A3</figcaption></figure>')

def table(head, rows, cls=""):
    h = "".join(f"<th>{html.escape(str(c))}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'

pur = P["purlins"]
half = (len(pur) + 1) // 2
pur_tbl = '<div class="cols">' + table(["Purlin", "x from door line", "From beam end", "What sits on it"], pur[:half], "small") + \
          table(["Purlin", "x from door line", "From beam end", "What sits on it"], pur[half:], "small") + '</div>'
cut_rows = [(m, s, l, q, w, st) for m, s, l, q, w, st in P["cut"]]
notes = "<ol class='notes'>" + "".join(f"<li>{html.escape(n)}</li>" for n in P["notes"]) + "</ol>"
levels = table(["Level above datum", "mm"], [("Top of beams and bearers", 125), ("Top of purlins", 225), ("Top of tray", 227),
               ("Top of rail RHS and rockwool", 427), ("Floor (top of pans)", 430), ("Top of flat rail", 466), ("Top of V rail", 476)], "small")
index = table(["Sheet", "Contents"], [("01", "Notes, levels, sheet list"), ("02", "Frame plan and purlin setting-out"), ("03", "Tray, wall strip and rail supports"),
              ("04", "Floor pans and rails"), ("05", "Section A-A and wall base detail"), ("06", "Rail details and fabricated parts"), ("07", "Door threshold"),
              ("08", "Cutting list: steel"), ("09", "Sheet, insulation, fixings")], "small")
order = table(["Stock to order", "Qty"], [("125 PFC x 12 m", 4), ("C100-19 purlin cut 4350", 27), ("40 x 40 x 3 SHS x 6.5 m", 2), ("150 x 10 flat x 6 m", 6),
              ("75 x 50 x 3 RHS x 8 m", 6), ("100 x 10 flat x 6 m", 8), ("50 x 50 x 6 angle x 6 m", 4), ("50 x 25 flat x 6 m", 4), ("40 x 40 x 3 angle x 6 m", 3),
              ("3 mm blanks 236 x 236, laser cut", 160), ("2.0 galv 1200 x 4350, cut from coil", 10), ("3.0 galv 1500 x 3000", 8), ("3.0 galv 1200 x 3000", 4),
              ("1.2 galv flashing, folded, 3 m", 11)], "small")
sheets = [
    ("Notes, levels and sheet list", "-", f'<div class="cover"><div><h2>Insulated oven floor platform - floor only</h2><p class="sub">For the RDM electric box oven (RDM drg 36482 rev C), run at 180 C with 200 mm outer insulation. Platform 12 000 x 4 350, floor 430 above slab.</p>{notes}</div><div>{levels}<div style="height:5mm"></div>{index}</div></div>'),
    ("Frame plan and purlin setting-out", "1:40", dwg("frame") + pur_tbl),
    ("Tray, wall strip and rail supports", "1:40", dwg("supports") + '<p class="sub">Order of work: tray, flat bars, brick strip, cups, blocks, saddles, RHS, then rockwool. Tray starts 200 in front of the door line. There is no tray or rockwool under the apron.</p>'),
    ("Floor pans and rails", "1:40", dwg("pans") + '<p class="sub">Pans are loose. Their long edges sit in the 4 mm slot under the rail base plates. Pan pieces per run: 3 at 3000 and 1 at 2296, lapped 50 with the door-end sheet on top.</p>'),
    ("Section A-A and wall base detail", "1:20, 1:5", dwg("section") + dwg("wall")),
    ("Rail details and fabricated parts", "1:5, 1:6", '<div class="row">' + dwg("vrail") + dwg("frail") + '</div>' + dwg("fab")),
    ("Door threshold", "1:6", dwg("door") + '<p class="sub">The hot rails, base plates and RHS stop 12 inside the door line. The cold rails stop 3 outside it. Nothing made of steel crosses the insulating strip except the cold rail end resting on it.</p>'),
    ("Cutting list: steel", "-", table(["Mark", "Section", "Cut length", "Qty", "Where it goes", "Stock"], cut_rows)),
    ("Sheet, insulation and fixings", "-", '<div class="cols3"><div>' + table(["Mark", "Sheet", "Size", "Qty", "Use"], P["sheet"], "small") + '<div style="height:4mm"></div>' +
        table(["Mark", "Insulation", "Qty", "Notes"], P["insul"], "small") + '</div><div>' + table(["Mark", "Fixing", "Qty", "Where"], P["fix"], "small") + '</div><div>' + order + '</div></div>'),
]
N = len(sheets)
css = P["print_vars"] + """
@page{size:A3 landscape;margin:0}
*{box-sizing:border-box}html,body{margin:0;padding:0;font-family:'DejaVu Sans','Liberation Sans',sans-serif;color:#111;font-size:9pt}
.sheet{width:420mm;height:297mm;padding:8mm;page-break-after:always;position:relative}
.frame{border:.5mm solid #111;height:100%;display:flex;flex-direction:column}
.body{flex:1;padding:5mm 6mm;display:flex;flex-direction:column;gap:4mm;align-items:flex-start;overflow:hidden}
.tb{display:grid;grid-template-columns:1fr 62mm 30mm 26mm 22mm;border-top:.5mm solid #111;font-size:8pt}
.tb>div{padding:1.6mm 3mm;border-left:.25mm solid #111}.tb>div:first-child{border-left:0}
.tb b{display:block;font-size:11pt}.tb span{color:#555;font-size:6.5pt;text-transform:uppercase;letter-spacing:.06em}
figure{margin:0}figcaption{font-size:8pt;margin-top:1.2mm}
h2{font-size:17pt;margin:0 0 2mm}.sub{margin:0;color:#333;max-width:270mm;font-size:9pt}
table{border-collapse:collapse;font-size:8.5pt}th,td{border:.2mm solid #666;padding:1.1mm 2mm;text-align:left;vertical-align:top}
th{background:#e9edf0;font-size:7.5pt}table.small{font-size:7.6pt}table.small td,table.small th{padding:.8mm 1.6mm}
.cols{display:flex;gap:8mm}.cols3{display:grid;grid-template-columns:1.05fr 1.2fr .7fr;gap:6mm;width:100%}.row{display:flex;gap:10mm}
.cover{display:grid;grid-template-columns:1.5fr 1fr;gap:10mm;width:100%}.notes{margin:4mm 0 0;padding-left:5mm;font-size:9.5pt;line-height:1.45}.notes li{margin-bottom:1.6mm}
svg.pl{display:block}
""" + P["style"]
out = ['<!doctype html><html><head><meta charset="utf-8"><style>' + css + '</style></head><body>']
for i, (title, scale, body) in enumerate(sheets):
    out.append(f'<div class="sheet"><div class="frame"><div class="body">{body}</div><div class="tb">'
               f'<div><span>Project</span><b>Oven floor platform - floor only</b>Concept design. Not checked by an engineer. All dimensions in mm. Do not scale from a screen.</div>'
               f'<div><span>Sheet title</span><b>{html.escape(title)}</b></div><div><span>Scale at A3</span><b>{scale}</b></div>'
               f'<div><span>Date / rev</span><b>{REV}</b>{DATE}</div><div><span>Sheet</span><b>{i+1:02d} / {N:02d}</b></div></div></div></div>')
out.append("</body></html>")
open(os.path.join(here, "plan-set.html"), "w").write("".join(out))
print("sheets", N)
