"""Rebuild oven-floor-platform.html in place from plans.json, the parts model and the viewer sources.
Safe to run again: every generated block is replaced, never appended.
Usage (from oven-floor/):  python3 plans.py . && python3 tools/pagebuild.py
  DRAFT=1   adds the draft banner under the header.
  STRICT=1  also fails when plans.json still carries rev F text (normally that is only reported: plans.py owns it).
"""
import html, json, math, os, re, sys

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
F = os.path.join(ROOT, "oven-floor-platform.html")
t = open(F).read()
FROM_PLANS = []          # every block copied from plans.json (drawings, tables, notes); checked on its own at the end


def n(*keys):
    return sum(CNT.get(k, 0) for k in keys)


def fx(mark):
    return [r for r in S["FIX"] if r[0] == mark][0][2]


def sp(v):
    """12000 -> '12 000', -667.5 -> '−667.5' (the page's number style)."""
    s = f"{v:,.0f}" if abs(v - round(v)) < 1e-9 else f"{v:,.1f}"
    return s.replace(",", " ").replace("-", "−")


def e(s):
    return html.escape(str(s))


WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()


def w(k):
    """Small counts as words, the way the page writes them: 4 -> 'four'."""
    return WORDS[k] if 0 <= k < len(WORDS) else sp(k)


NBSP = "\u00a0"


def nb(s, times=True):
    """Keep numbers in one piece on a phone with no-break spaces: '1 250', '180 °C', 'x = 6 000' and, in running text, '16 × 46'.
    Only for this script's own text, never the drawings (it would break their viewBox). times=False for narrow cells."""
    s = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", NBSP, s)
    s = re.sub(r"(?<=\d) (?=(?:°C|mm|m²|m|kW|Nm|t|OD)\b)", NBSP, s)
    s = re.sub(r"\b([xy]) = ", rf"\1{NBSP}={NBSP}", s)
    s = re.sub(r"(?<=\d) (?=%)", NBSP, s)
    if times:
        s = re.sub(r"(?<=\w) × (?=[\d±])", f"{NBSP}×{NBSP}", s)
        s = re.sub(rf"(?<![\w-])(\d+-\d+{NBSP}×{NBSP}\d+)", r'<span class="nw">\1</span>', s)   # screw sizes: 12-24 × 22 in one piece
    return s


def plan(s):
    """A block copied from plans.json: used as it is, and checked for stale text on its own at the end."""
    FROM_PLANS.append(s)
    return s


def joined(xs):
    return ", ".join(xs[:-1]) + " and " + xs[-1] if len(xs) > 1 else "".join(xs)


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


# ------------------------------------------------------------------ numbers the text quotes (all from geom / parts)
NOGX = {nm: xw for (xw, fd, i0, i1, nm) in NOG}                          # noggin rows by name
RAILS = w(len(VR))                                                       # 'four'
RAIL_Y = " and ".join(f"±{sp(y)}" for y in sorted({abs(v) for v in VR}))  # ±200 and ±1 200
WALL_Y = sp(max(abs(l[0]) for l in LONG if l[4] == "wall"))             # 1 950
PITCH = PFCX[1] - PFCX[0]                                                # 600
CN = len(PFCX)                                                           # C21
X_FIX = PFCX[FIXED_PFC] + PFC_DIR[FIXED_PFC] * PFC["b"] / 2              # the fixed stud at C2, x = −67.5
TIPS = 2 * (BEAM_C - HB["b"] / 2)                                        # 4 100 between the bottom-flange tips
SLOT_L = SLOT["front"] + SLOT["rear"]                                    # 46
FREE = SLOT["front"] - parts.M12["r"]                                    # 30 free travel toward the door
BEHIND = SLOT["rear"] - parts.M12["r"]                                   # 4 behind the stud
PAST = {c["id"]: c["past"] for c in parts.CONNS if "past" in c}          # thread past the nut, by joint
DOOR_GAP, SPLICE = HOT0 - COLD1, HOT_SPLICE[1] - HOT_SPLICE[0]           # 15, 12
POST = (min(STIFF["y"]) - STIFF["leg"], max(STIFF["y"]) + STIFF["leg"])  # door posts centred 1 350 to 1 650 out
JOINTS = [f"C{k + 1}" for k, (xb, d) in enumerate(zip(PFCX, PFC_DIR))
          if any(abs(xb + d * PFC["b"] / 2 - c[0]) < 1 for c in SHEET_COLS)]   # C1, C6, C11, C16
ROWS = " / ".join(sp(b - a) for a, b in SHEET_ROWS)                      # 1 250 / 1 115 / 1 250 / 855
LAP = SHEET_ROWS[0][1] - SHEET_ROWS[1][0]                                # 40
REAR_SHEET = SHEET_COLS[-1][1] - SHEET_COLS[-1][0]                       # 2 967.5
NEST = S["pan_nest"]
SOFT = str(S["INSUL"][1][2]).replace("m2", "m²")
SLABS = S["INSUL"][0][2]

# fixed point, studs and packs
FIXED = joined([f"C{k + 1}" for k in FIXED_PFCS])                        # 'C1 and C2': round 16 holes, nuts tight
SLOT0 = f"C{max(FIXED_PFCS) + 2}"                                          # C3, the first slotted stud
X_STUD = [xb + d * PFC["b"] / 2 for xb, d in zip(PFCX, PFC_DIR)]           # stud x on each PFC: −667.5, −67.5 …
WALL_C0 = next(k for k, x in enumerate(X_STUD) if x >= LONG[1][2])         # the wall purlins' first stud: C2
STUD_Y = sorted({abs(l[0] + l[1] * PB_BOLT_Y) for l in LONG if l[4] in ("rail", "wall")})   # 238, 1 238, 1 912
PACK_YS = ", ".join(f"±{sp(y)}" for y in STUD_Y[:-1]) + f" and ±{sp(STUD_Y[-1])}"
PACK_BEAM = sum(1 for p in DB.parts if DB.types[p["t"]]["key"] == "shim" and p["l"].startswith("Pack under the y"))   # 42
PACK_PFC = n("shim") - PACK_BEAM                                           # 126
PACK_ALL = n("shim") + n("apack")                                          # 182 spots to level
PLATES = joined([f"{v:g}" for v in PACK_PLATES])                            # 1, 2, 5 and 10
BEAM_PACK_OUT = BEAM_PACK_Y[1] - EDGE                                       # beam packs 5 past the outer flange tip
PFC_PACK_OUT = (75 - PFC["b"]) / 2                                          # PFC packs 5 past each flange edge
_ANC = [p for p in DB.parts if DB.types[p["t"]]["key"] == "anc"][0]["c"][0]   # anchor stud: ('z', x, y, centre z, r, length, ...)
ANC_L = _ANC[5]                                                             # M12 × 160
EMBED = round(-SHIM - (_ANC[3] - ANC_L / 2))                                # 110 into the concrete
DEPTH = EMBED + ANCHOR_TAB["t"]                                             # anchor depth stop: 120 + pack below the tab top
STAND = round(ANC_L - DEPTH)                                                # the stud stands 40 − pack above the tab top
GRIND = SHIM - 2                                                            # 2 is the thinnest pack: grind PFC spots more than 4 above the datum
PACKER = CLEAT["z0"] - HB["tf"]                                             # 13.5 packer under each cleat
STITCH = sorted(xb + o for xb in PFCX[:-1] for o in LAP_STITCH)            # lap stitches along each lap: −490, −240, 110 …
ROOM = NOGX["under front wall"] - (NOGX["front closer"] + T_STD + NOG_CLEAT["t"])   # 195 from the x = −200 cleats to the x = 0 web
_APRON = next(r for r in NOG if r[4] == "apron front")
APRON_L = f"L{_APRON[2] + 1}–L{_APRON[3] + 1}"                             # L3–L6: the bays where the x = −200 noggin-leg screws face the door
F3F_FRONT = sum(1 for p in DB.parts if p["l"].startswith("Front track leg screw"))  # 8 screws hold the front panels
# rails, end stops, pans, chequer plate
STOP_TOP = Z_PLT + STOP["leg"]                                              # 447
STOP_BIG = Z_PLT + 150                                                      # 497 with a 150 × 100 × 10, 150 leg up
R_ROOT = STOP_TOP - 10 - Z_V                                                # about 50: biggest groove-root radius for the 100 stop
TUCK_W, TUCK_B = BASE_W / 2 - PAN_GAP, BASE_W / 2 - PAN_GAP_B               # pans tuck 18 (web side), 14 (bolt side)
SPACER_CLEAR = PAN_GAP_B - BASE_BOLT_Y - 12                                 # bolt-side pan edge 6 clear of the 24 OD spacer
PAN_X, _a = [], PANX0                                                       # pan pieces along each run, as parts.build() lays them
while True:
    _b = min(_a + PAN_L, PANX1)
    PAN_X.append((_a, _b))
    if _b >= PANX1:
        break
    _a = _b - PAN_LAP
