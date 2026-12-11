"""Rebuild oven-floor-platform.html in place from plans.json, the parts model and the viewer sources.
Safe to run again: every generated block is replaced, never appended.
Usage (from oven-floor/):  python3 plans.py . && python3 tools/pagebuild.py
"""
import html, json, os, re, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, ROOT)
from plans import render  # noqa: E402
import parts  # noqa: E402
from geom import *  # noqa: E402,F401,F403

P = json.load(open(os.path.join(ROOT, "plans.json")))
D = P["drawings"]
DB = parts.build()
S = parts.schedules(DB)
CNT = {T["key"]: T["count"] for T in DB.types}
LV = dict(P["levels"])
F = os.path.join(ROOT, "oven-floor-platform.html")
t = open(F).read()


def n(*keys):
    return sum(CNT.get(k, 0) for k in keys)


def fx(mark):
    return [r for r in S["FIX"] if r[0] == mark][0][2]


def sp(v):
    """12000 -> '12 000' (the page's number style)."""
    return f"{v:,.0f}".replace(",", " ") if abs(v - round(v)) < 1e-9 else f"{v:,.1f}".replace(",", " ")


def e(s):
    return html.escape(str(s))


def sub(pat, new):
    global t
    t2, k = re.subn(pat, lambda m: new, t, count=1, flags=re.S)
    assert k == 1, pat[:70]
    t = t2


def between(a, b, new, keep_b=True):
    """Replace from marker a (inclusive) up to marker b (kept)."""
    global t
    i = t.index(a)
    j = t.index(b, i + len(a))
    t = t[:i] + new + t[j:]


# ------------------------------------------------------------------ header
SOFT = str(S["INSUL"][1][2]).replace("m2", "m²")
SLABS = S["INSUL"][0][2]
lede = (f'<p class="lede">An insulated all-steel floor for the powder-coating oven, good for 180 °C. Your two 125 × 125 I-beams run along the outside, '
        f'{n("pfc")} hot-rolled 125 channels go across between them, 1.2 mm sheet covers the frame, and a C200 purlin frame on top holds 200 mm of '
        f'rockwool and carries the walls and the four V rails. Rev {REV} puts every cleat, bolt, washer, nut, screw, rivnut and weld into the 3D model '
        f'({sp(len(DB.parts))} parts), with a close-up of each kind of joint, so you can check it all before you cut and order.</p>')
sub(r'<p class="lede">.*?</p>', lede)
dl = f'''<dl>
      <dt>Oven, external</dt><dd>11 100 × 3 900 (11 500 × 4 300 clad)</dd>
      <dt>Oven, internal</dt><dd>11 000 × 3 800 × 2 500</dd>
      <dt>Platform</dt><dd>{sp(X1 - X0)} × {sp(2 * EDGE)} (beams out to out)</dd>
      <dt>Walls / roof</dt><dd>+200 mm rockwool outside</dd>
      <dt>Running temp</dt><dd>180 °C (RDM drg says 30–80)</dd>
      <dt>Floor insulation</dt><dd>200 mm rockwool</dd>
      <dt>Top of floor</dt><dd>{LV["Floor (top of pans)"]} above slab + shims</dd>
      <dt>Top of rail</dt><dd>{LV["Top of V rails"]} above slab + shims</dd>
      <dt>Drawings</dt><dd>mm · rev {REV}</dd>
    </dl>'''
sub(r'<dl>.*?</dl>', dl)


# ------------------------------------------------------------------ draft banner (DRAFT=1 python3 tools/pagebuild.py)
t = re.sub(r"\n?<!-- draft -->.*?<!-- /draft -->", "", t, flags=re.S)
if os.environ.get("DRAFT"):
    banner = ('<!-- draft --><p class="draft"><b>Draft for a first look.</b> This is rev F as it stands while the final review runs. '
              'Counts and details may still change. The checked version will replace this page at the same link.</p><!-- /draft -->')
    i = t.index("</header>") + len("</header>")
    t = t[:i] + "\n" + banner + t[i:]


# ------------------------------------------------------------------ the build (summary + what changed)
def card(tag, h, p):
    return f'''    <div class="finding">
      <span class="tag">{tag}</span>
      <h3>{h}</h3>
      <p>{p}</p>
    </div>'''


