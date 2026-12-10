"""Phase-by-phase construction manual (A4 landscape HTML, printed to PDF with Chromium).
Usage: python3 make_manual.py <dir with stage renders p1.png ... p9.png, cover.png>
"""
import base64, html, io, json, os, sys
from PIL import Image
from plans import render

here = os.path.dirname(os.path.abspath(__file__))
STAGE = sys.argv[1]
P = json.load(open(os.path.join(here, "plans.json")))
D = P["drawings"]
REV, DATE = "E", "10 Dec 2026"


def img(name, w=1500):
    im = Image.open(os.path.join(STAGE, name + ".png")).convert("RGB")
    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=84)
    return f'<img src="data:image/jpeg;base64,{base64.b64encode(b.getvalue()).decode()}" alt="">'


def dwg(key, maxw_mm, maxh_mm=None):
    d = D[key]
    w = min(maxw_mm, d["wmm"] * 1.6)
    h = w * d["hmm"] / d["wmm"]
    if maxh_mm and h > maxh_mm:
        h = maxh_mm; w = h * d["wmm"] / d["hmm"]
    return f'<div class="dwg">{render(d, style_attr=f"""style="width:{w:.1f}mm;height:{h:.1f}mm" """)}</div>'


def ul(items, cls="dots"):
    return f'<ul class="{cls}">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def ol(items):
    return '<ol class="steps">' + "".join(f"<li>{i}</li>" for i in items) + "</ol>"


def need(rows):
    return '<table class="need"><thead><tr><th>Mark</th><th>Item</th><th>Qty</th></tr></thead><tbody>' + \
        "".join(f"<tr><td>{m}</td><td>{html.escape(t)}</td><td>{q}</td></tr>" for m, t, q in rows) + "</tbody></table>"


def checks(items):
    return '<div class="box check"><h4>Check before you move on</h4><ul class="tick">' + "".join(f"<li>{i}</li>" for i in items) + "</ul></div>"


def watch(items):
    return '<div class="box warn"><h4>Watch out</h4>' + ul(items) + "</div>"


def hold(text):
    return f'<div class="box hold"><h4>Hold point</h4><p>{text}</p></div>'


pages = []


def page(title, body, kicker=""):
    pages.append((title, kicker, body))


# ------------------------------------------------------------------ cover
page("Oven floor platform", f"""
<div class="cover">
  <div class="cover-text">
    <div class="eyebrow">Construction manual · floor only · rev {REV}</div>
    <h1>Oven floor platform</h1>
    <p class="lede">Step-by-step build of the insulated floor for the RDM box oven, run at 180&nbsp;°C. It goes with the 10-sheet A3 plan set (rev {REV}) and the cutting list. Every mark in this manual (A2, S1, F1 …) is a line on the cutting list.</p>
    <h3>The build, bottom to top</h3>
    <table class="stack">
      <tr><td>6</td><td>Floor pans 3&nbsp;mm + four V rails</td><td>top 332 / rails 378</td></tr>
      <tr><td>5</td><td>Rockwool 2 × 100 + soft roll inside the purlins</td><td>to 329</td></tr>
      <tr><td>4</td><td>C200 purlin frame + noggins</td><td>126 – 329</td></tr>
      <tr><td>3</td><td>1.2&nbsp;mm galv sheet</td><td>125 – 126</td></tr>
      <tr><td>2</td><td>125 PFC cross members every 600</td><td>0 – 125</td></tr>
      <tr><td>1</td><td>125 × 125 I-beams on the long sides</td><td>0 – 125</td></tr>
    </table>
    <p class="small">Heights in mm above the slab (after shimming). Concept design, not checked by an engineer: see page 2.</p>
  </div>
  <div class="cover-img">{img("cover", 1300)}</div>
</div>""")