PAN_MID = PANS[1][1] - PANS[1][0]                                           # S3/S4 852 wide
PAN_OUTW = PAN_OUT - (VR[-1] + PAN_GAP_B)                                   # outer pans 616 + 80 up
BLANK = PAN_OUTW + PAN_UP - parts.BEND_DED                                  # flat blank about 691
TONGUE = PAN_NOTCH["y"] - (VR[-1] + PAN_GAP_B)                              # S5a tongue 214
CHQ_L = CHQ_X[1] - CHQ_X[0]                                                 # S9 542 long
# wall base
TRK_PAST = TRACK["side_x1"] - WALL["rear"][1]                               # side tracks run 50 past the rear wall
NOTCH = [5 * round(v / 5) for v in (TRACK["side_x1"] + 25 - (WALL["rear"][1] + 1 + TRACK["t"]), parts.TRK_O1 - parts.TRK_O0, TRACK["leg"] + 5)]
MOVE = ('At the rear wall the oven and the floor move up to about 10 to 20 relative to each other, either way: the oven ahead while heating '
        '(its panels heat first and grow about 21), the floor ahead while cooling')
CERT = f'C{NBSP}0.25 % max, S{NBSP}0.05 % max, no lead'                       # the stud certificate (F1s)
F8 = 'only where nothing moves: the front track to the front panels and the side flashing laps. Never inside the oven or between the pans and the walls'

# ------------------------------------------------------------------ header
lede = (f'<p class="lede">An insulated all-steel floor for the powder-coating oven, good for 180 °C. Your {w(n("hb"))} 125 × 125 I-beams run along the outside, '
        f'{n("pfc")} hot-rolled 125 channels go across between them, 1.2 mm sheet covers the frame, and a C200 purlin frame on top holds 200 mm of '
        f'rockwool and carries the walls and the {RAILS} V rails. Rev {REV} answers your question about bolting the purlins down once the sheet covers the frame: '
        'M12 studs are welded into the channel top flanges in the shop, pointing up. The sheet and the purlins drop over them, and every nut goes on from above. '
        f'All {sp(len(DB.parts))} parts are in the 3D model, down to each stud, washer, nut, screw, rivnut and weld, with a close-up of each kind of joint, '
        'so you can check it all before you cut and order.</p>')
sub(r'<p class="lede">.*?</p>', nb(lede))
dl = f'''<dl>
      <dt>Oven, external</dt><dd>11 100 × 3 900 (11 500 × 4 300 clad)</dd>
      <dt>Oven, internal</dt><dd>11 000 × 3 800 × 2 500</dd>
      <dt>Platform</dt><dd>{sp(X1 - X0)} × {sp(2 * EDGE)} (beams out to out)</dd>
      <dt>Walls / roof</dt><dd>+200 mm rockwool outside</dd>
      <dt>Running temp</dt><dd>180 °C (RDM drg says 30–80)</dd>
      <dt>Floor insulation</dt><dd>200 mm rockwool</dd>
      <dt>Top of floor</dt><dd>{Z_PAN:.0f} above slab + packs</dd>
      <dt>Top of rail</dt><dd>about {Z_V:.0f} above slab + packs: measure the first rail</dd>
      <dt>Drawings</dt><dd>mm · rev {REV}</dd>
    </dl>'''
sub(r'<dl>.*?</dl>', nb(dl, times=False))