cards = [
    card("Base frame", "I-beams outside, hot-rolled channel across",
         f'Your two 125 × 125 I-beams run the full {sp(X1 - X0)} along the outside, {sp(2 * EDGE)} out to out. {n("pfc")} cross members of 125 PFC, cut {sp(2 * PFC_HALF)}, '
         f'fit between them at 600 centres with their tops flush at 125. Each PFC end bolts through an {CLEAT["L"]}-long piece of 150 × 90 × 8 angle inside the channel: '
         f'two M12s into the PFC web and two into the beam web, {n("cb")} bolts in all. {n("tab")} tabs welded to the beam bottom flanges take the M12 chemical anchors.'),
    card("Sheet", "1.2 mm sheet over the frame",
         f'{n("sheet")} whole 1 250 × 3 000 sheets and {n("sheetc")} cut ones, laid lengthwise from the middle of the C1 flange so every end joint lands on the middle '
         f'of a PFC flange. Side laps are 40 and none falls under a purlin. Low wafer-head self-drillers hold it down, so the purlins and rockwool sit flat. '
         f'The sheet is the underside of the insulation box: it keeps the rockwool in and carries no wheel load.'),
    card("Purlin frame", "C200 purlins carry the rails and walls",
         f'Eight C200 purlins run lengthwise on the sheet: four C20024 rail purlins with their webs right under the rails (y = ±200 and ±1 200), two C20019 wall '
         f'purlins under the side walls (±1 950) and two edge purlins on the beams (±2 175). Each bolts to every PFC with an M12 through a 14 × 40 slot, a 30 OD '
         f'washer under the head and a lock nut under the PFC flange. {n("nog")} noggins close the ends and carry the front and rear walls. Each noggin end is '
         f'coped past the purlin lips and cleated.'),
    card("Insulation", "Soft roll in the Cs, rigid slab between",
         f'The rigid slab won\'t go past the purlin lips, so every C is packed with soft stone-wool roll first ({e(SOFT)}). Then two 100 layers of '
         f'1 200 × 600 slab are cut square to fit between the purlins, joints staggered 600: {e(SLABS)}, which includes 10% for cutting.'),
    card("Rails", "Four V rails on bolted base plates",
         f'Each V rail is a 50 × 50 × 6 angle, apex up, stitch-welded to a 180 × 10 base plate in the shop. The plate bolts to the purlin top flange with M10s '
         f'into steel rivnuts, {BASE_BOLT_Y} off the rail line, 50 from each plate end and never more than 500 apart. A 4 mm spacer under each bolt leaves the slot '
         f'the loose pan edges slide in. The rails break at the door line with a 15 mm angled gap, and welded end stops sit at x = {sp(STOP["x"])}.'),
    card("Expansion", "One fixed point per purlin",
         'Each purlin is hot on top and cool underneath and wants to grow lengthwise. It is bolted tight only at C2, 80 in front of the door line, so it grows '
         'away from the door. Every other bolt is snug and backed off a quarter turn in its slot under an all-metal lock nut, so the purlin slides but can\'t lift. '
         'The pans are loose. Give the V wheels on one side of each rack about 3 mm of side float: a hot rack grows about 2 mm across a 1 m wheel spacing.'),
    card("Trade-off · heat", "About 4 to 6 kW more heat loss",
         'The purlin webs cross the insulation, which insulating blocks would avoid. The thin webs limit it, but they still leak roughly 4 to 6 kW at 180 °C, '
         'on top of about 2 kW through the rockwool. That is under 10% of the 70 kW heater. The slab under the frame will run warm, which is fine for concrete.'),
    card("Wheel loads", "Good to about 1 t per wheel",
         'The wheel load goes down the web of a 2.4 mm C20024 rail purlin, and the continuous 180 × 10 base plate spreads it between PFCs. My rough check '
         'allows about 1 t per wheel. If your racks are heavier, have an engineer size it. Rack wheels need high-temperature bearings or bronze bushes.'),
]
changed = [
    f'<b>Every part is modelled.</b> All {sp(len(DB.parts))} parts, down to each washer, screw, rivnut, slot, cope and weld, with a clash check over the lot. '
    'The parts list beside the 3D model shows each count against the cutting list.',
    '<b>Every joint has its own card</b> under the 3D model: what it fastens, each ply it passes through, how much thread is left past the nut, how you reach it, '
    'and a close-up that flies the model to a real one, cut open.',
    f'<b>PFC end cleats are {CLEAT["L"]} long, not 100.</b> The flat web between the I-beam\'s root fillets is only about 87 high, so a 100 cleat would not sit flat.',
    f'<b>Anchors go through welded tabs.</b> A drill can\'t reach the beam\'s bottom flange because the top flange is directly above it. {n("tab")} tabs, 100 × 80 × 10, '
    'are welded to the inner bottom-flange tips and the anchors go through them.',
    '<b>Sheet joints moved onto the PFC flanges.</b> The first sheet starts on the middle of the C1 flange (x = −667.5), so every end joint lands on a flange '
    'with a screw row each side. The rows across are 1 250 / 1 115 / 1 250 / 855, so no side lap falls under a purlin.',
    '<b>Edge purlins are bolted</b> to the beam top flange with one M10 per bay. Through 1.9 + 1.2 + 9 mm a self-driller is at its limit.',
    f'<b>Wider rail base plates, bolts kept near the plate ends.</b> With M10 heads 32 off the rail line, the heads hit the rail toes and welds. The plates are now '
    f'180 wide with the bolts {BASE_BOLT_Y} off the line. The old 500 spacing left a 400 unsupported plate end at the 6 012 joint: the bolts now start 50 from each plate end.',
    '<b>Welded end stops.</b> A stop can\'t be bolted to an inverted V rail, and the old one sat below the wheel axle. The stop is now a 100 × 100 × 10 angle '
    'welded across the base plate in the shop.',
]
review = f'''<section aria-labelledby="h-review">
  <h2 id="h-review">The build <span class="ref">Rev {REV} · every joint modelled</span></h2>
  <div class="findings">
{chr(10).join(cards)}
  </div>
  <h3>Changed in rev {REV}</h3>
  <ol class="steps">
    {"".join(f"<li><span>{c}</span></li>" for c in changed)}
  </ol>
</section>'''
sub(r'<section aria-labelledby="h-review">.*?</section>', review)