# ------------------------------------------------------------------ design check
page("Design check", """
<div class="cols2">
<div>
<h3>Fixed in this revision (rev E)</h3>
<ol class="steps">
<li><b>Noggins would not fit.</b> Where a noggin meets the open side of a C purlin, its flanges and its 203 mm web cannot get past the 20 mm lips. Those ends are now <b>coped</b>: flanges cut back 80 mm and the web trimmed to 155 high, then cleated to the purlin web (sheet 07).</li>
<li><b>No floor on the apron.</b> The rail purlins carried on over the 500 mm in front of the doors with nothing between them, leaving 200 mm-deep troughs. There are now two rows of apron noggins and 6 mm chequer plate between the rail purlins.</li>
<li><b>Purlins bow when hot.</b> Hot on top and cooler underneath, a 12 m purlin tries to bow upward. The bolts to the PFCs hold it flat, so they must be real M12 bolts with 30 mm washers and lock nuts, never screws. The end two on each purlin work hardest.</li>
<li><b>Slots were short.</b> The purlin bottoms grow up to about 8 mm toward the rear. The slots go from 14 × 30 to 14 × 40.</li>
<li><b>Pans only just tucked in.</b> With 100 mm rail base plates, the pan edges went only 7.5 mm under them. The plates are now 120 mm wide, giving 17.5 mm.</li>
</ol>
</div>
<div>
<h3>Checked and fine</h3>
<ul class="dots">
<li>The C200-24 web takes a 1 t wheel at a PFC with a good margin (rough nominal crushing strength about 3 t). The continuous 120 × 10 base plate spreads wheel loads between PFCs.</li>
<li>Cut at 4 090, the PFC ends clear the I-beam flanges by about 8 mm.</li>
<li>Every 1.2 sheet end joint lands on a PFC (C6, C11, C16).</li>
<li>The 50 mm wall panels sit fully on the 76 mm wall purlin flange.</li>
</ul>
<h3>Know this</h3>
<ul class="dots">
<li><b>Heat.</b> The purlins cross the insulation. Expect roughly 4 to 6 kW more loss than a floor on insulating blocks (I said 3 to 4 before). That is under 10% of the 70 kW heater.</li>
<li><b>The slab will run warm</b> under the frame, because the bays between PFCs are closed in by the beams. That is fine for concrete.</li>
</ul>
<h3>Still open</h3>
<ul class="dots">
<li><b>Rack wheel spacing</b>: needed before phase 4.</li>
<li><b>Door post positions and door weight</b> from RDM: needed before the doors go on.</li>
<li><b>Fume bleed rate and 180 °C rating</b> from RDM: before the first heat-up.</li>
<li><b>Engineer sign-off</b> with your real rack loads: before loading racks.</li>
</ul>
</div>
</div>""", "Review of rev D")

# ------------------------------------------------------------------ before you start
page("Before you start", f"""
<div class="cols3">
<div>
<h3>How positions are given</h3>
<ul class="dots">
<li><b>x</b>: along the oven, from the <b>door line</b> (the outside face of the front wall panel). Positive goes into the oven. The frame starts at x = −700.</li>
<li><b>y</b>: across, from the oven <b>centreline</b>. The platform runs from y = −2 175 to +2 175.</li>
<li><b>Heights</b>: from the underside of the beams after shimming.</li>
</ul>
<h3>Tolerances</h3>
<table class="need"><tbody>
<tr><td>Frame level (beam and PFC tops)</td><td>±2 over 12 m</td></tr>
<tr><td>Frame square (diagonals)</td><td>within 5 of each other</td></tr>
<tr><td>PFC spacing</td><td>600 ±3</td></tr>
<tr><td>Rail purlin web on its line</td><td>±2 over 12 m</td></tr>
<tr><td>Rail straightness</td><td>±1 in any 3 m</td></tr>
<tr><td>Rail gauge (pair)</td><td>1 000 ±2</td></tr>
<tr><td>Rail level across a pair</td><td>±1</td></tr>
</tbody></table>
</div>
<div>
<h3>Tools</h3>
<ul class="dots">
<li>Laser level or dumpy, 30 m tape, chalk line, string lines</li>
<li>Drill or mag drill, 14 mm and 11 mm bits; impact driver for self-drillers</li>
<li>M12 and M10 spanners and sockets, torque wrench</li>
<li>M10 rivnut tool</li>
<li>Angle grinder with cutting and flap discs; saw for sections</li>
<li>Welder (shop work: rails to base plates)</li>
<li>Rockwool knife or fine saw; sealant gun</li>
</ul>
<h3>Lifting</h3>
<ul class="dots">
<li>Each 12 m I-beam is about 290 kg: forklift, gantry or chain blocks.</li>
<li>Each 12 m C200-24 purlin is about 85 kg: three people.</li>
</ul>
</div>
<div>
<h3>Safety</h3>
<ul class="dots">
<li><b>Welding or grinding galvanised steel</b> gives off zinc fume. Grind the coating back first, weld with extraction, and touch up afterwards with zinc-rich paint.</li>
<li><b>Rockwool</b>: gloves, P2 mask, long sleeves and eye protection when cutting.</li>
<li><b>1.2 sheet</b>: don't walk between PFCs. Walk on the PFC lines or lay boards.</li>
<li><b>Coped and cut edges</b> are sharp. Deburr them.</li>
</ul>
<h3>Hold points</h3>
<table class="need"><tbody>
<tr><td>Rack wheel spacing confirmed</td><td>before phase 4</td></tr>
<tr><td>Door post positions and weight (RDM)</td><td>before phase 9</td></tr>
<tr><td>Bleed rate and 180 °C rating (RDM)</td><td>before first heat-up</td></tr>
<tr><td>Engineer sign-off</td><td>before loading racks</td></tr>
</tbody></table>
</div>
</div>""", "Read this first")