# ------------------------------------------------------------------ draft banner (DRAFT=1 python3 tools/pagebuild.py)
t = re.sub(r"\n?<!-- draft -->.*?<!-- /draft -->", "", t, flags=re.S)
if os.environ.get("DRAFT"):
    banner = (f'<!-- draft --><p class="draft"><b>Draft for a first look.</b> This is rev {REV} as it stands while the final review runs. '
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
         f'Your {w(n("hb"))} 125 × 125 I-beams run the full {sp(X1 - X0)} along the outside, {sp(2 * EDGE)} out to out, on steel packs with no grout. '
         f'{n("pfc")} cross members of 125 PFC, cut {sp(2 * PFC_HALF)}, sit between them at {PITCH} centres with their tops flush at {Z_B}. '
         f'Each PFC end bolts through an {CLEAT["L"]}-long piece of 150 × 90 × 8 angle, slid into the channel once the PFC is down: {w(len(CLEAT_PFC_BOLTS))} M12s '
         f'into the PFC web and {w(len(CLEAT_BEAM_Z))} into the beam web, {n("cb")} bolts in all. {n("tab")} tabs butt welded to the beam bottom flanges take the '
         'M12 chemical anchors.'),
    card("Purlin studs", "Studs under the PFCs, nuts from above",
         'This answers your question: nobody needs to get under the sheet. In the shop, before the PFCs go in, '
         f'M12 × {STUD["L"]} class 4.6 plain set screws, low-carbon with a certificate, are pushed up through {STUD["hole"]} holes in their top flanges, welded '
         'underneath on two flats and torque-tested to 30 Nm. '
         f'The sheet, drilled {SHEET_HOLE} where each of the {n("stud")} studs measures, drops over them, then the purlin. A 30 OD washer and an all-metal lock nut go on '
         f'from above, inside the C, with an 18 mm deep socket on a 3/8" drive ratchet. That leaves about {PAST["purlin-pfc"]:.0f} of thread past the nut.'),
    card("Sheet", "1.2 mm sheet over the frame",
         f'{n("sheet")} whole 1 250 × 3 000 sheets and {n("sheetc")} cut ones, laid lengthwise from the middle of the C1 flange so every end joint lands on the '
         f'middle of a PFC flange. {w(n("sfill")).capitalize()} thin filler strips cut from the offcuts cover the front half of C1. Once the frame is in, the studs '
         'are measured and each sheet is trimmed and drilled to suit before it goes down. '
         f'Side laps are {LAP}, stitched two per bay, and none falls under a purlin. Low wafer-head self-drillers hold it down, so the purlins and rockwool sit '
         'flat. The sheet is the underside of the insulation box: it keeps the rockwool in and carries no wheel load.'),
    card("Purlin frame", "C200 purlins carry the rails and walls",
         f'{w(n("lp", "wp", "ep")).capitalize()} C200 purlins run lengthwise on the sheet: {w(n("lp"))} C20024 rail purlins with their webs right under the rails '
         f'(y = {RAIL_Y}), {w(n("wp"))} C20019 wall purlins under the side walls (±{WALL_Y}) and {w(n("ep"))} edge purlins on the beams (±{sp(EDGE)}). '
         f'The rail and wall purlins drop over the studs at each PFC they cross. The edge purlins bolt to the beam top flange, one M10 × {EDGE_BOLT_L} per bay. '
         f'{n("nog")} noggins close the ends and carry the front and rear walls. Each noggin end is coped past the purlin lips and cleated.'),
    card("Insulation", "Soft roll in the Cs, rigid slab between",
         f'The rigid slab won\'t go past the purlin lips, so every C is packed with soft stone-wool roll first ({e(SOFT)}), cut round the nuts and stiffeners. '
         f'Then two 100 layers of 1 200 × 600 slab are cut square to fit between the purlins, joints staggered 600: {e(SLABS)}, which includes 10% for cutting. '
         'Never proud of the purlin tops, because a proud slab lifts the pans; 0 to 5 below is fine. Check with a straightedge across each pair of purlins, '
         'shave any proud spot, and never pack slabs up.'),
    card("Rails", f"{RAILS.capitalize()} V rails on bolted base plates",
         f'Each V rail is a 50 × 50 × 6 angle, apex up, stitch-welded in the shop to a {BASE_W} × {BASE_T} base plate with a {RUNNER["w"]} × {RUNNER["t"]} runner '
         'welded underneath. The runner sits right over the purlin web, so the wheel load goes straight down it. The square-cut angle stands on its inner toe '
         f'corners, so the rail top is about {Z_V:.0f}: measure the first rail. The plate bolts to the purlin top flange with '
         f'M10 × 40s into steel rivnuts, {BASE_BOLT_Y} off the rail line, 50 from each plate end (the last rear-plate bolt at x = {sp(STOP["x"] - 30)}, clear of the end stop) and never more than 500 apart. A {SPACER} mm spacer on each rivnut '
         f'leaves an {RUNNER["t"]} slot beside the runner for the loose pan edges. The rails break with a {SPLICE} gap at x = {sp(HOT_SPLICE[0])} and a '
         f'square-cut {DOOR_GAP} gap at the door line. Welded end stops sit at x = {sp(STOP["x"])}, their tops at least 10 above the wheel axles.'),
    card("Expansion", "One fixed point per purlin",
         f'Each purlin is hot on top and cool underneath and wants to grow lengthwise. The rail purlins are held tight at {FIXED}, the two studs in front of the '
         f'door line, both cold; the wall purlins start at x = {sp(LONG[1][2])}, so they are held at C{WALL_C0 + 1}. Each purlin grows toward the rear: about 22 '
         f'at C{CN} at 180 °C. From {SLOT0} back every stud sits in a slot with {FREE} free toward the door, under an all-metal lock nut snugged, then backed off '
         'a quarter turn, so the purlin slides. The nut still holds it down with about 0.5 play; near the first and last three studs it may lift up to about '
         '1 mm when hot, which is normal. Never tighten the slotted nuts or fit bigger washers. The hot base plates slide on their bolts too, and the rear '
         f'closer moves with the purlins: keep {REAR_FREE} clear behind x = {sp(X1)}. The pans are loose. Give the V wheels on one side of each rack about 3 mm '
         'of side float: a hot rack grows about 2 mm across a 1 m wheel spacing.'),
    card("Oven walls", "Walls stand in a track on a gasket",
         f'The wall panels stand on 50 × {GASKET} glass-fibre gasket in a {TRACK["t"]:g} galv U track, {TRACK["inside"]} inside. The side tracks are screwed to the '
         f'wall purlins and run {TRK_PAST} past the rear wall, to x = {sp(TRACK["side_x1"])}. The side panels stand loose in them, so the side walls and the '
         f'floor can slide past each other. {MOVE}. The front wall is screwed to its track on the '
         f'x = {sp(NOGX["under front wall"])} noggin: that is the oven\'s fixed point, where the floor hardly moves. The rear track sits loose on the '
         f'x = {sp(NOGX["under rear wall"])} noggin, screwed to the rear panel only. Galv flashings close the side and rear edges. No silicone inside the oven '
         'or between the pans and the walls.'),
    card("Trade-off · heat", "About 4 to 6 kW more heat loss",
         'The purlin webs cross the insulation, which insulating blocks would avoid. The thin webs limit it, but they still leak roughly 4 to 6 kW at 180 °C, '
         'on top of about 2 kW through the rockwool. That is under 10% of the 70 kW heater. The slab under the frame will run warm, which is fine for concrete.'),
    card("Wheel loads", "Good to about 1 t per wheel",
         f'The wheel load goes from the rail and its runner straight down the web of a {T_RAIL:g} mm C20024 rail purlin, and the continuous {BASE_W} × {BASE_T} '
         'base plate spreads it between PFCs. My rough check allows about 1 t per wheel. If your racks are heavier, have an engineer size it before you order '
         'the rail purlins. Rack wheels need high-temperature bearings or bronze bushes.'),
]
changed = [
    f'<b>Purlins drop over studs, so nobody needs to get under the sheet.</b> That answers your question. In the shop, before the PFCs go in, {n("stud")} '
    f'M12 × {STUD["L"]} set screws are pushed up through the PFC top flanges and their heads welded underneath. The drilled sheet and then the purlin drop '
    'over them, and a 30 OD washer and an all-metal lock nut go on from above, inside the C, with an 18 mm deep socket on a 3/8" drive.',
    f'<b>Studs are plain class 4.6, low-carbon, with a certificate, and each one is torque-tested.</b> Galvanised or zinc-plated bolts must not be welded '
    '(zinc fume, porous weld), and welding spoils 8.8. Class 4.6 alone does not guarantee a weldable steel, so order the set screws cold-forged from '
    f'low-carbon steel, with a certificate: {CERT}. The studs locate and hold down; at {FIXED} they also hold the rail purlins\' fixed point, which the '
    'engineer checks (hold point 5). Drill the '
    f'{STUD["hole"]} holes from a jig so each stud line is straight to ±1.5. With the PFC upside down, turn each head so two flats face along the PFC and weld '
    f'those two: a {STUD["weld"][0]} fillet over the full flat, wrapped round both corners, about {STUD["weld"][1]} each. Cold galv the head and weld only, '
    'not the thread. Before the PFC leaves the shop, run a plain M12 nut onto each stud over a 12 to 16 spacer (a short tube or stacked washers, so the nut is fully on the thread) and torque it to 30 Nm, no more. Grind out and '
    f're-weld any stud that turns ({n("stud")} checks).',
    f'<b>Rail purlins are fixed at {FIXED}.</b> Both studs get round {SLOT["c2"]} holes and tight nuts (about 30 Nm). Both are cold and in front of the '
    f'door line, so they hardly move relative to each other. The wall purlins start at x = {sp(LONG[1][2])}, so they are fixed at C{WALL_C0 + 1}, their first stud. '
    f'{SLOT0} to C{CN}: {SLOT["w"]} × {SLOT_L} slots, {SLOT["front"]} toward the door and {SLOT["rear"]} toward the rear of the stud, because the purlins only '
    f'grow rearward from C{FIXED_PFC + 1} (about 22 at C{CN}). Mark the holes from the studs and cut them on the bench. The slotted nuts are snugged, then '
    'backed off a quarter turn: never tighten them or fit bigger washers.',
    f'<b>No grout: steel packs, set from a level survey.</b> A {SHIM} gap is too thin to grout. Before the beams go down, mark the PFC lines on the slab and '
    f'take levels at all {PACK_ALL} pack spots: {PACK_BEAM} beam packs, {n("apack")} anchor packs and {PACK_PFC} PFC packs at y = {PACK_YS}. The {SHIM} pack '
    f'goes on the highest beam or anchor spot; grind (diamond cup wheel) any PFC spot more than {GRIND} above it. Each pack is at most 3 plates of '
    f'{PLATES}, thickest on top: order the plates from the survey, plus 15 %. Beam packs stand {BEAM_PACK_OUT:g} past the outer flange tip and are tacked on '
    f'that tip. PFC packs overhang the flange {PFC_PACK_OUT:g} each side and are tacked. The slotted anchor packs are clamped by the anchor nut, not tacked.',
    f'<b>Anchor tabs are butt welded, with a {ANCHOR_TAB["hole"]} hole.</b> The tab is flush with the flange, so there is no corner for a fillet. Bevel both '
    'faces, weld both sides with the beam upside down, grind the underside flush. The bigger hole lets the 14 SDS bit through, and a slotted 75 × 150 pack '
    f'sits under each tab and the flange beside it. Drill until the hole is {EMBED} into the concrete: set the depth stop at '
    f'{DEPTH} + pack below the tab top ({DEPTH + SHIM} for a {SHIM} pack). Dry-fit the stud: it stands {STAND} − pack above the tab top '
    f'({STAND - SHIM} on a {SHIM} pack).',
    f'<b>PFCs go in bare, cleats after, drilled from outside the beam.</b> A PFC with both cleats bolted on can\'t drop between the beams. Lower the bare PFC '
    f'between the bottom-flange tips ({sp(2 * PFC_HALF)} into a {sp(TIPS)} gap), line its studs up on string lines and pack it so its top is flush with the '
    f'beam tops. Then slide each cleat in under the beam top flange, stand it on a {PACKER:g} packer on the beam bottom flange and G-clamp it to the PFC web. '
    'From outside the beam, drill web and leg together with a pistol drill on its side or a right-angle drill: 6 pilot, then 14. A mag drill does not fit '
    'between the root fillets: it stays in the shop for the stud holes.',
    f'<b>Sheet holes drilled from the measured studs.</b> Don\'t drill from the set-out. After phase 2, tape along each stud line from its joint stud '
    f'({joined(JOINTS)}) and record every stud. Trim each sheet\'s rear end so it finishes on the next joint stud line ±1 (the rear sheets at x = '
    f'{sp(SHEET_COLS[-1][1])}). Drill the holes from the measured positions with a {SHEET_HOLE} step drill, or lay the sheet on the stud tips and tap to '
    f'dimple. R{SHEET_HOLE / 2:g} half notches at the joint studs. The rear sheets are cut to {sp(REAR_SHEET)} and their {sp(SHEET_X0 - X0)} offcuts fill '
    'the front half of the C1 flange, so every fixing there sits on full plies.',
    f'<b>Lap stitches two per bay.</b> Stitch each side lap at PFC back + {LAP_STITCH[0]} and + {LAP_STITCH[1]}: x = '
    f'{", ".join(sp(x) for x in STITCH[:4])} … {sp(STITCH[-2])}, {sp(STITCH[-1])}. That is {len(STITCH)} per lap and {n("st")} in all, off the PFC flanges and '
    'clear of the noggins.',
    f'<b>Edge purlin bolts are M10 × {EDGE_BOLT_L}</b> (× 40 was too long). Drill the edge purlin 13 on the bench, lay it and mark the sheet through it, lift it '
    'off, drill 11 through the sheet and beam flange from above, then re-lay and bolt.',
    f'<b>Noggin fixings you can reach, with the right screw.</b> The {n("stf")} door-post stiffeners go into their noggins on the bench, before the noggin is '
    f'cleated in: at hand-over they would be buried. Cleat screws sit {NOG_CLEAT["gauge"]} from the heel so a driver fits. Fit and screw the x = '
    f'{sp(NOGX["front closer"])} row completely before the x = {sp(NOGX["under front wall"])} row: its noggin-leg screws in the {APRON_L} bays face the '
    f'door, with only {ROOM:.0f} to the x = {sp(NOGX["under front wall"])} noggin web. If that row is already in, use a nutsetter no longer than 48 on a driver head of '
    '135 or less. Back-to-back '
    f'cleats take {w(len(NOG_CLEAT["zp"]))} long screws (F3e), driven from the wider bay (at L2 and L7 from the 740 side); outside faces are screwed from '
    f'outside. F3c is a 12-24 × {parts.NS_L} hex with a #4 point (drills 5.5 or more), not a 12-14 × 20 #3 Metal Tek. If no #4 is stocked, use F3e '
    f'(12-24 × 32 #5) for these too. The rear closer rides free: not screwed to C{CN}.',
    '<b>Rockwool: never proud, 0 to 5 below is fine.</b> Order the slab with a thickness tolerance of −1/+3 (EN 13162 T5) or tighter; on delivery, two slabs '
    'stacked under a flat board measure 198 to 206 (send back anything outside that); over 203 the top layer stands proud and is shaved. After layer 2, lay a straightedge across each pair of purlins and shave any proud wool with a long '
    'insulation knife or a rasp board run along the purlin tops. Never pack slabs up.',
    f'<b>Base plates sit on a welded runner, finished before phase 4.</b> A {RUNNER["w"]} × {RUNNER["t"]} flat under each plate, from the rail line '
    f'{RUNNER["w"]} toward the purlin flange, puts the wheel load straight down the purlin web. In the shop, weld the runner first, check the plate straight, '
    'then weld the rail and the end stop, all before phase 4: the finished plate is the template for its rivnuts, and welding after marking can sweep '
    'the hole line.',
    f'<b>{SPACER} mm spacers, the hot plates slide, and the rivnuts are marked from the plate.</b> Rivnut head and spacer make {RIVNUT_HEAD + SPACER:g}, '
    f'{RUNNER["t"] - RIVNUT_HEAD - SPACER:g} under the runner, so the runner always bears. The middle bolt of each hot plate is tight in a round {FIX_HOLE} '
    f'hole; the rest sit in {HOT_SLOT[1]} × {HOT_SLOT[0]} slots with a sleeve, so the bolt clamps tight and the plate slides. Rivnuts go in with the rail '
    f'purlins, before the soft roll: sit each plate on its runner, runner edge on the web\'s outer face, {RUNNER["t"]} mm packers under its outer edge, two '
    'G-clamps. Mark the round holes with a '
    f'{FIX_HOLE} transfer punch and each slot through a centring slug ({HOT_SLOT[0]} × {HOT_SLOT[1]} × 6, 3 mm centre hole; the shop makes two). Pilot 5, '
    f'drill {FIX_HOLE}, set the rivnuts. At bolting (10 to 25 °C), centre the plate on its fixed bolt: every sleeve within ±1 of its slot centre.',
    f'<b>Rail top about {Z_V:.0f}: measure the first rail.</b> The square-cut angle stands on its inner toe corners, so the apex is {Z_V - Z_PLT:.1f} above '
    f'the plate (38 to 39.6 with the toe radius). The stitch welds fill the 45° groove at each toe. For RDM: rail top 385 to 387 with the toe radius: send them the measured figure.',
    f'<b>Rail joints: a {SPLICE} gap at x = {sp(HOT_SPLICE[0])}, and the door joint cut square.</b> Set the {SPLICE} gap with a spacer, level the rail apexes '
    f'across it and break the rail-head edges 2 × 45°. At the door line the {DOOR_GAP} gap has square ends.',
    f'<b>End stops checked against your wheels.</b> The stop top ({STOP_TOP:.0f}) must stand at least 10 above the wheel axle: the rail top (about {Z_V:.0f}: measure it) plus '
    f'the wheel\'s groove-root radius. Keep the {STOP["leg"]} × {STOP["leg"]} × {STOP["t"]} if that radius is about {R_ROOT:.0f} or less. Otherwise use '
    f'150 × {STOP["leg"]} × {STOP["t"]}, 150 leg up (top {STOP_BIG:.0f}), and check the rack frame clears {STOP_BIG:.0f}. Weld a 6 fillet across the front heel '
    f'({STOP["L"]}) and along both sides of the foot (2 × {STOP["leg"]}). Design force at least 10 kN per stop at axle height, for the engineer; gussets only '
    'if more than about 14 kN is needed. No silicone pad: silicone inside the oven craters powder coat.',
    f'<b>Pan edges clear of the bolt spacers.</b> The base-plate bolts sit on the flange side of each rail, so the pan edges are {PAN_GAP} from the rail line '
    f'on the web side (tucked {TUCK_W:g} under the plate) and {PAN_GAP_B} on the bolt side (tucked {TUCK_B:g}, {SPACER_CLEAR} clear of the 24 OD spacers). '
    f'S3/S4 are {PAN_MID} wide and the outer pans {PAN_OUTW} + {PAN_UP} up. Before each plate is lowered, check every spacer sits flat on its rivnut head '
    'and every pan edge is at least 2 clear of it.',
    f'<b>Pans start at x = {sp(PANX0)}, 14 onto the front closer\'s flat.</b> Lay each run\'s front piece to a string line at {sp(PANX0)} and let the '
    f'{PAN_LAP} laps take up the length: {"; ".join(f"{sp(a)} to {sp(b)}" for a, b in PAN_X)}, so the rear pieces are '
    f'{sp(PAN_X[-1][1] - PAN_X[-1][0])}. The chequer plate (S9) is now {CHQ_L} long, x = {sp(CHQ_X[0])} to {sp(CHQ_X[1])}, screwed at {sp(CHQ_SCREW_X[0])} '
    f'and {sp(CHQ_SCREW_X[1])}, {PANX0 - CHQ_X[1]} short of the pans.',
    f'<b>Pan notches cut on the flat blank, pans ordered as whole sheets.</b> The first piece of each outer run (S5a, one left, one right) is notched so the '
    f'front wall stands on the x = {sp(NOGX["under front wall"])} noggin, not on a loose pan: on the blank (about {BLANK:.0f} wide), notch '
    f'{PAN_NOTCH["x"] - PANX0:g} along x by {BLANK - TONGUE:.0f} across from the upstand edge, leaving a {TONGUE:g} tongue, R10 inside corner, before folding. '
    f'At the rear end of each S5a and S5, notch the blank\'s corner {PAN_LAP} × {BLANK - (PAN_OUTW - PAN_LAP_TRIM):.0f} at the upstand edge, so the flat '
    f'lies inside the lower piece\'s upstand. Order {NEST["1250 x 3000"]} sheets of 3.0 galv 1 250 × 3 000, or {NEST["1500 x 3000"]} of 1 500 × 3 000. '
    'No silicone between the pans and the walls.',
    '<b>New: the oven wall base.</b> The panels stand on a glass-fibre gasket in a 1.2 galv track. The side walls stand loose, the front wall is screwed '
    'down as the oven\'s fixed point, and the rear wall slides. The side tracks and gaskets run '
    f'{TRK_PAST} past the rear wall, to x = {sp(TRACK["side_x1"])}, in two {sp(TRACK["joint"])} lengths a side, butted at x = {sp(TRACK["joint"])} with a '
    f'screw 25 each side of the joint. {MOVE}. Notch the rear outer insulation round the side-track ends at both rear corners (about {NOTCH[0]} along × '
    f'{NOTCH[1]} across × {NOTCH[2]} high). Galv flashings close the side and rear edges. Silicone (F8) {F8}.',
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
sub(r'<section aria-labelledby="h-review">.*?</section>', nb(review))


# ------------------------------------------------------------------ drawings
def pdf_sheets():
    """Which sheet of the A3 plan set holds what, read from the sheet list in make_pdf.py so this page quotes the same numbers."""
    try:
        src = open(os.path.join(ROOT, "make_pdf.py")).read()
        body = src[src.index("\nsheets = ["):src.index("\nN = len(sheets)")]
    except (OSError, ValueError):
        return {}, 0
    found, entries = {}, re.split(r"\n    \(", body)[1:]
    for i, ent in enumerate(entries, 1):
        keys = re.findall(r'dwg\("(\w+)"', ent)
        keys += ["notes"] * ("{notes}" in ent) + ["conns"] * ('P["conns"]' in ent) + ["lists"] * ('P["cut"]' in ent or 'P["fix"]' in ent)
        for k in keys:
            found.setdefault(k, []).append(f"{i:02d}")
    return found, len(entries)


SHEETS, N_SHEETS = pdf_sheets()
REV_G_SHEETS = {"notes": ["01"], "frame": ["02"], "sheet": ["03"], "purlins": ["04"], "pans": ["05"], "section": ["06"], "wall": ["06"],
                "vrail": ["07"], "fab": ["08"], "door": ["09"], "conns": ["10", "11"], "lists": ["12", "13"]}
if any(k not in SHEETS for k in REV_G_SHEETS):
    print("WARNING make_pdf.py: could not read its sheet list, so the page quotes the rev G sheet numbers")
    SHEETS, N_SHEETS = REV_G_SHEETS, 13


def sheet_ref(k):
    return ("sheet " if len(SHEETS[k]) == 1 else "sheets ") + joined(SHEETS[k])


def fig(key, cap, wmin, wide=False):
    d = D[key]
    svg = plan(render(d, style_attr=f'style="min-width:{wmin}px" '))
    title = plan(f"<b>{e(d['title'])}</b>")
    cap = nb(f"Sheet {SHEETS[key][0]} · 1:{d['sc']:g}. {cap}")
    return f'<figure{" class=wide" if wide else ""}><div class="fig">{svg}</div><figcaption>{title} {cap}</figcaption></figure>'


def table(head, rows, qcols=(2, 3)):
    return plan('<div class="tablewrap"><table><thead><tr>' + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr></thead><tbody>"
                + "".join("<tr>" + "".join(f'<td{" class=q" if i in qcols else ""}>{e(c)}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
                + "</tbody></table></div>")


draw = f'''<section aria-labelledby="h-set">
  <h2 id="h-set">Construction drawings <span class="ref">Floor only · same sheets as the PDF</span></h2>
  <p class="note">These are the drawings from the {N_SHEETS}-sheet A3 plan set, rev {REV}, which prints to scale. The PDF also has the notes ({sheet_ref("notes")}), the connection schedule ({sheet_ref("conns")}) and the cutting lists and stock order ({sheet_ref("lists")}). On this page those are the joint cards under the 3D model and the tables below. On a phone, scroll each drawing sideways.</p>
  {fig("frame", f"The I-beams, the {n('pfc')} PFCs at {PITCH} centres, the cleats, the anchor tabs, the {n('stud')} purlin studs and the steel packs.", 980)}
  {fig("sheet", "How the 1 250 × 3 000 sheets lay out: the screw rows, the stud holes, the lap stitches and the filler strips on C1.", 980)}
  {fig("purlins", f"The C200 purlins and noggins on top of the sheet, the purlins' fixed points at {FIXED} and the door-post stiffeners.", 980)}
  {table(["Purlin", "Web at y", "Flange points", "Section", "Length", "x range", "Role"], P["setting"], (1, 4))}
  {fig("pans", f"Loose floor pans and the {RAILS} V rails, with the {SPLICE} gap at x = {sp(HOT_SPLICE[0])} and the square-cut {DOOR_GAP} gap at the door line.", 980)}
  {fig("section", "Cut across the floor on a PFC.", 900)}
  <div class="details">
    {fig("wall", "Wall purlin, edge purlin and I-beam, with the oven wall standing in its base track on the gasket, and the side flashing.", 620)}
    {fig("vrail", f"V rail on its runner, base plate and rail purlin. All {RAILS} rails are the same.", 620)}
    {fig("door", f"The rail purlin runs straight through the door line; only the rails and base plates are cut. The studs at {FIXED}, {sp(-X_STUD[0])} and {sp(-X_FIX)} in front of the line, are the rail purlins' fixed point.", 620)}
    {fig("fab", "The purlin stud, end cleat, anchor tab, purlin slots, noggin cope, end stop, base plate, and the runner and rail welds.", 1000, True)}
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
  {plan('<ol class="plain">' + "".join(f"<li>{e(x)}</li>" for x in P["notes"]) + "</ol>")}
</section>'''
sub(r'<section aria-labelledby="h-bom">.*?</section>', bom)

# ------------------------------------------------------------------ build order (short form of the manual's phases)
steps = [
    ('Before you start: hold point 1, then the shop work.',
     'Settle hold point 1 first: the studs fix the rail and wall purlin lines, and the wheel size sets the end stops. Order to hold point 4. Cut the '
     f'{n("pfc")} PFCs to {sp(2 * PFC_HALF)} (never longer), drill the stud holes from a jig, weld the {n("stud")} studs under the top flanges on two flats '
     'each, cold galv the heads and welds, then torque-test every stud to 30 Nm. '
     f'Cut the {n("cleat")} cleats and drill their 150 legs. Butt weld the {n("tab")} anchor tabs onto the beams. Finish the base plates now, before phase 4: '
     'weld the runners, check them straight, then stitch-weld the V rails and the end stops. Make two centring slugs for the slotted rivnuts.'),
    ('Set out and place the I-beams.',
     f'Door line and centreline on the slab, frame {sp(X1 - X0)} × {sp(2 * EDGE)}, diagonals {sp(round(math.hypot(X1 - X0, 2 * EDGE)))} within 5. Before the '
     f'beams go down, mark the PFC lines and take levels at all {PACK_ALL} pack spots. The {SHIM} pack goes on the highest beam or anchor spot; grind any PFC '
     f'spot more than {GRIND} above it. Order the plates by thickness from the survey, plus 15 %. Level the beam tops ±2 over 12 m on steel packs: at most '
     f'3 plates of {PLATES}, thickest on top, no grout. Tack the beam '
     f'packs on the outer flange tip. Then set the {n("anc")} anchors: depth stop at {DEPTH} + pack below the tab top ({DEPTH + SHIM} for a {SHIM} pack), '
     f'so each hole is {EMBED} into the concrete.'),
    ('Fit the PFCs.',
     f'Lower each bare PFC between the bottom-flange tips, studs up: backs at x = {sp(PFCX[0])}, {sp(PFCX[1])} … {sp(PFCX[-2])}, open side to the rear; '
     f'C{CN} turned with its back at {sp(X1)}. Tape every back from x = {sp(PFCX[0])} with one tape: each within ±2 of its mark. Line the studs up on '
     f'string lines using the ±{sp((TIPS - 2 * PFC_HALF) / 2)} end play. Pack under each PFC at every stud line, {PFC_PACK_OUT:g} past each flange edge, '
     f'so its top is flush with the beam tops (±2). Slide in each cleat, stand it on a {PACKER:g} packer, heel hard on both webs, and '
     'G-clamp it to the PFC web. Drill web and leg together from outside the beam (pistol drill on its side or '
     'right-angle drill, 6 pilot then 14) and bolt, then drill the PFC web through the cleat and bolt. Re-check square and level, then tack the packs.'),
    ('Lay the 1.2 sheet.',
     f'Tape along each stud line from its joint stud ({joined(JOINTS)}) and record every stud. Trim each sheet\'s rear end to finish on the next joint stud '
     f'line ±1, then drill a {SHEET_HOLE} hole (step drill) at every stud from the measured positions, with R{SHEET_HOLE / 2:g} half notches at the joint '
     f'studs. Start on the middle of the C1 flange (x = {sp(SHEET_X0)}) with the filler strips in front. Rows {ROWS} with {LAP} laps; end joints on '
     f'{joined(JOINTS)}. Wafer-head screws at 300 centres, kept 12 clear of the purlin strips. Stitch each side lap two per bay, at PFC back + '
     f'{LAP_STITCH[0]} and + {LAP_STITCH[1]}.'),
    ('Rail purlins.',
     f'Mark each purlin from the studs and cut its holes on the bench: round {SLOT["c2"]} at {FIXED}, {SLOT["w"]} × {SLOT_L} slots from {SLOT0} back. Drop '
     f'it over the studs, webs on y = {RAIL_Y}. Washer and lock nut from above, inside the C: tight at {FIXED} (about 30 Nm). Everywhere else snug, then back '
     'off a quarter turn, so the purlin slides. The nut still holds it down with about 0.5 play; near the first and last three studs it may lift up to '
     'about 1 mm when hot, which is normal. Never tighten the slotted nuts or fit bigger washers. Check each slotted stud sits '
     f'{BEHIND} from the rear end of its slot. Then the rivnuts: sit each finished base plate on its runner, runner edge on the web\'s outer face, with '
     f'{RUNNER["t"]} mm packers under its outer edge at both ends and in the middle so it sits level, and G-clamp it to the flange. '
     f'Mark through it with a {FIX_HOLE} transfer punch in the round holes and a centring slug in the slots, then pilot 5, drill {FIX_HOLE} and set the M10 '
     'rivnuts. A spare M10 bolt or a plastic cap in each keeps wool out of the thread until the plates go on.'),
    ('Wall purlins, edge purlins and noggins.',
     f'Hold point 2 first (RDM). Wall purlins at ±{WALL_Y} go over their studs like the rail purlins; their first stud, C{WALL_C0 + 1}, is the fixed one. '
     f'Edge purlins at ±{sp(EDGE)}: drill them 13 on the bench, lay them, mark the sheet through, lift them off, drill 11 through the sheet and beam flange '
     f'from above, re-lay and bolt, one M10 × {EDGE_BOLT_L} per bay. Fit the {n("stf")} door-post stiffeners into their x = {sp(NOGX["under front wall"])} '
     f'noggins on the bench, then cleat in all {n("nog")} noggins, the x = {sp(NOGX["front closer"])} row before the x = {sp(NOGX["under front wall"])} '
     f'row. Cleat screws are 12-24 × {parts.NS_L} #4 point (F3c). Each back-to-back pair takes {w(len(NOG_CLEAT["zp"]))} 12-24 × 32 #5 (F3e) through both '
     'cleats and the web, from the wider bay (from the 740 side at L2 and L7). On outside faces, wafer screws (F3a) go in from outside. The rear closer is '
     f'not screwed to C{CN}: keep {REAR_FREE} clear behind it.'),
    ('Insulate.',
     'Soft roll inside every C first, cut round the nuts and stiffeners, then two 100 layers of slab with staggered joints. Lay a straightedge across each '
     'pair of purlins: never proud, 0 to 5 below is fine. Shave proud wool with a long insulation knife or a rasp board, and never pack slabs up. Leave the '
     'apron empty.'),
    ('Pans and rails.',
     f'Lay the pans loose, x = {sp(PANX0)} to {sp(PANX1)}: each run\'s front piece to a string line at {sp(PANX0)}, door-end piece on top at each {PAN_LAP} '
     f'lap, the notched S5a pieces at the front corners. Lay each base plate over its rivnuts and bolt down: {SPACER} mm spacer flat on every rivnut head, '
     'with every pan edge at least 2 clear of it; a sleeve in every slot, within ±1 of the slot centre at 10 to 25 °C; middle bolt tight; '
     f'high-temperature threadlocker (230 °C or more), about 25 Nm. Set the {SPLICE} gap at x = {sp(HOT_SPLICE[0])} with a spacer and level the rails across it. Rail top '
     f'about {Z_V:.0f}: measure the first rail.'),
    ('Apron and roll test.',
     f'Cold rails on the apron, a square-cut {DOOR_GAP} gap at the door line, chequer plate between (x = {sp(CHQ_X[0])} to {sp(CHQ_X[1])}, '
     f'{PANX0 - CHQ_X[1]} short of the pans). Push an empty rack the full length and back on both lanes.'),
    ('Hand over to the oven install.',
     f'Screw the side tracks to the wall purlins, x = 0 to {sp(TRACK["side_x1"])} in two {sp(TRACK["joint"])} lengths a side, and the front tracks to the '
     f'x = {sp(NOGX["under front wall"])} noggin. Lay the gasket and stand the panels: side walls loose in their tracks, front wall screwed (the fixed point), '
     'rear track loose on its noggin. Notch the rear outer insulation round the side-track ends. Fit the side and rear flashings. Silicone '
     f'{F8}. First heat-up after hold point 3, in steps: 60, 120, then 180 °C. No racks until hold point 5.'),
]
build = ('<section aria-labelledby="h-build">\n  <h2 id="h-build">Build order <span class="ref">Phases as in the construction manual PDF, with full steps '
         'and checks</span></h2>\n  <ol class="steps" style="counter-reset:s -1">\n'
         + "\n".join(f"    <li><span><b>{a}</b> {b}</span></li>" for a, b in steps) + "\n  </ol>\n</section>")
sub(r'<section aria-labelledby="h-build">.*?</section>', nb(build))

checks = [
    ('Hold point 1 · before the PFC shop work (phase 2).',
     'Your rack wheel gauge and wheel loads, the wheel OD and groove-root diameter, the rack mass and push speed, and RDM\'s side wall line. The studs welded '
     f'into the PFCs fix the rail purlin webs at y = {RAIL_Y} and the wall purlin webs at ±{WALL_Y}, under the outside face of RDM\'s side walls (|y| '
     f'{sp(WALL["side"][0])} to {sp(WALL["side"][1])}), so settle these before any stud is welded. Get the wheel loads before you order the C20024 rail '
     f'purlins: my rough check allows about 1 t per wheel. The wheel size sets the end stops: the stop top ({STOP_TOP:.0f}) must stand at least 10 above '
     'the wheel axle.'),
    ('Hold point 2 · RDM doors, before phase 5.',
     f'Each door post must be centred {sp(POST[0])} to {sp(POST[1])} out from the oven centreline, so it sits over a stiffener. We need the door weight too, and '
     f'RDM\'s door bottom seal or sill: closed doors leave a gap under the {sp(2 * WALL["front_y"][0])} opening.'),
    ('Hold point 2 · RDM walls, before phase 5.',
     'Did RDM supply their own floor channel? It would replace our track S12. Is it OK to screw the track legs into their panel skins? Check the front and '
     f'rear wall positions: {WALL["side"][1] - WALL["side"][0]} mm panels, front wall at x = {sp(WALL["front"][0])} to {sp(WALL["front"][1])}, rear wall at '
     f'x = {sp(WALL["rear"][0])} to {sp(WALL["rear"][1])}. The front wall is the oven\'s fixed point: can the front panels take about 5 to 8 kN along the oven '
     f'through the {F3F_FRONT} track-leg screws (F3f), or will RDM give the front wall its own restraint?'),
    ('Hold point 3 · RDM, before the first heat-up.',
     'Is the oven rated for 180 °C? RDM\'s drawing says 30–80 °C, so confirm the seals, fans and controls. And its fume exhaust: ask for the bleed rate '
     'and whether it can be throttled. At full flow the 70 kW heater may not reach 180 °C.'),
    ('Hold point 4 · when ordering.',
     'Gasket rated 550 °C or more. Base-plate threadlocker rated 230 °C or more. Stud set screws class 4.6, plain, cold-forged low-carbon, with a '
     f'certificate: {CERT}. Never galvanised, zinc plated or 8.8. '
     f'F3c 12-24 × {parts.NS_L} hex with a #4 point, not a 12-14 × 20 #3 Metal Tek. Rockwool slab thickness tolerance −1/+3 (EN 13162 T5) or tighter. Pack '
     f'plates of {PLATES} by thickness from the slab survey, plus 15 %.'),
    ('Hold point 5 · engineer, before loading racks.',
     'This is a concept design with rough hand checks, good to about 1 t per wheel. Have it signed off with your real rack loads before you load it. The '
     f'engineer also checks the fixed point: friction of 0.3 × (dead load + all wheel loads on one rail purlin) against the {FIXED} studs (about 15 kN '
     'each), plus the apron noggin\'s cleats and its screws into C1. And the end stops, at a design force of at least 10 kN per stop at axle height.'),
    ('Getting racks to the oven.', f'Rail tops end up about {Z_V:.0f} mm above the slab plus packs: measure the first rail. You\'ll need a runway at the '
     'same height outside, or a short ramp.'),
]
conf = ('<section aria-labelledby="h-confirm">\n  <h2 id="h-confirm">Confirm before you build <span class="ref">Hold points stop the job until answered</span></h2>\n'
        '  <ul class="checks">\n' + "\n".join(f"    <li><span><b>{a}</b> {b}</span></li>" for a, b in checks) + "\n  </ul>\n</section>")
sub(r'<section aria-labelledby="h-confirm">.*?</section>', nb(conf))

# ------------------------------------------------------------------ image prompts
P1 = (f'Isometric technical cutaway illustration of an insulated steel floor platform for a large industrial box oven, {(X1 - X0) / 1000:g} m long and '
      f'{2 * EDGE / 1000:g} m wide, on a concrete factory floor. The layers are revealed in steps from the far end toward the near end: first {w(n("hb"))} black '
      f'125 mm I-beams along the long edges with {n("pfc")} black steel channels across between them every {PITCH} mm, bolted at each end with small angle '
      f'cleats; then a flat galvanised steel sheet over the frame; then {w(n("lp", "wp", "ep"))} galvanised C-section purlins running lengthwise on the sheet, '
      'with short C-section noggins across the ends; then dense yellow rock-wool slab insulation 200 mm thick filling between the purlins; then loose '
      f'galvanised steel floor pans. {RAILS.capitalize()} red steel V rails, angles set apex up on flat base plates, run the full length on {RAILS} of the '
      'purlins, stop at the door line, and carry on as short separate rails across a steel chequer-plate apron outside the open double doors. '
      'Semi-transparent outline of the oven\'s insulated wall panels standing on the side purlins. Clean engineering-manual illustration style, white '
      'background, crisp dark linework, flat muted colours, soft shadows, no text, no labels.')
P2 = (f'Photorealistic render of a large galvanised-steel powder-coating box oven inside a clean industrial workshop, raised about {round(Z_PAN, -1):.0f} mm off '
      'the concrete floor on a steel platform, with thick insulated walls clad in galvanised sheet. The front double doors are open, showing a smooth '
      f'galvanised floor inside with {RAILS} red steel V rails running from the back of the oven to the door line and on across a short chequer-plate apron. '
      'A heavy wheeled cantilever rack loaded with long powder-coated products is rolling out on the rails. The platform edge shows black steel I-beams with '
      'channel cross members between them. Overhead LED high-bay lighting, wide-angle eye-level shot, realistic materials, sharp detail.')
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
gen = ("\n\n.draft{border:1.5px solid var(--accent);padding:12px 16px;font-size:15px;max-width:none}\n.nw{white-space:nowrap}\nol.plain{margin:0;padding-left:22px;display:grid;gap:8px;font-size:15px;max-width:80ch}\nfigure.wide{grid-column:1/-1}\n"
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
def flat(s):
    """Text as a reader sees it: entities decoded, no-break spaces as plain spaces."""
    return html.unescape(s).replace(NBSP, " ")


INLINE = re.compile(r"</?(?:a|abbr|b|code|em|i|small|span|strong|sub|sup|tspan|wbr)\b[^>]*>", re.I)
TAG = re.compile(r"<(?=[A-Za-z/!?])[^>]*>")   # any other real tag, not the "x < 60" in a drawing label


def words(s):
    """Markup as a reader sees it: inline tags out, any other tag a full stop (a table cell or a drawing label ends there),
    entities decoded, one space between words."""
    return re.sub(r"\s+", " ", flat(TAG.sub(" . ", INLINE.sub("", s))))


def ctx(s, m):
    return re.sub(r"\s+", " ", s[max(0, m.start() - 50):m.end() + 40]).strip()


def num(s):
    """A whole number: not part of a longer number, a decimal or a spaced thousands group (11 300, 2.5)."""
    return r"(?<![\d.])(?<!(?<![A-Za-z])\d )" + s + r"(?!\.?\d)(?! \d{3}\b)"


page = flat(t)
for bad in ["Rev E", "rev E", "Rev B", "rev B", "10-sheet", "1 at 2296", "1 at 2 296", "Sixteen 1 250"]:
    assert bad not in page, bad

# Text that rev G replaced, from rev F and from the first rev G issue: (pattern, what rev G has now). Each pattern is written so the
# current wording can't trip it: "no grout" / "too thin to grout", "2 × 45°" (the rail-head chamfer) and "the 45° groove" (rail toe
# stitches), M10 × 40 base-plate bolts, "14 holes" (cleats), the end stop's "6 fillet across the front heel", the edge bolt's "nut under
# the beam flange", "not screwed to C21", "rear ones from 6 012", the soft roll ordered in m2, F8 silicone "never between the pans and the
# walls", the S5a notch's "R10 inside corner", the rear wall's x = 11 100, the F3a/F3d "12-24 × 25/32 ... #5", "at 300 centres" (F3a rows),
# "it may lift about 1" (slotted nuts).
STALE = [
    (r"\b0 beam packs\b|\bON \d+ PACKS\b|× 11\.0 \(slots\)", "42 beam packs; top of the steel packs; sleeve 11 long"),
    (r"(?i)(?<!no )(?<!to )\bgrout", "steel packs, no grout"),
    (r"\b14 [×x] 40\b", "16 × 46 purlin slots from C3, round 16 at C1 and C2"),
    (r"(?i)\b(?:hole|tab) 14, 40 in|round 14 hole|hole 14 round", "a 16 hole in the tab, round 16 at C1 and C2"),
    (r"(?i)\b6 fillets?,? (?:on )?both sides|\btabs?\b[^.;]{0,60}\b6 fillet", "the anchor tab butt welded"),
    (r"(?i)\bnut (?:goes |go )?under(?:neath)? the PFC|lock nut underneath", "the nut on top, inside the C"),
    (r"\bM10 [×x] 35\b", "M10 × 40 base-plate bolts"),
    (r"(?i)edge purlin[^.<\"\]]{0,80}\bM10 [×x] 40|\bM10 [×x] 40\b[^.<\"\]]{0,80}edge purlin", "M10 × 30 edge-purlin bolts"),
    (r"\b4 ?mm (?:spacer|slot)|[×x] 4 spacer", "a 6 mm spacer and an 8 slot beside the runner"),
    (r"(?<![×x] )\b45 ?°(?!C| groove)|\b45 deg\b|(?i:angled (?:gap|cut))", "a square door joint (2 × 45° is the rail-head chamfer only)"),
    (r"(?i)joint at (?:x = )?6 ?012|6 ?012 joint|butt joint of plate", "a 12 gap at x = 6 000"),
    (r"(?i)seal the pan upstands?|silicone (?:the |to the )?(?:pans?|upstands?|walls?)\b|walls with (?:high-temp )?silicone", "no silicone at the walls"),
    (r"(?i)C200 stiffener", "angle stiffeners fitted on the bench in phase 5"),
    (r"(?i)(?<!not )(?<!n't )screwed (?:down )?to C21|rows x = [−-]700 and 11 ?300|front apron row and rear closer", "the rear closer riding free"),
    (r"(?i)pans\),? m(?:2|²)\b", "pans ordered as whole sheets"),
    (r"\b[Rr]ev F\b|\bREV F\b|\b2 ?675 parts", "rev G and its part count"),
    # the first rev G issue, before the engineering check
    (r"\bR10 half", f"R{SHEET_HOLE / 2:g} half notches"),
    (num(r"20") + r" holes?\b|\bstep drill to 20\b|\bdrilled 20\b", f"{SHEET_HOLE} sheet holes, drilled where each stud measures"),
    (num(r"382(?:\.6)?") + r"|\b35\.4 above", f"rail top about {Z_V:.0f}: measure the first rail"),
    (r"(?<![\w.])16 [×x] 40\b|(?i:\bC1\b[^.;]{0,25}\bslot\b[^.;]{0,15}\bcentred|\bthe C1 slot\b)", f"round 16 holes at {FIXED}"),
    (r"\b0 ?(?:to|–|-) ?3 (?:mm )?below\b", "rockwool 0 to 5 below the purlin tops"),
    (num(r"[−-]1[34]0"), f"pans start at x = {sp(PAN_X[0][0])}"),
    (r"(?i)\bside (?:wall )?(?:tracks?|gaskets?)\b(?![^.;]*\bpast\b)[^.;(]{0,60}?" + num(r"11 ?100") + r"|\b2 [×x] 11 ?100\b",
     f"side tracks to x = {sp(TRACK['side_x1'])}, in two {sp(TRACK['joint'])} lengths"),
    (r"\b12-24 [×x] 20(?![\d\-–])|\b12-24 [×x] 2[02] hex[^.;]{0,40}#5\b", f"F3c 12-24 × {parts.NS_L} hex, #4 point"),
    (r"(?i)\bfloor moves (?:about )?2[01]\b|\bmoves about 2[01] at the rear", "oven and floor move 10 to 20 relative to each other at the rear wall"),
    (r"(?i)\bstitch(?:ed|es|ing)?\b[^.;]{0,40}\bat 300\b|\blaps? at 300\b", "lap stitches two per bay"),
    (num(r"2 ?340") + "|" + num("557") + "|" + num("856") + r"|\b620 (?:wide|\+ 80)\b|\b218 tongue\b|\btongue[^.;]{0,20}\b218\b",
     f"pans: rear piece {sp(PAN_X[-1][1] - PAN_X[-1][0])}, S3/S4 {PAN_MID}, outer {PAN_OUTW} + {PAN_UP}, {TONGUE} tongue"),
    (r"\b600 ±3\b|\b110 deep\b", "anchor depth stop 120 + pack, below the tab top"),
    (r"(?i)\bopposite flats\b|\bnever a single 1\b|\b4\.6 (?:is low-carbon|is weldable|welds well)",
     "studs welded on two flats along the PFC; class 4.6 plain, low-carbon by certificate"),
    (r"(?i)\bcan(?:'|’)?t lift\b|\bcannot lift\b", "slotted nuts snug then back off a quarter turn; may lift about 1 when hot"),
]
own = re.sub(r"<style\b.*?</style>|<script\b.*?</script>", " ", t, flags=re.S)
for blk in FROM_PLANS:
    own = own.replace(blk, " ")
own = words(own)                                                        # this script's text and the page shell


def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)


model = flat("\n".join(strings(json.loads(pjs.strip()[len("window.OVEN_PARTS="):].rstrip(";")))) + "\n" + vjs)   # parts.js text, decoded
plans_txt = words("\n".join(FROM_PLANS))                                # drawings, tables and notes from plans.json
stale_plans, stale = [], []
for pat, instead in STALE:
    for name, s in (("page text", own), ("model data (parts.js / viewer.js)", model)):
        stale += [f"out-of-date text in the {name}: ...{ctx(s, m)}... (rev {REV}: {instead})" for m in re.finditer(pat, s)]
    hits = list(re.finditer(pat, plans_txt))
    if hits:
        stale_plans.append(f"out-of-date text, {len(hits)} × ...{ctx(plans_txt, hits[0])}... (rev {REV}: {instead})")
assert not stale, "\n".join(stale)
for key, sk in (("cut", "CUT"), ("sheet", "SHEET"), ("insul", "INSUL"), ("fix", "FIX"), ("order", "ORDER")):
    if P[key] != [list(r) for r in S[sk]]:
        stale_plans.append(f"the {key} table is not what parts.py gives now: run python3 plans.py . first")
for msg in stale_plans:
    print("WARNING plans.json:", msg)
assert not (stale_plans and os.environ.get("STRICT")), "plans.json is stale (STRICT=1)"
open(F, "w").write(t)
print("page", len(t), "bytes,", t.count("<script"), "scripts,", len(DB.parts), "parts")