# ------------------------------------------------------------------ drawings
def fig(key, cap, wmin, wide=False):
    d = D[key]
    return (f'<figure{" class=wide" if wide else ""}><div class="fig">{render(d, style_attr=f"""style="min-width:{wmin}px" """)}</div>'
            f'<figcaption><b>{e(d["title"])}</b> {cap}</figcaption></figure>')


def table(head, rows, qcols=(2, 3)):
    return ('<div class="tablewrap"><table><thead><tr>' + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f'<td{" class=q" if i in qcols else ""}>{e(c)}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
            + "</tbody></table></div>")


draw = f'''<section aria-labelledby="h-set">
  <h2 id="h-set">Construction drawings <span class="ref">Floor only · same sheets as the PDF</span></h2>
  <p class="note">These are the drawings from the 12-sheet A3 plan set, rev {REV}, which prints to scale. The PDF also has the notes (sheet 01), the connection schedule (sheet 10) and the cutting lists (sheets 11 and 12). On this page those are the joint cards under the 3D model and the tables below. On a phone, scroll each drawing sideways.</p>
  {fig("frame", "Sheet 02 · 1:40. The I-beams, the 21 PFCs at 600 centres, the cleats and the anchor tabs.", 980)}
  {fig("sheet", "Sheet 03 · 1:40. How the 1 250 × 3 000 sheets lay out, with the screw rows.", 980)}
  {fig("purlins", "Sheet 04 · 1:40. The C200 purlins and noggins on top of the sheet.", 980)}
  {table(["Purlin", "Web at y", "Flange points", "Section", "Length", "x range", "Role"], P["setting"], (1, 4))}
  {fig("pans", "Sheet 05 · 1:40. Loose floor pans and the four V rails.", 980)}
  {fig("section", "Sheet 06 · 1:20. Cut across the floor on a PFC.", 900)}
  <div class="details">
    {fig("wall", "Sheet 06 · 1:5. Wall purlin, edge purlin and I-beam, with the oven wall dashed.", 620)}
    {fig("vrail", "Sheet 07 · 1:3. V rail on its rail purlin. All four rails are the same.", 620)}
    {fig("door", "Sheet 09 · 1:6. The rail purlin runs straight through the door line; only the rails and base plates are cut.", 620)}
    {fig("fab", "Sheet 08 · 1:6. Cleats, anchor tab, slots, noggin cope, base-plate drilling and the rail weld.", 1000, True)}
  </div>
</section>'''
sub(r'<section aria-labelledby="h-set">.*?</section>', draw)