# ------------------------------------------------------------------ phases
PH = []


def phase(n, title, layer, images, needs, steps, chk, warn=None, hp=None, drawing=None, sheets=""):
    k = len(images) + (1 if drawing else 0)
    h = (158 - (k - 1) * 3) / k
    w = min(120, h * 1.5)
    imgs = "".join(f'<figure style="height:{h:.1f}mm"><div style="width:{w:.1f}mm">{img(i, 1200)}</div></figure>' for i in images)
    if drawing:
        imgs += f'<figure class="draw" style="height:{h:.1f}mm">{dwg(drawing[0], 118, h - 9)}<figcaption>{drawing[2]}</figcaption></figure>'
    left = f'<div class="imgs">{imgs}<p class="tint">Parts added in this phase are tinted red.</p></div>'
    right = (hold(hp) if hp else "") + f'<h3>You need</h3>{need(needs)}<h3>Steps</h3>{ol(steps)}' + checks(chk) + (watch(warn) if warn else "")
    PH.append((n, title))
    page(f"Phase {n} · {title}", f'<div class="phase"><div class="left">{left}</div><div class="right">{right}</div></div>', f"{layer} · plan sheets {sheets}")


phase(1, "Set out and place the I-beams", "Layer 1", ["p1"],
      [("A1", "125 × 125 I-beam, 12 000", "2"), ("F7", "Steel shim packs 75 × 75", "as needed")],
      ["Clean the slab where the frame will sit. Mark the <b>door line</b> (x = 0) and the oven <b>centreline</b> (y = 0).",
       "Mark the frame outline: 12 000 long, starting 700 in front of the door line, and 4 350 wide (2 175 each side of the centreline).",
       "Check the diagonals. Both should be <b>12 764</b>, within 5 mm of each other.",
       "Take slab levels every metre along both beam lines and across every 1.8 m. Find the high spot: that sets your datum.",
       "Lay both beams with their outside faces on the 4 350 lines. Centres are 4 225 apart.",
       "Shim under each beam about every 1.9 m (where the anchors will go) to bring the tops level."],
      ["Beam tops level within ±2 over the full 12 m, and level with each other across.",
       "4 350 out to out at both ends and the middle, ±3.",
       "Diagonals equal within 5."],
      ["Don't anchor the beams yet. The anchors go in once the cross members are fitted, so you can square the frame as one piece."],
      sheets="02")

phase(2, "Fit the PFC cross members", "Layer 2", ["p2", "p2b"],
      [("A2", "125 PFC, cut 4 090", "21"), ("A3", "Cleat 150 × 90 × 8 angle, 100 long", "42"),
       ("F1", "M12 × 40 bolt, nut, 2 washers", "168"), ("F2", "M12 chemical anchor", "35"), ("F7", "Shims + non-shrink grout", "as needed")],
      ["On the ground, bolt a cleat to each end of each PFC: 2 × M12 through the 150 leg into the PFC web.",
       "Mark the PFC positions on both beams: <b>backs</b> at x = −700, −100, 500 … 10 700, every 600.",
       "Drop each PFC between the beams with its open side facing the rear. <b>C21</b> is the exception: turn it round so its back is flush with the beam ends at x = 11 300.",
       "Check the bottom flange sits on the slab and the top is flush with the beam tops. Shim under the middle of each PFC to match.",
       "Drill the beam webs through the cleats (14 mm) and bolt 2 × M12 each end. Welding the cleats to the beam webs is also fine.",
       "Re-check square and level, then fix the anchors: 7 per beam at about 1.9 m, and 1 per PFC at mid-length (y = 0). Leave them to cure as the resin maker says.",
       "Pack grout under every shim stack."],
      ["Every PFC top flush with the beam tops, ±2.",
       "Spacing 600 ±3, measured back to back.",
       "Frame still square: diagonals within 5.", "Anchors torqued after curing."],
      ["The PFC end clears the beam flange by only about 8 mm. Cut to exactly 4 090, never longer."],
      sheets="02, 07")

