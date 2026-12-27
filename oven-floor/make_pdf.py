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
DATE = "12 Dec 2026"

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
    """A hold point leads with its number and when, a site rule with its phase, in bold; the wording is the model's."""
    m = _re.match(r"((?:Hold point \d+|Site rule) · [^.]*\.)\s*(.*)", t, _re.S)
    return f"<b>{esc(m.group(1))}</b> {esc(m.group(2))}" if m else esc(t)


def hot(t):
    """The threshold site rule, its HOT SURFACE warning in red."""
    return esc(t).replace("HOT SURFACE", '<b class="red">HOT SURFACE</b>')

from geom import REV
CONN_HEAD = ["Connection", "Fastener", "Plies (mm)", "Fit", "Qty in model", "Position, check and access"]
CONN_SPLIT = (len(P["conns"]) + 1) // 2
setting = table(P["setting_head"], P["setting"], "small")
NOTE_AT = {i: (k, t) for i, k, t in P.get("note_at", [])}          # general notes printed beside their drawing, not on sheet 01
LONG = ' class="long"'                                              # a very long note may run on into the next column


def snotes(key):
    """The general notes that go with this drawing, numbered as on sheet 01."""
    items = [i for i in sorted(NOTE_AT) if NOTE_AT[i][0] == key]
    return (f'<div class="snotes" data-notes="{key}"><b class="th">Notes</b><ol class="notes">' +
            "".join(f'<li value="{i + 1}">{note(P["notes"][i])}</li>' for i in items) + "</ol></div>") if items else ""


notes = "<ol class='notes'>" + "".join(f"<li{LONG if len(n) > 1500 else ''}>{note(n)}</li>" if i not in NOTE_AT else f"<li>{esc(NOTE_AT[i][1])}: on sheet @@AT_{NOTE_AT[i][0]}@@.</li>"
                                       for i, n in enumerate(P["notes"])) + "</ol>"
levels = table(["Level above the datum", "mm"], P["levels"], "small")
order = table(["Stock to order", "Qty"], P["order"], "small")
tools = table(["Tools", "How many, what for"], P["tools"], "small")
packs = table(P["packs"]["head"], P["packs"]["rows"], "small packs")
punch = f'<p class="sub" style="max-width:none">{esc(P["punch_note"])}</p>' + table(P["punch_head"], P["punch"], "small punch")
build = f"<p class='sub'><b>Build-up, bottom to top:</b> {esc(P['buildup'])}</p>"
sheet_rows = []                                                     # printed list: rows of one mark, sheet and use share a line
for r in P["sheet"]:
    key = (_re.sub(r"-\d+$", "", r[0]), r[1], r[4])
    if sheet_rows and sheet_rows[-1][-1] == key and len(r[2]) < 32 and sheet_rows[-1][5]:
        sheet_rows[-1][0] = key[0]
        sheet_rows[-1][2] += f"; {r[2]} ({r[3]} off)"; sheet_rows[-1][3] += r[3]
    else:
        sheet_rows.append([r[0], r[1], f"{r[2]} ({r[3]} off)" if len(r[2]) < 32 else r[2], r[3], r[4], len(r[2]) < 32, key])