bom = f'''<section aria-labelledby="h-bom">
  <h2 id="h-bom">Cutting list <span class="ref">Also in the PDF and the CSV file</span></h2>
  <h3>Steel</h3>
  {table(["Mark", "Section", "Cut length", "Qty", "Where it goes", "Stock"], P["cut"])}
  <h3>Sheet</h3>
  {table(["Mark", "Sheet", "Size", "Qty", "Use"], P["sheet"], (3,))}
  <h3>Insulation</h3>
  {table(["Mark", "Material", "Qty", "Notes"], P["insul"], (2,))}
  <h3>Bolts and fixings</h3>
  {table(["Mark", "Fixing", "Qty", "Where"], P["fix"], (2,))}
  <h3>Stock to order</h3>
  {table(["Item", "Qty"], P["order"], (1,))}
  <h3>Notes on the drawings</h3>
  <ol class="plain">{"".join(f"<li>{e(x)}</li>" for x in P["notes"])}</ol>
</section>'''
sub(r'<section aria-labelledby="h-bom">.*?</section>', bom)

# ------------------------------------------------------------------ build order (short form of the manual's phases)
steps = [
    ('Shop work.', f'Cut the {n("pfc")} PFCs to {sp(2 * PFC_HALF)} (never longer) and the {n("cleat")} cleats to {CLEAT["L"]}, and drill them. Weld the {n("tab")} anchor '
     'tabs onto the beams. Slot the purlin bottom flanges (round hole at C2). Drill the rail base plates, stitch-weld the V rails on, and weld the end stops.'),
    ('Set out and place the I-beams.', f'Door line and centreline on the slab, frame {sp(X1 - X0)} × {sp(2 * EDGE)}, diagonals 12 764 within 5. Shim the tops level ±2. Don\'t anchor yet.'),
    ('Fit the PFCs.', 'Cleat both ends: 2 × M12 into the PFC web, 2 into the beam web. Backs at x = −700, −100 … 10 700, open side to the rear; C21 turned with its back at 11 300. '
     f'Square and level, then set the {n("anc")} anchors and grout the shims.'),
    ('Lay the 1.2 sheet.', 'Start on the middle of the C1 flange (x = −667.5). Rows 1 250 / 1 115 / 1 250 / 855 with 40 laps; end joints on C6, C11 and C16. '
     'Wafer-head screws at 300 centres, kept out of the strips where the purlins will land.'),
    ('Rail purlins.', 'Confirm your rack wheel spacing first. Webs on y = ±200 and ±1 200, full length. Bolt to every PFC: tight at C2, snug and backed off a quarter turn everywhere else.'),
    ('Wall purlins, edge purlins and noggins.', f'Wall purlins at ±1 950, edge purlins at ±2 175 with an M10 per bay into the beam flange. {n("nog")} noggins, coped past the lips and cleated.'),
    ('Insulate.', 'Soft roll inside every C first, then two 100 layers of slab with staggered joints, flush with the purlin tops. Leave the apron empty.'),
    ('Pans and rails.', 'Drop the pans in loose. Set each rail on its purlin, drill the purlin through the plate and set the rivnuts, then bolt down with a 4 mm spacer at every bolt.'),
    ('Apron and roll test.', 'Cold rails on the apron, 15 gap at the door line, chequer plate between. Push an empty rack the full length and back on both lanes.'),
    ('Hand over to the oven install.', 'Survey the levels, mark the wall lines, fit the door post stiffeners and seal the pan upstands. First heat-up in steps: 60, 120, then 180 °C.'),
]
build = ('<section aria-labelledby="h-build">\n  <h2 id="h-build">Build order <span class="ref">Full steps and checks in the construction manual PDF</span></h2>\n  <ol class="steps">\n'
         + "\n".join(f"    <li><span><b>{a}</b> {b}</span></li>" for a, b in steps) + "\n  </ol>\n</section>")
sub(r'<section aria-labelledby="h-build">.*?</section>', build)

checks = [
    ('Rack numbers.', 'Loaded weight, number of wheels, wheel spacing and overall width. These set the rail lines and whether single purlins are enough. Needed before the rail purlins are drilled.'),
    ('Heater and bleed fans.', 'Ask RDM for the fume bleed rate and whether it can be throttled. At full flow the 70 kW heater may not reach 180 °C.'),
    ('Oven rating.', 'RDM\'s drawing says 30–80 °C. Confirm the seals, fans and controls for 180 °C.'),
    ('Door posts and ducts.', 'Where RDM\'s door posts and side ducts land on the floor, and the door weight. The front-wall noggin needs a stiffener under each post.'),
    ('Getting racks to the oven.', f'Rail tops end up {LV["Top of V rails"]} mm above the slab plus shims. You\'ll need a runway at the same height outside, or a short ramp.'),
    ('Engineer.', 'These are rough hand checks good to about 1 t per wheel. Have the final layout signed off with the real rack loads.'),
]
conf = ('<section aria-labelledby="h-confirm">\n  <h2 id="h-confirm">Confirm before cutting steel</h2>\n  <ul class="checks">\n'
        + "\n".join(f"    <li><span><b>{a}</b> {b}</span></li>" for a, b in checks) + "\n  </ul>\n</section>")