phase(3, "Lay the 1.2 mm sheet", "Layer 3", ["p3"],
      [("S1", "1.2 galv sheet 1 250 × 3 000", "12"), ("S2", "1.2 galv sheet cut to 720 × 3 000", "4"),
       ("F3a", "12-24 × 25 wafer-head self-driller, heavy-section point", "650"), ("F3b", "10g-16 × 16 wafer-head stitching screw", "300"), ("F4", "12-24 Series 500 screw", "about 50")],
      ["Chalk the centre of every PFC onto the beams first. You'll need these lines again in phase 4.",
       "Lay the sheets lengthwise in four rows of four, starting at the door end (x = −700). Three rows of full 1 250 sheets, and the last row cut to 720.",
       "Lap the long edges 40 mm. Butt the end joints on a PFC: C6, C11 and C16 (x = 2 300, 5 300, 8 300).",
       "Screw to every PFC at 300 centres with the <b>wafer-head</b> self-drillers (F3a), and stitch the laps at 300 (F3b). <b>Keep screws out of the 80 mm strips</b> where the purlins will land (rail lines y = ±200, ±1 200, wall lines ±1 950, edges ±2 175): the purlin bolts clamp the sheet there.",
       "At the sides, screw the sheet into the beam top flange at 600 with the Series 500 screws.",
       "Re-mark the PFC centre lines on top of the sheet."],
      ["No gaps at joints.", "Screws snug, none stripped, all heads low (wafer).", "Purlin strips clear of screws.", "Sheet lies flat, with PFC lines marked on top."],
      ["The sheet dents if you stand between PFCs. Walk on the PFC lines or lay boards."],
      sheets="03")

phase(4, "Rail purlins", "Layer 4 · part 1", ["p4", "p4b"],
      [("A4", "C200-24 purlin, 12 000", "4"), ("F1", "M12 × 40 bolt", "84"), ("F1a", "M12 washer 30 OD", "84"), ("F1b", "M12 all-metal lock nut", "84")],
      ["On the bench, mark the 21 PFC positions on each purlin's bottom flange, at the centre of each PFC flange (x = PFC back + 32).",
       "Cut <b>14 × 40 slots</b> along the purlin at every position <b>except C2</b> (x = −68), which gets a round 14 mm hole.",
       "Lay each purlin with its <b>web on its rail line</b>. At y = −1 200 and −200 the flanges point to −y. At y = +200 and +1 200 they point to +y. Each runs the full 12 m, x = −700 to 11 300.",
       "String-line each web, then drill 14 mm through the sheet and the PFC top flange, using the slot centre as a guide.",
       "Fit M12 bolts head down through the purlin, with a 30 mm washer under the head. The nut goes under the PFC flange: reach in from the open side of the PFC.",
       "At <b>C2</b>, tighten fully: this is the fixed point. Everywhere else, tighten snug, back off a quarter turn and fit the lock nut, so the purlin can slide but can't lift."],
      ["Webs on their lines ±2 over 12 m.", "Pairs 1 000 apart ±2 (y = −1 200 to −200, and +200 to +1 200).",
       "Purlin tops level ±2.", "C2 bolts tight; every other bolt snug and locked."],
      ["Never use screws here. The purlins bow upward when hot and the bolts hold them down."],
      hp="Confirm your rack wheel spacing before drilling anything in this phase. The rails are drawn 1 000 apart in each pair, at y = ±200 and ±1 200.",
      sheets="04, 07")

