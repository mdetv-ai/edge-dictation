"""Build the A3 plan-set HTML from plans.json (then printed to PDF with Chromium)."""
import json, html, os, sys
import re as _re


def esc(v):
    """HTML-escape a table cell or note, keeping spaced thousands (5 575, 11 150) on one line."""
    return _re.sub(r"(\d) (?=\d{3}(?!\d))", "\\1\u00a0", html.escape(str(v)))

from plans import render
here = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(here, "plans.json")))
D = P["drawings"]
C = P["captions"]
DATE = "11 Dec 2026"

def dwg(key, label=None):
    d = D[key]
    return (f'<figure style="width:{d["wmm"]:.1f}mm"><div style="width:{d["wmm"]:.1f}mm;height:{d["hmm"]:.1f}mm">'
            f'{render(d, style_attr=f"""style="width:{d["wmm"]:.1f}mm;height:{d["hmm"]:.1f}mm" """)}</div>'
            f'<figcaption><b>{html.escape(label or d["title"])}</b> &nbsp; scale 1:{d["sc"]} at A3</figcaption></figure>')

def cap(key, width=None):
    w = f' style="max-width:{width}mm"' if width else ""
    return f'<p class="sub"{w}>{esc(C[key])}</p>'

def table(head, rows, cls=""):
    h = "".join(f"<th>{esc(c)}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'

def note(t):
    """A hold point leads with its number and when, in bold; the wording is the model's."""
    m = _re.match(r"(Hold point \d+ · [^.]*\.)\s*(.*)", t, _re.S)
    return f"<b>{esc(m.group(1))}</b> {esc(m.group(2))}" if m else esc(t)

from geom import REV
CONN_HEAD = ["Connection", "Fastener", "Plies (mm)", "Fit", "Qty in model", "Position, check and access"]
CONN_SPLIT = (len(P["conns"]) + 1) // 2
setting = table(P["setting_head"], P["setting"], "small")
notes = "<ol class='notes'>" + "".join(f"<li>{note(n)}</li>" for n in P["notes"]) + "</ol>"
levels = table(["Level above the datum", "mm"], P["levels"], "small")
order = table(["Stock to order", "Qty"], P["order"], "small")
packs = table(P["packs"]["head"], P["packs"]["rows"], "small packs")
punch = f'<p class="sub" style="max-width:none">{esc(P["punch_note"])}</p>' + table(P["punch_head"], P["punch"], "small punch")
build = f"<p class='sub'><b>Build-up, bottom to top:</b> {esc(P['buildup'])}</p>"
sheets = [
    ("Notes, levels and sheet list", "-", f'<div class="cover"><div><h2>Insulated oven floor platform - floor only (rev {REV})</h2><p class="sub">{esc(P["cover"])}</p>{notes}</div><div>{levels}<div style="height:5mm"></div>@@INDEX@@<div style="height:5mm"></div>{build}</div></div>'),
    ("Base frame: purlins, brackets, packs", "1:40", dwg("frame") + cap("frame", 380) +
        '<div><b class="th">Slab survey: level at each pack spot (mm, + up), then the pack to fit</b>' + packs + '</div>'),
    ("Strips between the purlins", "1:40, 1:50", dwg("sheet") + cap("sheet", 380) + dwg("nest")),
    ("Top purlins, crossing cleats and setting-out", "1:40", dwg("purlins") + cap("purlins", 380) + setting),
    ("Floor pans and rails", "1:40", dwg("pans") + cap("pans")),
    ("Section A-A and wall base detail", "1:20, 1:5", dwg("section") + cap("section", 380) + dwg("wall")),
    ("Rail detail", "1:3", dwg("vrail") + cap("vrail")),
    ("Fabricated parts and fixing details", "1:6, 1:2", '<div class="row">' + dwg("fab") + '<div>' + dwg("slide") + cap("slide", 110) + '</div></div>' + punch),
    ("Door threshold", "1:6", dwg("door") + cap("door")),
    ("Connection schedule: every joint, ply by ply", "-", '<p class="sub">Every kind of joint in the floor, from the 3D model. Plies are listed in the order the fastener passes through them; thicknesses in mm. "Needs" adds the washers and nut to the grip. Continued on sheet 11.</p>' +
        table(CONN_HEAD, P["conns"][:CONN_SPLIT], "small conn")),
    ("Connection schedule (2 of 2)", "-", '<p class="sub">Continued from sheet 10.</p>' + table(CONN_HEAD, P["conns"][CONN_SPLIT:], "small conn")),
    ("Cutting list: steel", "-", table(["Mark", "Section", "Cut length", "Qty", "Where it goes", "Stock"], P["cut"])),
    ("Sheet, insulation, fixings and stock order", "-", '<div class="cols3"><div>' + table(["Mark", "Sheet", "Size", "Qty", "Use"], P["sheet"], "small") +
        '</div><div>' + table(["Mark", "Fixing", "Qty", "Where"], P["fix"], "small") + '<div style="height:4mm"></div>' +
        table(["Mark", "Insulation", "Qty", "Notes"], P["insul"], "small") + '</div><div>' + order + '</div></div>'),
]
N = len(sheets)
index = table(["Sheet", "Contents"], [(f"{i + 1:02d}", t) for i, (t, s, b) in enumerate(sheets)], "small")
sheets[0] = (sheets[0][0], sheets[0][1], sheets[0][2].replace("@@INDEX@@", index))
css = P["print_vars"] + """
@page{size:A3 landscape;margin:0}
*{box-sizing:border-box}html,body{margin:0;padding:0;font-family:'DejaVu Sans','Liberation Sans',sans-serif;color:#111;font-size:9pt}
.sheet{width:420mm;height:297mm;padding:8mm;page-break-after:always;position:relative}
.frame{border:.5mm solid #111;height:100%;display:flex;flex-direction:column}
.body{flex:1;padding:5mm 6mm;display:flex;flex-direction:column;gap:4mm;align-items:flex-start;overflow:hidden}
div.tb{display:grid;grid-template-columns:1fr 62mm 30mm 26mm 22mm;border-top:.5mm solid #111;font-size:8pt}
div.tb>div{padding:1.6mm 3mm;border-left:.25mm solid #111}div.tb>div:first-child{border-left:0}
div.tb b{display:block;font-size:11pt}div.tb span{color:#555;font-size:6.5pt;text-transform:uppercase;letter-spacing:.06em}
figure{margin:0}figcaption{font-size:8pt;margin-top:1.2mm}
h2{font-size:17pt;margin:0 0 2mm}.sub{margin:0;color:#333;max-width:270mm;font-size:9pt}b.th{display:block;font-size:8pt;margin-bottom:1mm}
table{border-collapse:collapse;font-size:8.5pt}th,td{border:.2mm solid #666;padding:1.1mm 2mm;text-align:left;vertical-align:top}
th{background:#e9edf0;font-size:7.5pt}table.small{font-size:7.6pt}table.small td,table.small th{padding:.8mm 1.6mm}
table.packs td,table.packs th{padding:.6mm 1mm;text-align:center;min-width:15.4mm}table.packs td{height:6.2mm}table.packs td:first-child,table.packs th:first-child{min-width:20mm;text-align:left}
table.packs tr:nth-child(1) td{height:auto;color:#555}
table.punch td:nth-child(1){width:12mm;font-weight:600}table.punch td:nth-child(2){width:34mm}table.punch td:nth-child(3){width:14mm}table.punch td:nth-child(4){width:9mm}table.punch td:nth-child(6){width:70mm}
.cols{display:flex;gap:8mm}.cols3{display:grid;grid-template-columns:1.05fr 1.2fr .7fr;gap:6mm;width:100%}.row{display:flex;gap:4mm;align-items:flex-start}
table.conn td:nth-child(1){width:34mm;font-weight:600}table.conn td:nth-child(2){width:48mm}table.conn td:nth-child(3){width:52mm}table.conn td:nth-child(4){width:40mm}table.conn td:nth-child(5){width:22mm}
.cover{display:grid;grid-template-columns:1fr 80mm;gap:7mm;width:100%}.notes{margin:2.5mm 0 0;padding-left:5mm;font-size:7.8pt;line-height:1.3;columns:2;column-gap:7mm}.notes li{margin-bottom:1mm;break-inside:avoid}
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