sub(r'<section aria-labelledby="h-confirm">.*?</section>', conf)

# ------------------------------------------------------------------ image prompts
P1 = ('Isometric technical cutaway illustration of an insulated steel floor platform for a large industrial box oven, 12 m long and 4.35 m wide, on a concrete '
      'factory floor. The layers are revealed in steps from the far end toward the near end: first two black 125 mm I-beams along the long edges with 21 black '
      'steel channels across between them every 600 mm, bolted at each end with small angle cleats; then a flat galvanised steel sheet over the frame; then eight '
      'galvanised C-section purlins running lengthwise on the sheet, with short C-section noggins across the ends; then dense yellow rock-wool slab insulation '
      '200 mm thick filling between the purlins; then loose galvanised steel floor pans. Four red steel V rails, angles set apex up on flat base plates, run the '
      'full length on four of the purlins, stop at the door line, and carry on as short separate rails across a steel chequer-plate apron outside the open double '
      'doors. Semi-transparent outline of the oven\'s insulated wall panels standing on the side purlins. Clean engineering-manual illustration style, white '
      'background, crisp dark linework, flat muted colours, soft shadows, no text, no labels.')
P2 = ('Photorealistic render of a large galvanised-steel powder-coating box oven inside a clean industrial workshop, raised about 330 mm off the concrete floor on a '
      'steel platform, with thick insulated walls clad in galvanised sheet. The front double doors are open, showing a smooth galvanised floor inside with four red '
      'steel V rails running from the back of the oven to the door line and on across a short chequer-plate apron. A heavy wheeled cantilever rack loaded with long '
      'powder-coated products is rolling out on the rails. The platform edge shows black steel I-beams with channel cross members between them. Overhead LED '
      'high-bay lighting, wide-angle eye-level shot, realistic materials, sharp detail.')
sub(r'<pre id="p1">.*?</pre>', f'<pre id="p1">{e(P1)}</pre>')
sub(r'<pre id="p2">.*?</pre>', f'<pre id="p2">{e(P2)}</pre>')

# ------------------------------------------------------------------ 3D section, styles, scripts
sub(r'<section aria-labelledby="h-3d">.*?</section>', open(os.path.join(ROOT, "viewer", "section-3d.html")).read().strip())

css = []
for rule in P["style"].split("}"):
    if "{" not in rule:
        continue
    sel, body = rule.split("{", 1)
    css.append(",".join("svg.pl " + x.strip() for x in sel.split(",") if x.strip()) + "{" + body.strip() + "}")
gen = ("\n\n.draft{border:1.5px solid var(--accent);padding:12px 16px;font-size:15px;max-width:none}\nol.plain{margin:0;padding-left:22px;display:grid;gap:8px;font-size:15px;max-width:80ch}\nfigure.wide{grid-column:1/-1}\n"
       + "\n".join(css) + "\n" + open(os.path.join(ROOT, "viewer", "viewer.css")).read().strip() + "\n\n")
between("@media (prefers-reduced-motion:reduce){*{transition:none!important}}", "/* drawing classes */",
        "@media (prefers-reduced-motion:reduce){*{transition:none!important}}" + gen)

pjs = open(os.path.join(ROOT, "parts.js")).read()
vjs = open(os.path.join(ROOT, "viewer.js")).read()
assert "</script" not in pjs and "</script" not in vjs
a = t.index("<script>\nwindow.OVEN_PARTS=")
b = t.index("</script>", a)
t = t[:a] + "<script>\n" + pjs.strip() + "\n" + t[b:]
a = t.index("<script>\n(function(){\n  var stage=document.getElementById('v3d-stage')")
b = t.index("</script>", a)
t = t[:a] + "<script>\n" + vjs.strip() + "\n" + t[b:]

# ------------------------------------------------------------------ checks
for bad in ["Rev E", "rev E", "Rev B", "rev B", "10-sheet", "1 at 2296", "1 at 2 296", "Sixteen 1 250"]:
    assert bad not in t, bad
open(F, "w").write(t)
print("page", len(t), "bytes,", t.count("<script"), "scripts,", len(DB.parts), "parts")
