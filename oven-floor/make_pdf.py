"""Build the A3 plan-set HTML from plans.json (then printed to PDF with Chromium)."""
import json, html, os, sys
from plans import render
here = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(here, "plans.json")))
D = P["drawings"]
DATE = "10 Dec 2026"

def dwg(key, label=None):
    d = D[key]
    return (f'<figure style="width:{d["wmm"]:.1f}mm"><div style="width:{d["wmm"]:.1f}mm;height:{d["hmm"]:.1f}mm">'
            f'{render(d, style_attr=f"""style="width:{d["wmm"]:.1f}mm;height:{d["hmm"]:.1f}mm" """)}</div>'
            f'<figcaption><b>{html.escape(label or d["title"])}</b> &nbsp; scale 1:{d["sc"]} at A3</figcaption></figure>')

def table(head, rows, cls=""):
    h = "".join(f"<th>{html.escape(str(c))}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'

from geom import REV, PANX0, PANX1
PAN_LAST = PANX1 - (PANX0 + 8900 - 50)   # same split as parts.py: 3000 / 3000 / 3000 / rest, lapped 50
setting = table(["Purlin", "Web at y", "Flange points", "Section", "Length", "x range", "Role"], P["setting"], "small")
notes = "<ol class='notes'>" + "".join(f"<li>{html.escape(n)}</li>" for n in P["notes"]) + "</ol>"
levels = table(["Level above datum", "mm"], P["levels"], "small")
index = table(["Sheet", "Contents"], [("01", "Notes, levels, sheet list"), ("02", "Base frame: I-beams and PFC cross members"), ("03", "1.2 sheet layout"),
              ("04", "Purlin frame and setting-out"), ("05", "Floor pans and rails"), ("06", "Section A-A and wall base detail"),
              ("07", "Rail detail"), ("08", "Fabricated parts and fixing details"), ("09", "Door threshold"), ("10", "Connection schedule: every joint, ply by ply"),
              ("11", "Cutting list: steel"), ("12", "Sheet, insulation, fixings, stock order")], "small")
order = table(["Stock to order", "Qty"], P["order"], "small")
build = "<p class='sub'><b>Build-up, bottom to top:</b> 125 I-beams along the two long sides, 125 PFC cross members between them every 600, 1.2 sheet over the lot, C200 purlin frame on the sheet, soft wool roll inside each C and 200 rigid rockwool between the purlins, loose 3.0 floor pans, rails bolted to the rail purlins.</p>"
sheets = [
    ("Notes, levels and sheet list", "-", f'<div class="cover"><div><h2>Insulated oven floor platform - floor only (rev {REV})</h2><p class="sub">For the RDM electric box oven (RDM drg 36482 rev C), run at 180 C with 200 mm outer insulation. Platform 12 000 x 4 350, floor 332 above slab.</p><div style="height:3mm"></div>{build}{notes}</div><div>{levels}<div style="height:5mm"></div>{index}</div></div>'),
    ("Base frame: I-beams and PFC cross members", "1:40", dwg("frame") + '<p class="sub">Both beams and all 21 PFCs sit on the slab, tops flush at 125. PFCs C1 to C20 have their backs at x = -700, -100, 500 ... 10 700 with toes to the rear. C21 is turned round with its back at x = 11 300.</p>'),
    ("1.2 sheet layout", "1:40", dwg("sheet") + '<p class="sub">Sheets run lengthwise. Screw to every PFC at 300 centres. The sheet is the underside of the insulation box and stops rockwool dropping through; the purlins carry the loads.</p>'),
    ("Purlin frame and setting-out", "1:40", dwg("purlins") + setting),
    ("Floor pans and rails", "1:40", dwg("pans") + f'<p class="sub">Pans are loose. Pan pieces per run: 3 at 3000 and 1 at {PAN_LAST:g}, lapped 50 with the door-end sheet on top.</p>'),
    ("Section A-A and wall base detail", "1:20, 1:5", dwg("section") + dwg("wall")),
    ("Rail detail", "1:3", dwg("vrail") + '<p class="sub">All four rails are the same: rail purlin webs at y = -1200, -200, +200 and +1200. The base plate is centred on the purlin web and bolted on the flange side only.</p>'),
    ("Fabricated parts and fixing details", "1:6", dwg("fab")),
    ("Door threshold", "1:6", dwg("door") + '<p class="sub">The rail purlins run through the door line in one length. Only the rails and base plates are cut there, with a 15 gap.</p>'),
    ("Connection schedule: every joint, ply by ply", "-", '<p class="sub">Every kind of joint in the floor, from the 3D model. Plies are listed in the order the fastener passes through them; thicknesses in mm. "Needs" adds the washers and nut to the grip.</p>' +
        table(["Connection", "Fastener", "Plies (mm)", "Fit", "Qty in model", "Position, check and access"], P["conns"], "small conn")),
    ("Cutting list: steel", "-", table(["Mark", "Section", "Cut length", "Qty", "Where it goes", "Stock"], P["cut"])),
    ("Sheet, insulation, fixings and stock order", "-", '<div class="cols3"><div>' + table(["Mark", "Sheet", "Size", "Qty", "Use"], P["sheet"], "small") + '<div style="height:4mm"></div>' +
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
table.conn td:nth-child(1){width:34mm;font-weight:600}table.conn td:nth-child(2){width:48mm}table.conn td:nth-child(3){width:52mm}table.conn td:nth-child(4){width:40mm}table.conn td:nth-child(5){width:22mm}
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