phase(5, "Wall purlins, edge purlins and noggins", "Layer 4 · part 2", ["p5", "p5b"],
      [("A5", "C200-19 purlin, 11 500", "4"), ("A6a–d", "C200-19 noggins, cut on site", "30"), ("A7", "Noggin cleat 50 × 50 × 3, 150 long", "60"),
       ("F1/F1a/F1b", "M12 bolt, washer, lock nut (wall purlins)", "40"), ("F4", "Series 500 screw (edge purlins)", "about 40"), ("F3c", "12g hex screws (cleats)", "480")],
      ["<b>Wall purlins</b>: web at y = ±1 950 (under the outside face of the wall), flanges pointing in, x = −200 to 11 300. Slot and bolt them to the PFCs the same way as the rail purlins: tight at C2, snug and locked elsewhere.",
       "<b>Edge purlins</b>: web flush with the outside of the beams (y = ±2 175), flanges pointing in, x = −200 to 11 300. Screw the bottom flange through the sheet into the beam top flange at 600.",
       "Measure web to web for every noggin and cut it 6 mm short. The rows are at x = −700 and −450 (apron, between the rail purlins only), −200 (front closer), 0 (under the front wall), 11 100 (under the rear wall) and 11 300 (rear closer).",
       "<b>Cope</b> each noggin end that meets the open side of a purlin: cut the flanges back 80 mm and trim the web to 155 high, so it slides past the lips (sheet 07).",
       "Fix each end with a cleat: 4 screws into the purlin web and 4 into the noggin web. Keep the noggin tops flush with the purlins."],
      ["Wall purlin webs at y = ±1 950, ±2.", "All 30 noggins in, tops flush ±1.",
       "Wall purlin top flange straight: check it with a 3 m straightedge. The wall panels sit on it."],
      ["The front-wall noggin will carry the door posts. Leave room to add a stiffener under each post once RDM confirms where they are."],
      sheets="04, 07")

phase(6, "Insulate", "Layer 5", ["p6"],
      [("N2", "Soft stone-wool roll, unfaced, 50 mm", "35 m²"), ("N1", "Rockwool slab 100 mm, 140 kg/m³+", "100 m²")],
      ["<b>Soft roll first.</b> Cut 200 mm strips, fold them double and push them inside every purlin and noggin, past the lips, along the full length. Only inside the insulated box (x = −200 to 11 300), not on the apron.",
       "<b>Slab, layer 1.</b> Cut the 100 mm slab square to fit between purlins: tight to the web on the closed side, tight to the lips on the open side. Cut 2–3 mm oversize so it holds by friction.",
       "<b>Slab, layer 2.</b> Same again, with the joints staggered at least 300 mm from layer 1.",
       "Fill between the wall and edge purlins too. The outer wall insulation will stand on this.",
       "Leave the apron (x = −700 to −200) empty."],
      ["No gaps or voids visible.", "Top flush with the purlin tops, nothing proud.", "Purlin insides fully packed."],
      ["Keep the rockwool dry. Cover it if the building is open to weather."],
      drawing=("vrail", 70, "The C is packed with soft roll; the slab fills between purlins."), sheets="06, 07")

phase(7, "Floor pans and V rails", "Layer 6", ["p7", "p7b"],
      [("A8a/b", "120 × 10 base plate, hot (6 000 + 4 888)", "4 + 4"), ("A9a/b", "50 × 50 × 6 angle, hot V rail", "4 + 4"),
       ("S3–S8", "3 mm galv floor pans", "20 pieces"), ("A10", "Rail end stop", "4"), ("F5", "M10 bolt + rivnut + 4 mm spacer", "about 90"), ("F6", "M10 × 30 bolt (end stops)", "8")],
      ["<b>In the shop</b>: weld each angle, apex up, onto its base plate with 50 mm stitch welds at 200 centres on both sides. Drill the plates at 500 centres, 32 mm off the centreline on the purlin-flange side. Cut the door ends at 45° in plan.",
       "Lay the pans <b>loose</b> in the five runs, from x = −100 to 11 046: three at 3 000 and one at 2 296 per run, lapped 50, with the door-end sheet on top. The outer runs have their 80 mm upstand at the wall line.",
       "Set each rail on its purlin with the base plate centred on the web and the door end at x = 12.",
       "Use the plate as a template to drill the purlin top flange and fit M10 rivnuts.",
       "Bolt down with a 4 mm spacer washer under the plate at every bolt, so the pan edges are free to slide underneath.",
       "String-line and level every rail. Adjust with thin shims under the plate if you need to.",
       "Bolt the end stops onto the rails at the rear, x = 10 790 to 10 890."],
      ["Each pan edge slides by hand under the plates.", "No bolt goes through a pan.",
       "Rails straight ±1 in any 3 m.", "Gauge 1 000 ±2.", "Level across each pair ±1."],
      ["Don't screw or seal the pans down along the rails. They must be free to grow about 20 mm when hot."],
      sheets="05, 07")