sheet_rows = [r[:5] for r in sheet_rows]
sheets = [
    ("Notes, levels and sheet list", "-", f'<div class="cover"><h2>Insulated oven floor platform - floor only (rev {REV})</h2><div class="fit flow" style="font-size:7.4pt"><p class="sub cov">{esc(P["cover"])}</p>{notes}<b class="th">Levels</b>{levels}<b class="th">Sheets</b>@@INDEX@@{build}</div></div>'),
    ("Base frame: purlins, brackets, packs", "1:40", dwg("frame") + cap("frame", 380) +
        '<div><b class="th">Slab survey: level at each pack spot (mm, + up), then the pack to fit</b>' + packs + '</div>'),
    ("Strips between the purlins", "1:40, 1:50", dwg("sheet") + cap("sheet", 380) + dwg("nest")),
    ("Top purlins, crossing cleats and setting-out", "1:40", dwg("purlins") + cap("purlins", 380) + '<div class="row">' + setting + snotes("purlins") + '</div>'),
    ("Floor pans and rails", "1:40", dwg("pans") + cap("pans") + snotes("pans")),
    ("Section A-A, wall base and rear end", "1:20, 1:5, 1:6", dwg("section") + cap("section", 380) +
        '<div class="row">' + dwg("wall") + '<div>' + dwg("rear") + cap("rear", round(D["rear"]["wmm"])) + '</div></div>'),
    ("Rail details", "1:4, 1:1.5", dwg("vrail") + '<div class="row">' + dwg("flat") + "<div>" + cap("vrail", 190) + snotes("vrail") + "</div></div>"),
    ("Fabricated parts and fixing details", "1:6, 1:2", '<div class="row">' + dwg("fab") + '<div>' + dwg("slide") + cap("slide", 110) + '</div></div>' + punch + snotes("slide")),
    ("Door threshold", "1:6, 1:8", dwg("door") + cap("door") +
        '<div class="row">' + dwg("thresh") + f'<p class="sub hot">{hot(C["hot"])}</p></div>'),
    ("Connection schedule: every joint, ply by ply", "-", '<div class="fit" style="font-size:7.6pt"><p class="sub">Every kind of joint in the floor, from the 3D model. Plies are listed in the order the fastener passes through them; thicknesses in mm. "Needs" adds the washers and nut to the grip. Continued on sheet 11.</p>' +
        table(CONN_HEAD, P["conns"][:CONN_SPLIT], "small conn") + '</div>'),
    ("Connection schedule (2 of 2)", "-", '<div class="fit" style="font-size:7.6pt"><p class="sub">Continued from sheet 10.</p>' + table(CONN_HEAD, P["conns"][CONN_SPLIT:], "small conn") + '</div>'),
    ("Cutting list: steel", "-", '<div class="fit" style="font-size:8.5pt">' + table(["Mark", "Section", "Cut length", "Qty", "Where it goes", "Stock"], P["cut"]) + '</div>'),
    ("Sheet, insulation, fixings and stock order", "-", '<div class="fit cols3" style="font-size:7.4pt"><div>' + table(["Mark", "Sheet", "Size", "Qty", "Use"], sheet_rows, "small") +
        '</div><div>' + table(["Mark", "Fixing", "Qty", "Where"], P["fix"], "small") + '<div style="height:3mm"></div>' + tools +
        '</div><div>' + table(["Mark", "Insulation", "Qty", "Notes"], P["insul"], "small") + '<div style="height:3mm"></div>' + order + '</div></div>'),
    ("Cross rails, loose fillers and end stops", "1:10, 1:2, 1:5", dwg("fab2") + '<div class="row">' + dwg("cross") + dwg("stop") + '</div>' + snotes("cross")),
]
N = len(sheets)
_ix = [(f"{i + 1:02d}", t) for i, (t, s, b) in enumerate(sheets)]
_h = (len(_ix) + 1) // 2
index = table(["Sheet", "Contents", "Sheet", "Contents"], [_ix[i] + (_ix[i + _h] if i + _h < len(_ix) else ("", "")) for i in range(_h)], "small")
sheets[0] = (sheets[0][0], sheets[0][1], sheets[0][2].replace("@@INDEX@@", index))
for _k in {k for k, t in NOTE_AT.values()}:                        # sheet 01 says where each of those notes is
    _at = next(f"{i + 1:02d}" for i, (t, s, b) in enumerate(sheets) if f'data-notes="{_k}"' in b)
    sheets[0] = (sheets[0][0], sheets[0][1], sheets[0][2].replace(f"@@AT_{_k}@@", _at))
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
table.packs td,table.packs th{padding:.6mm 1mm;text-align:center;min-width:15.4mm}table.packs td{height:6.2mm}table.packs td:first-child,table.packs th:first-child{min-width:24mm;text-align:left}
table.packs tr:nth-child(-n+@@PX@@) td{height:auto;color:#555}
table.punch td:nth-child(1){width:12mm;font-weight:600}table.punch td:nth-child(2){width:34mm}table.punch td:nth-child(3){width:14mm}table.punch td:nth-child(4){width:9mm}table.punch td:nth-child(6){width:70mm}
.cols{display:flex;gap:8mm}.cols3{display:grid;grid-template-columns:1.2fr 1.05fr .85fr;gap:6mm;width:100%}.row{display:flex;gap:4mm;align-items:flex-start}
table.conn td:nth-child(1){width:34mm;font-weight:600}table.conn td:nth-child(2){width:48mm}table.conn td:nth-child(3){width:52mm}table.conn td:nth-child(4){width:40mm}table.conn td:nth-child(5){width:22mm}
.cover{display:flex;flex-direction:column;gap:2mm;width:100%;flex:1;min-height:0}
.fit{flex:1;min-height:0;width:100%}.fit table,.fit table.small{font-size:1em}.fit th{font-size:.95em}.fit .sub{font-size:1.15em;max-width:none}
.flow{columns:3;column-gap:6mm;column-fill:auto;line-height:1.22}.flow b.th{font-size:1.05em;margin:1.6mm 0 .8mm}.flow table{width:100%}.flow tr{break-inside:avoid}
.flow table.small td,.flow table.small th{padding:.35mm 1.2mm;line-height:1.2}
.flow .sub{font-size:1.05em;margin-top:2mm}.flow .sub.cov{margin:0 0 1.6mm}.notes{margin:0;padding-left:4.6mm}.notes li{margin-bottom:.5mm;break-inside:avoid}.notes li.long{break-inside:auto;orphans:3;widows:3}
.snotes{max-width:270mm;font-size:8pt;line-height:1.25}.row>.snotes{flex:1;max-width:none}.snotes b.th{font-size:8pt}
.hot{max-width:150mm;border:.5mm solid var(--accent);padding:2mm 3mm;margin-top:6mm}b.red{color:var(--accent)}
svg.pl{display:block}
""" + P["style"]
css = css.replace("@@PX@@", str(sum(1 for r in P["packs"]["rows"] if str(r[0]).startswith("pack x"))))   # the grey pack x rows, no write-in height
out = ['<!doctype html><html><head><meta charset="utf-8"><style>' + css + '</style></head><body>']
for i, (title, scale, body) in enumerate(sheets):
    out.append(f'<div class="sheet"><div class="frame"><div class="body">{body}</div><div class="tb">'
               f'<div><span>Project</span><b>Oven floor platform - floor only</b>Concept design. Not checked by an engineer. All dimensions in mm. Do not scale from a screen.</div>'
               f'<div><span>Sheet title</span><b>{html.escape(title)}</b></div><div><span>Scale at A3</span><b>{scale}</b></div>'
               f'<div><span>Date / rev</span><b>{REV}</b>{DATE}</div><div><span>Sheet</span><b>{i+1:02d} / {N:02d}</b></div></div></div></div>')
# Text sheets: if a longer model text would ever overflow a sheet, shrink that sheet's text a little (down to 85 %) rather than clip it.
out.append("""<script>(function(){function fit(){document.querySelectorAll('.fit').forEach(function(el){
var fs=parseFloat(el.style.fontSize)||parseFloat(getComputedStyle(el).fontSize),min=fs*0.85,u=el.style.fontSize.indexOf('pt')>0?'pt':'px';
while((el.scrollHeight>el.clientHeight+1||el.scrollWidth>el.clientWidth+1)&&fs>min){fs-=0.05;el.style.fontSize=fs.toFixed(2)+u;}});}
fit();})();</script>""")
out.append("</body></html>")
open(os.path.join(here, "plan-set.html"), "w").write("".join(out))
print("sheets", N)