phase(8, "Apron, rail joint and roll test", "Apron", ["p8"],
      [("A8c/A9c", "Cold rail assembly, 697", "4"), ("S9", "6 mm chequer plate infill", "3"), ("F5", "M10 bolt + rivnut", "about 12")],
      ["Fit the cold rails from x = −700 to −3, on the rail purlins in front of the doors. These can be bolted tight: they stay cold.",
       "Set the joint at the door line: <b>15 mm</b> gap, 45° cuts lined up, everything cold.",
       "Drop the chequer plate panels in between the rail purlins onto the apron noggins and screw them at the corners.",
       "<b>Roll test</b>: push an empty rack the full length and back on both lanes. Look for tight spots, and check the V wheels sit on the apex all the way."],
      ["Joint gap 15 ±1.", "Hot and cold rail tops level across the joint ±1.", "Rack rolls the full length without binding."],
      ["Outside the outer rail purlins the apron drops 200 mm to the sheet. Your runway or a guard goes there, not covered by this set."],
      drawing=("door", 115, "Door threshold: sheet 08."), sheets="05, 08")

phase(9, "Hand over to the oven install", "Oven on top", ["p9"],
      [("F8", "High-temp silicone 260 °C+", "8 tubes"), ("—", "C200 stiffeners under the door posts", "2 (once RDM confirms)")],
      ["Survey the rail tops and wall purlin top flanges, and write the levels down.",
       "Mark the wall lines: inside face at y = ±1 900 and outside at ±1 950 on the wall purlins; the front wall on the x = 0 noggin; the rear wall on the x = 11 100 noggin.",
       "Fit the door post stiffeners where RDM says.",
       "The walls stand on the wall purlins and noggins. Seal the pan upstands to the inside face of the walls with high-temp silicone.",
       "The outer 200 mm insulation stands on the floor rockwool between the wall and edge purlins. Run the edge flashing from the purlin ends up behind the cladding.",
       "<b>First heat-up</b>: bring it up in steps (60, 120, then 180 °C, an hour at each). Then check the rail joint has closed up but not shut, no rail has lifted, the purlin bolts are still snug, and a rack rolls while hot."],
      ["Levels recorded.", "Door post stiffeners in.", "First heat-up checks done."],
      ["Don't load racks until an engineer has signed off the layout against your real rack weights."],
      hp="Door post positions and door weight from RDM, plus their bleed fan rate and 180 °C rating, before the doors go on and before the first heat-up.",
      sheets="01, 06")

# ------------------------------------------------------------------ sign-off
rows = []
for n, t in PH:
    rows.append(f"<tr><td>{n}</td><td>{t}</td><td></td><td></td><td></td></tr>")
page("Sign-off sheet", f"""
<table class="sign"><thead><tr><th>Phase</th><th>Work</th><th>Checked by</th><th>Date</th><th>Notes / levels</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<div class="cols2" style="margin-top:6mm">
<div><h3>Plan set (rev {REV})</h3>{ul(['01 Notes, levels, sheet list','02 Base frame','03 Sheet layout','04 Purlin frame and setting-out','05 Floor pans and rails','06 Section and wall base','07 Rail detail and fabricated parts','08 Door threshold','09 Cutting list: steel','10 Sheet, insulation, fixings, stock'])}</div>
<div><h3>Contents of this manual</h3>{ul(['Design check','Before you start'] + [f'Phase {n}: {t}' for n, t in PH] + ['Sign-off sheet'])}</div>
</div>""", "Keep with the job")

# ------------------------------------------------------------------ html
css = P["print_vars"] + """
@page{size:A4 landscape;margin:0}
*{box-sizing:border-box}html,body{margin:0;padding:0;font-family:'DejaVu Sans','Liberation Sans',sans-serif;color:#111;font-size:8.3pt;line-height:1.34}
.pg{width:297mm;height:210mm;padding:9mm 11mm 8mm;page-break-after:always;display:flex;flex-direction:column;gap:4mm;overflow:hidden}
.hd{display:flex;justify-content:space-between;align-items:baseline;border-bottom:.5mm solid #111;padding-bottom:2mm}
.hd h2{margin:0;font-size:17pt;letter-spacing:-.01em}.hd .k{font-size:8pt;color:#555;text-transform:uppercase;letter-spacing:.06em}
.ft{display:flex;justify-content:space-between;font-size:7pt;color:#666;border-top:.25mm solid #999;padding-top:1.5mm;margin-top:auto}
.bd{flex:1;min-height:0}
h3{font-size:10pt;margin:2.5mm 0 1.4mm}h4{margin:0 0 1mm;font-size:8.6pt}
p{margin:0 0 2mm}
.cols2{display:grid;grid-template-columns:1fr 1fr;gap:9mm}.cols3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8mm}
.phase{display:grid;grid-template-columns:121mm 1fr;gap:7mm;height:100%}
.imgs{display:flex;flex-direction:column;gap:2.5mm}
.imgs figure{margin:0;overflow:hidden}.imgs img{width:100%;height:auto;display:block;border:.25mm solid #bbb}
.imgs figure.draw{border:.25mm solid #bbb;padding:1.5mm;background:#fff}.imgs figcaption{font-size:7pt;color:#555;margin-top:1mm}
.tint{font-size:7pt;color:#777;margin:0}
.dwg svg{display:block}
ol.steps{margin:0;padding-left:5mm}ol.steps li{margin-bottom:1mm}
ul.dots{margin:0;padding-left:4.5mm}ul.dots li{margin-bottom:1.1mm}
ul.tick{margin:0;padding:0;list-style:none}ul.tick li{padding-left:5mm;position:relative;margin-bottom:.8mm}
ul.tick li::before{content:"";position:absolute;left:0;top:.6mm;width:2.6mm;height:2.6mm;border:.3mm solid #111}
table{border-collapse:collapse;width:100%}
table.need td,table.need th{border-bottom:.2mm solid #ccc;padding:.7mm 1.5mm;text-align:left;vertical-align:top;font-size:8pt}
table.need th{font-size:7pt;color:#555;text-transform:uppercase;letter-spacing:.05em;border-bottom:.3mm solid #111}
table.need td:first-child{font-weight:700;white-space:nowrap}table.need td:last-child{white-space:nowrap}
.box{border:.35mm solid #111;padding:2mm 3mm;margin-top:2.5mm}.box p{margin:0}
.check{background:#f3f6f8}.warn{border-color:#d2452a}.warn h4{color:#d2452a}.hold{background:#fff4e8;border-color:#d2452a;margin:0 0 2mm}.hold h4{color:#d2452a;text-transform:uppercase;letter-spacing:.06em}
.cover{display:grid;grid-template-columns:118mm 1fr;gap:9mm;height:100%;align-items:start}
.cover h1{font-size:30pt;margin:1mm 0 3mm;line-height:1.05}.eyebrow{font-size:8pt;text-transform:uppercase;letter-spacing:.08em;color:#d2452a;font-weight:700}
.lede{font-size:10pt}.small{font-size:7.5pt;color:#555}
.cover-img img{width:100%;border:.25mm solid #bbb}
table.stack td{border-bottom:.2mm solid #ccc;padding:1.4mm 2mm;font-size:9pt}table.stack td:first-child{font-weight:700;width:7mm;color:#d2452a}table.stack td:last-child{color:#555;white-space:nowrap}
table.sign td,table.sign th{border:.25mm solid #666;padding:2.3mm 2mm;text-align:left;font-size:8.5pt}table.sign th{background:#e9edf0;font-size:7.5pt;padding:1.5mm 2mm}
table.sign td:nth-child(3),table.sign td:nth-child(4){width:34mm}table.sign td:nth-child(5){width:70mm}
""" + P["style"]
N = len(pages)
out = ['<!doctype html><html><head><meta charset="utf-8"><style>' + css + "</style></head><body>"]
for i, (title, kicker, body) in enumerate(pages):
    hd = "" if i == 0 else f'<div class="hd"><h2>{title}</h2><span class="k">{kicker}</span></div>'
    out.append(f'<div class="pg">{hd}<div class="bd">{body}</div><div class="ft"><span>Oven floor platform · construction manual · rev {REV} · {DATE} · concept design, not checked by an engineer</span><span>{i+1} / {N}</span></div></div>')
out.append("</body></html>")
open(os.path.join(here, "manual.html"), "w").write("".join(out))
print("pages", N)
