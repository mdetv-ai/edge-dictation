"""Rebuild oven-floor-platform.html in place from plans.json, the parts model and the viewer sources.
Safe to run again: every generated block is replaced, never appended.
Usage (from oven-floor/):  python3 plans.py . && python3 tools/pagebuild.py
  DRAFT=1   adds the draft banner under the header.
  STRICT=1  also fails when plans.json still carries rev G text or stale tables (normally that is only reported: plans.py owns it).
"""
import html, json, math, os, re, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, ROOT)
import parts  # noqa: E402
from geom import *  # noqa: E402,F401,F403

def render(d, cls="", style_attr=""):
    """One drawing from plans.json as inline SVG (the same markup as plans.render, kept here so the page can be rebuilt from
    plans.json without running plans.py)."""
    x0, y0, w, h = d["vb"]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" class="pl {cls}" '
            f'{style_attr} role="img" aria-label="{d["title"]}"><title>{d["title"]}</title>{d["body"]}</svg>')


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
EDGE_Y = sp(max(abs(l[0]) for l in LONG if l[4] == "edge"))             # 2 105, the turned top edge purlins
PITCH = CPX[3] - CPX[2]                                                  # 600
CN = len(CPX)                                                            # C21
CP_L = round(2 * CP_HALF)                                                # cross purlin length
CPS = lambda ks: joined([f"C{k + 1}" for k in ks])                       # noqa: E731
FIXED = CPS(list(FIXED_CPS))                                             # 'C1 and C2'
SLIDE0 = f"C{max(FIXED_CPS) + 2}"                                        # C3, the first sliding cleat
LAST_CL = f"C{max(CLEATED_CPS) + 1}"                                     # C20, the last cleated cross purlin
CP_XS = f"{sp(CPX[0])}, {sp(CPX[1])}, then {sp(CPX[2])} to {sp(CPX[-2])} at {PITCH}, and {sp(CPX[-1])}"
ANCH = CPS(ANCHOR_CPS)                                                   # C1, C2, C5 … and C20
JOINTS = CPS(STRIP_JOINT_CPS)                                            # C6, C11 and C16
JOINT_X = joined([sp(CPX[k] + CP_DIR[k] * PB / 2) for k in STRIP_JOINT_CPS])   # 2 300, 5 300 and 8 300: the middle of each flange
HOLES_Y = ", ".join(f"±{sp(y)}" for y in sorted({abs(cross_hole_y(l[0], l[1])) for l in LONG} | {ANCHOR_Y}))
N_TOP = n("lp", "wp", "ep")                                              # 8 top purlins
N_CLEAT = n("xcf", "xcs")                                                # 156 crossing cleats
M16N = fx("F1")                                                          # every M16 × 35
CL_CUT = CL["a_top"] - CL["z0"]                                          # leg A cut away above 73
GAP = CL["t"] + STRIP_GAP_B + STRIP_GAP_P                                # leg B stands in this gap between strips
AN_GAP = ("an " if f"{GAP:g}"[0] == "8" or f"{GAP:g}".startswith("11") else "a ") + f"{GAP:g}"
TRAVEL = CL_SLIDE["c1"] - CL_SLIDE["cold"]                               # 28 free toward the rear
BEHIND = CL_SLIDE["cold"] - CL_SLIDE["c0"]                               # 4 from the heel end, cold
HW = round(2 * M16["hw_r"])                                              # 50 OD washer under the sliding bolt heads
SLV_OVER = SLEEVE_X["L"] - CL["t"]                                       # sleeve 0.5 longer than the cleat is thick
ROWS = parts.strip_rows()
STRIP_W = joined([f"{v:g}" for v in sorted({b - a for a, b, _ in ROWS}, reverse=True)])   # 992, 749, 385, 140 and 69.5
STRIP_N = len(ROWS)                                                      # strips across the floor
STRIP_SHEETS = S["strip_sheets"]
COIL_M = round(S["coil_m"])
COIL_KG = 10 * round(S["coil_m"] * 7.85 / 10)
REV_G_PAN = 332.2                                                        # rev G top of pans, for "how much higher"
RISE = round(Z_PAN - REV_G_PAN)                                          # about 112
NEST = S["pan_nest"]
SOFT = str(S["INSUL"][1][2]).replace("m2", "m²")
SLABS = S["INSUL"][0][2]
AIR = PD - 2 * SLAB["T"]                                                 # still air under the pans
# base edge purlins (the platform's outer edges, under the turned top edge purlins), if the model has them
_BEP = globals().get("BEP") or []
N_BEP = n("bep")                                                         # 2 base edge purlins
BEP_Y = sp(abs(_BEP[0][0])) if _BEP else EDGE_Y                          # their webs, ±2 105
_ECL = globals().get("EDGE_CL") or {}
N_ECL = n("ecl")                                                         # an edge cleat at each end of every cross purlin
# packs and anchors
PACK_Y = sorted({abs(l[0] + l[1] * PB / 2) for l in LONG})               # 235, 1 235, 1 915, 2 140: under every top purlin line
PACK_YS = ", ".join(f"±{sp(y)}" for y in PACK_Y[:-1]) + f" and ±{sp(PACK_Y[-1])}"
PACK_ALL = n("shim") + n("apack")                                        # spots to level
PACK_BEP = sum(1 for p in DB.parts if DB.types[p["t"]]["key"] == "shim" and p["l"].startswith("Pack under the base edge"))
if PACK_BEP:   # the outer line of packs is under the base edge purlins
    PACK_SPOTS = (f'{n("shim") - PACK_BEP} under the cross purlins at y = ' + ", ".join(f"±{sp(y)}" for y in PACK_Y[:-2]) + f' and ±{sp(PACK_Y[-2])}, '
                  f'{PACK_BEP} under the base edge purlins at ±{sp(PACK_Y[-1])}')
else:
    PACK_SPOTS = f'{n("shim")} under the cross purlins at y = {PACK_YS}'
PLATES = joined([f"{v:g}" for v in PACK_PLATES])                         # 1, 2, 5 and 10
GRIND = SHIM - 2                                                         # 2 is the thinnest pack: grind spots more than 4 above the datum
_ANC = [p for p in DB.parts if DB.types[p["t"]]["key"] == "anc"][0]["c"][0]   # anchor stud: ('z', x, y, centre z, r, length, ...)
ANC_L = _ANC[5]                                                          # M12 × 160
EMBED = round(-SHIM - (_ANC[3] - ANC_L / 2))                             # 110 into the concrete
DEPTH = round(EMBED + ANCHOR_CL["t"])                                    # depth stop: this + pack below the foot top
STAND = round(ANC_L - DEPTH)                                             # the stud stands this − pack above the foot top
ROOM = NOGX["under front wall"] - (NOGX["front closer"] + T_STD + NOG_CLEAT["t"])   # 195 from the x = −200 cleats to the x = 0 web
_APRON = next(r for r in NOG if r[4] == "apron front")
APRON_L = f"L{_APRON[2] + 1}–L{_APRON[3] + 1}"                           # L3–L6: the bays where the x = −200 noggin-leg screws face the door
F3F_FRONT = sum(1 for p in DB.parts if p["l"].startswith("Front track leg screw"))  # screws holding the front panels
DOOR_GAP, SPLICE = HOT0 - COLD1, HOT_SPLICE[1] - HOT_SPLICE[0]           # 15, 12
POST = (min(STIFF["y"]) - STIFF["leg"], max(STIFF["y"]) + STIFF["leg"])  # door posts centred 1 350 to 1 650 out
# rails, end stops, pans, chequer plate
STOP_TOP = Z_PLT + STOP["leg"]
STOP_BIG = Z_PLT + 150                                                   # with a 150 × 100 × 10, 150 leg up
R_ROOT = STOP_TOP - 10 - Z_V                                             # biggest groove-root radius for the 100 stop
TUCK_W, TUCK_B = BASE_W / 2 - PAN_GAP, BASE_W / 2 - PAN_GAP_B            # pans tuck 18 (web side), 14 (bolt side)
SPACER_CLEAR = PAN_GAP_B - BASE_BOLT_Y - 12                              # bolt-side pan edge clear of the 24 OD spacer
PAN_X, _a = [], PANX0                                                    # pan pieces along each run, as parts.build() lays them
while True:
    _b = min(_a + PAN_L, PANX1)
    PAN_X.append((_a, _b))
    if _b >= PANX1:
        break
    _a = _b - PAN_LAP
PAN_MID = PANS[1][1] - PANS[1][0]                                        # S3/S4 852 wide
PAN_OUTW = PAN_OUT - (VR[-1] + PAN_GAP_B)                                # outer pans 616 + 80 up
BLANK = PAN_OUTW + PAN_UP - parts.BEND_DED                               # flat blank about 691
TONGUE = PAN_NOTCH["y"] - (VR[-1] + PAN_GAP_B)                           # S5a tongue 214
CHQ_L = CHQ_X[1] - CHQ_X[0]                                              # S9 542 long
# wall base
TRK_PAST = TRACK["side_x1"] - WALL["rear"][1]                            # side tracks run 50 past the rear wall
NOTCH = [5 * round(v / 5) for v in (TRACK["side_x1"] + 25 - (WALL["rear"][1] + 1 + TRACK["t"]), parts.TRK_O1 - parts.TRK_O0, TRACK["leg"] + 5)]
MOVE = ('At the rear wall the oven and the floor move up to about 10 to 20 relative to each other, either way: the oven ahead while heating '
        '(its panels heat first and grow about 21), the floor ahead while cooling')
F8 = 'only where nothing moves: the front track to the front panels and the side flashing laps. Never inside the oven or between the pans and the walls'
PH = parts.PHASES

# ------------------------------------------------------------------ header
base_edge = (f', between {w(N_BEP)} base edge purlins down the outer edges,' if N_BEP else '')
lede = (f'<p class="lede">An insulated all-steel floor for the powder-coating oven, good for 180 °C. Rev {REV} builds the whole frame from one section '
        f'rolled and punched on your own machine: C220 × 70 × 20 × 2.5, holed for M16. {n("cp")} cross purlins{base_edge} sit on steel packs on the slab; '
        f'{w(N_TOP)} top purlins run along the oven on top of them, and a bolted angle cleat joins every crossing: {N_CLEAT} cleats, M16 bolts and normal '
        'nuts, all done up tight and all reached from above, so nothing on the frame is welded. 1.2 mm strips between the cleat lines close the underside, '
        f'200 mm of rockwool fills between the top purlins, and the purlins carry the walls and the {RAILS} V rails. '
        f'All {sp(len(DB.parts))} parts are in the 3D model, down to each bolt, sleeve, washer, nut, screw, rivnut and weld, with a close-up of each kind '
        'of joint, so you can check it all before you roll, cut and order.</p>')
sub(r'<p class="lede">.*?</p>', nb(lede))
dl = f'''<dl>
      <dt>Oven, external</dt><dd>11 100 × 3 900 (11 500 × 4 300 clad)</dd>
      <dt>Oven, internal</dt><dd>11 000 × 3 800 × 2 500</dd>
      <dt>Platform</dt><dd>{sp(X1 - X0)} × {sp(2 * EDGE)} out to out</dd>
      <dt>Frame</dt><dd>C220 × 70 × 20 × 2.5, rolled from the 400 coil</dd>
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


bep_card = ''
if N_BEP:
    bep_card = (f' {w(N_BEP).capitalize()} base edge purlins, the same C220, run the full {sp(X1 - X0)} down the outer edges with their webs at '
                f'±{BEP_Y}, open side out, straight under the top edge purlins. The cross purlins stop 2 short of them and each end is joined to them '
                f'by a 75 × 75 × 6 edge cleat, {_ECL.get("L", 100)} tall, one M16 in each leg through the lower punched holes' + (f' ({N_ECL} in all)' if N_ECL else '') + '.')
cards = [
    card("Base frame", "Cross purlins and base edge purlins on steel packs" if N_BEP else "Cross purlins on steel packs",
         f'{n("cp")} cross purlins, all C220 × 70 × 20 × 2.5 off your 400 coil and all the same: {sp(CP_L)} long, punched at the same places. '
         f'Webs at x = {CP_XS}. They sit on {n("shim")} steel packs on the slab, one under every top purlin line at every cross purlin'
         + (' (the outer ones under the base edge purlins)' if N_BEP else '') + f', no grout.{bep_card} '
         f'{n("acl")} anchor cleats bolt through the lower punched holes on {ANCH} at y = ±{sp(ANCHOR_Y)}, each held down by an M12 chemical anchor.'),
    card("Crossing cleats", "A bolted angle at every crossing",
         'Your punch puts the holes in the webs only, so each top purlin meets each cross purlin at an angle cleat in the corner, on the outside faces '
         f'of both webs. Leg A bolts to the cross purlin through its upper hole, leg B to the top purlin through its lower hole: M16 × {BOLT_L} galv, '
         f'two washers and a normal nut, done up tight. {N_CLEAT} cleats, 160 long, leg A cut away above {CL_CUT:g} so the strips pass over it. '
         f'The {n("xcf")} at {FIXED} are 75 × 75 × 6 with round holes; the other {n("xcs")} are 125 × 75 × 6 with a slot (see Expansion). '
         'Every bolt is reached from above, so nothing is welded.'),
    card("Strips", "1.2 mm strips under the top purlins",
         f'The deck is {n("strip")} strips of 1.2 galv, {STRIP_N} across, cut from {STRIP_SHEETS} sheets of 1 250 × 3 000 and laid on the cross purlins '
         'after the cleats and before the top purlins. Each strip runs between two cleat lines: it stops 1.5 short of the cleats on one side and runs '
         f'0.5 under the next purlin web on the other, so leg B stands in {AN_GAP} gap and no strip needs a hole. End joints land on the {JOINTS} '
         f'flanges. {n("ss")} low wafer-head screws hold them down. The strips are the underside of the insulation box: they keep the rockwool in and '
         'only carry load where a purlin bears on them over a cross purlin.'),
    card("Purlin frame", "C220 top purlins carry the rails and walls",
         f'{w(N_TOP).capitalize()} top purlins of the same C220 run lengthwise on the strips: {w(n("lp"))} rail purlins, {sp(X1 - X0)} long, with their '
         f'webs right under the rails (y = {RAIL_Y}), {w(n("wp"))} wall purlins under the side walls (±{WALL_Y}) and {w(n("ep"))} edge purlins (±{EDGE_Y}), '
         'turned with the open side out so their web takes the same cleat. The edge flashing covers the open side. The wall and edge purlins are '
         f'{sp(X1 - XT)} long. {n("nog")} noggins on the strips close the ends and carry the front and rear walls, flush with the purlin tops; each end '
         f'is coped past the purlin lips and cleated. The floor is about {RISE} higher than rev G.'),
    card("Insulation", "Soft roll in the Cs, rigid slab between",
         f'The rigid slab won\'t go past the purlin lips, so every C is packed with soft stone-wool roll first ({e(SOFT)}), cut round the nuts and stiffeners. '
         f'Then two 100 layers of 1 200 × 600 slab are cut square to fit between the purlins, joints staggered 600, layer 1 notched round each cleat: '
         f'{e(SLABS)}, which includes 10% for cutting. They fill {2 * SLAB["T"]} of the {PD}, so about {AIR} of still air stays under the pans. '
         'Never proud of the purlin tops, because a proud slab lifts the pans. Check with a straightedge across each pair of purlins, shave any proud '
         'spot, and never pack slabs up.'),
    card("Rails", f"{RAILS.capitalize()} V rails on bolted base plates",
         f'Each V rail is a 50 × 50 × 6 angle, apex up, stitch-welded in the shop to a {BASE_W} × {BASE_T} base plate with a {RUNNER["w"]} × {RUNNER["t"]} runner '
         'welded underneath. The runner sits right over the purlin web, so the wheel load goes straight down it. The square-cut angle stands on its inner toe '
         f'corners, so the rail top is about {Z_V:.0f}: measure the first rail. The plate bolts to the purlin top flange with '
         f'M10 × 40s into steel rivnuts, {BASE_BOLT_Y} off the rail line, 50 from each plate end (the last rear-plate bolt at x = {sp(STOP["x"] - 30)}, clear of the end stop) and never more than 500 apart. A {SPACER} mm spacer on each rivnut '
         f'leaves an {RUNNER["t"]} slot beside the runner for the loose pan edges. The rails break with a {SPLICE} gap at x = {sp(HOT_SPLICE[0])} and a '
         f'square-cut {DOOR_GAP} gap at the door line. Welded end stops sit at x = {sp(STOP["x"])}, their tops at least 10 above the wheel axles.'),
    card("Expansion", f"Fixed at {FIXED}, sliding from {SLIDE0}",
         'The top purlins are hot on top and grow lengthwise, about 22 at the rear at 180 °C. The base frame sits under the insulation and stays cold. '
         f'Every top purlin is held at {FIXED} (the wall and edge purlins start at x = {sp(XT)}, so at C2 only): round holes, nuts tight, both cold and in '
         f'front of the door line. From {SLIDE0} to {LAST_CL} the cleat\'s 125 leg has a {CL_SLIDE["slot_w"]} slot. A short sleeve ({SLEEVE_X["od"]} × 3.2 '
         f'tube, {SLEEVE_X["L"]:g} long) stands in the slot on the purlin web, {SLV_OVER:g} longer than the cleat is thick, with a {HW} OD washer under the '
         'bolt head: the nut goes up tight on the sleeve and the cleat still slides. Cold, the bolt sits '
         f'{BEHIND} from the heel end of the slot and moves away from it as the purlin grows, with {TRAVEL} available. C{CN} has no cleats: the purlins just '
         f'rest on it. The hot base plates slide on their bolts too, and the rear closer moves with the purlins: keep {REAR_FREE} clear behind '
         f'x = {sp(X1)}. The pans are loose. Give the V wheels on one side of each rack about 3 mm of side float: a hot rack grows about 2 mm across a '
         '1 m wheel spacing.'),
    card("Oven walls", "Walls stand in a track on a gasket",
         f'The wall panels stand on 50 × {GASKET} glass-fibre gasket in a {TRACK["t"]:g} galv U track, {TRACK["inside"]} inside. The side tracks are screwed to the '
         f'wall purlins and run {TRK_PAST} past the rear wall, to x = {sp(TRACK["side_x1"])}. The side panels stand loose in them, so the side walls and the '
         f'floor can slide past each other. {MOVE}. The front wall is screwed to its track on the '
         f'x = {sp(NOGX["under front wall"])} noggin: that is the oven\'s fixed point, where the floor hardly moves. The rear track sits loose on the '
         f'x = {sp(NOGX["under rear wall"])} noggin, screwed to the rear panel only. Galv flashings close the side and rear edges, the side ones down over '
         'the edge purlins\' open side. No silicone inside the oven or between the pans and the walls.'),
    card("Trade-off · heat", "About 4 to 6 kW more heat loss",
         'The top purlin webs cross the insulation, which insulating blocks would avoid. The thin webs limit it, but they still leak roughly 4 to 6 kW at '
         '180 °C, on top of about 2 kW through the rockwool. That is under 10% of the 70 kW heater. The cross purlins and the slab under them will run '
         'warm, which is fine for concrete.'),
    card("Wheel loads", "Good to about 1 t per wheel",
         f'The wheel load goes from the rail and its runner straight down the {PT:g} mm web of a rail purlin, through the strip, and into the web of the '
         f'cross purlin under it, which stands on a pack. The continuous {BASE_W} × {BASE_T} base plate spreads it between cross purlins. The thin webs '
         'crippling where they cross is the limit. My rough check allows about 1 t per wheel; the engineer checks it with your real rack loads before you '
         'roll the purlins (hold point 5). Rack wheels need high-temperature bearings or bronze bushes.'),
]
changed = [
    f'<b>One section for the whole frame, rolled on your own machine.</b> Every frame member is C220 × 70 × 20 × 2.5 off the 400 × 2.5 coil: '
    f'{n("cp")} cross purlins' + (f', {w(N_BEP)} base edge purlins' if N_BEP else '') + f', {w(N_TOP)} top purlins and {n("nog")} noggins, about '
    f'{COIL_M} m ({sp(COIL_KG)} kg of coil, a 6 m spare included). The hot-rolled frame of rev G is gone, and with it every weld on the frame. Your punch '
    f'puts the holes in: {HOLE} for M16, in the web only, in pairs {HOLE_IN} in from the top and the bottom ({HOLE_CC} apart). Each cross purlin gets '
    f'hole pairs at y = {HOLES_Y}.',
    '<b>Two layers, a cleat at every crossing.</b> The cross purlins sit on the packs and the top purlins sit on top of them, square across. Because '
    'the holes are in the webs only, each crossing is joined by an angle cleat in the corner, on the outside faces of both webs: leg A to the cross '
    f'purlin\'s upper hole, leg B to the top purlin\'s lower hole. {N_CLEAT} cleats, 160 long, leg A cut away above {CL_CUT:g} so it stops 2 below the '
    f'cross purlin top. M16 × {BOLT_L} galv bolts with normal nuts ({M16N} in all), done up tight. Every bolt is reached from above.',
    f'<b>Fixed at {FIXED}, sliding from {SLIDE0}, and every nut tight.</b> The {n("xcf")} cleats at {FIXED} are 75 × 75 × 6 with round {HOLE} holes: the '
    f'fixed point. From {SLIDE0} to {LAST_CL} the {n("xcs")} cleats are 125 × 75 × 6 with a {CL_SLIDE["slot_w"]} slot in the 125 leg. A sleeve '
    f'({SLEEVE_X["od"]} × 3.2 tube, {SLEEVE_X["L"]:g} long) stands in the slot on the purlin web, {SLV_OVER:g} longer than the cleat is thick, under a '
    f'{HW} OD washer, so the nut goes up tight and the cleat still slides. Cold, the bolt sits {BEHIND} from the heel end of the slot and moves away from '
    f'it as the purlin grows: about 22 at {LAST_CL} at 180 °C, with {TRAVEL} available. Normal nuts done up tight have nothing to work loose against.',
    f'<b>Strips go down before the top purlins.</b> The 1.2 deck is now {n("strip")} strips, {STRIP_W} wide, from {STRIP_SHEETS} sheets of '
    f'1 250 × 3 000, laid on the cross purlins after the cleats. Each runs between two cleat lines, so leg B stands in {AN_GAP} gap and no strip needs '
    f'a hole. Laid last, they would hold the noggins {SHEET_T:g} proud of the purlins; laid first, everything above sits on them. End joints on the '
    f'{JOINTS} flanges (x = {JOINT_X}): 3 000 lengths, the first outer ones 2 500.',
    f'<b>Top edge purlins turned, open side out.</b> Their webs are at ±{EDGE_Y}, facing the bay, so they take the same cleat as the rest, and their '
    f'flange tips finish flush with the platform edge at ±{sp(EDGE)}. The side flashing now comes down {FLASH["down"]:.0f} over the whole open side, '
    'screwed to the top and bottom lips.',
]
if N_BEP:
    changed.append(f'<b>Base edge purlins.</b> {w(N_BEP).capitalize()} C220s run the full {sp(X1 - X0)} down the outer edges under the top edge purlins, '
                   f'webs at ±{BEP_Y}, open side out. The cross purlins are {sp(CP_L)} long and stop 2 short of them; each end is joined by a '
                   f'75 × 75 × 6 edge cleat, {_ECL.get("L", 100)} tall, one M16 through each web at the lower punched holes ({N_ECL} cleats). '
                   'The base frame stays cold, so these are done up tight.')
changed += [
    f'<b>C{CN} has no cleats.</b> It is turned round, flush with the rear end, under the rear closer. The top purlins just rest on it and slide over '
    'it: at the last support they only ever push down. The rear closer rides on the strips over it, not screwed down.',
    f'<b>{n("acl")} anchor cleats.</b> A 75 × 75 × 6 angle, {ANCHOR_CL["L"]} long, bolted through the cross purlin\'s lower hole on {ANCH} at '
    f'y = ±{sp(ANCHOR_Y)}, foot on a slotted pack, one M12 × {ANC_L} chemical anchor each, {EMBED} into the concrete. The cross purlins stay cold, '
    'so they never move: the anchors just stop the frame walking.',
    f'<b>The floor is about {RISE} higher.</b> Pans {Z_PAN:.0f} above the packs (about {Z_PAN + SHIM:.0f} above the slab), rail tops about '
    f'{Z_V:.0f}: measure the first rail and send RDM the figure. The runway or ramp outside goes up by the same.',
    f'<b>About {AIR} of still air under the pans.</b> Two 100 layers fill {2 * SLAB["T"]} of the {PD} between the strips and the purlin tops (add a '
    f'{AIR} layer if you can get it). Notch layer 1 about 25 × 130 round each cleat.',
    f'<b>Smaller changes.</b> Base-plate bolts are {BASE_BOLT_Y} off the rail line, to suit the 70 flange. Noggin cleat screws (F3c) are 12-24 × '
    f'{parts.NS_L} hex with a #5 point. The door-post stiffeners are about {STIFF["L"]:.0f} long. The packs are all 75 × 75, one at every top purlin line on '
    f'every cross purlin: {n("shim")} of them.',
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


def dkey(*alts):
    """The drawing key plans.json uses now (a drawing may have been renamed), or None."""
    return next((k for k in alts if k in D), None)


SHEETS, N_SHEETS = pdf_sheets()
K = dict(frame=dkey("frame", "base"), strips=dkey("strips", "strip", "sheet"), purlins=dkey("purlins", "top"), pans=dkey("pans"),
         section=dkey("section"), wall=dkey("wall"), vrail=dkey("vrail"), door=dkey("door"), fab=dkey("fab"))
for nm, k in K.items():
    if k is None:
        print(f"WARNING plans.json: no '{nm}' drawing, so the page leaves it out")
REV_G_SHEETS = {"notes": ["01"], "frame": ["02"], "sheet": ["03"], "strips": ["03"], "purlins": ["04"], "pans": ["05"], "section": ["06"], "wall": ["06"],
                "vrail": ["07"], "fab": ["08"], "door": ["09"], "conns": ["10", "11"], "lists": ["12", "13"]}
_need = ["notes", "conns", "lists"] + [k for k in K.values() if k]
if not N_SHEETS or any(k not in SHEETS for k in _need):
    print("WARNING make_pdf.py: could not find every drawing in its sheet list, so the page quotes the rev G sheet numbers for those")
    for k in _need:
        SHEETS.setdefault(k, REV_G_SHEETS.get(k, ["–"]))
    N_SHEETS = N_SHEETS or 13


def sheet_ref(k):
    return ("sheet " if len(SHEETS[k]) == 1 else "sheets ") + joined(SHEETS[k])


def fig(nm, cap, wmin, wide=False):
    key = K[nm]
    if key is None:
        return ""
    d = D[key]
    svg = plan(render(d, style_attr=f'style="min-width:{wmin}px" '))
    title = plan(f"<b>{e(d['title'])}</b>")
    cap = nb(f"Sheet {SHEETS[key][0]} · 1:{d['sc']:g}. {cap}")
    return f'<figure{" class=wide" if wide else ""}><div class="fig">{svg}</div><figcaption>{title} {cap}</figcaption></figure>'


def table(head, rows, qcols=(2, 3)):
    if rows and len(head) != len(rows[0]):
        head = list(head[:len(rows[0])]) + [""] * (len(rows[0]) - len(head))
    return plan('<div class="tablewrap"><table><thead><tr>' + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr></thead><tbody>"
                + "".join("<tr>" + "".join(f'<td{" class=q" if i in qcols else ""}>{e(c)}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
                + "</tbody></table></div>")


SET_HEAD = P.get("setting_head") or ["Purlin", "Web at y", "Flange points", "Section", "Length", "x range", "Role"]
draw = f'''<section aria-labelledby="h-set">
  <h2 id="h-set">Construction drawings <span class="ref">Floor only · same sheets as the PDF</span></h2>
  <p class="note">These are the drawings from the {N_SHEETS}-sheet A3 plan set, rev {REV}, which prints to scale. The PDF also has the notes ({sheet_ref("notes")}), the connection schedule ({sheet_ref("conns")}) and the cutting lists and stock order ({sheet_ref("lists")}). On this page those are the joint cards under the 3D model and the tables below. On a phone, scroll each drawing sideways.</p>
  {fig("frame", f"The {n('cp')} cross purlins at {PITCH} centres on their packs" + (", the base edge purlins and their edge cleats" if N_BEP else "") + f", the {n('acl')} anchor cleats and the {N_CLEAT} crossing cleats.", 980)}
  {fig("strips", f"How the {n('strip')} strips of 1.2 galv lay out between the cleat lines: widths, the end joints on {JOINTS} and the screw rows.", 980)}
  {fig("purlins", f"The C220 top purlins and noggins on the strips, the fixed point at {FIXED} and the door-post stiffeners.", 980)}
  {table(SET_HEAD, P["setting"], (1, 4))}
  {fig("pans", f"Loose floor pans and the {RAILS} V rails, with the {SPLICE} gap at x = {sp(HOT_SPLICE[0])} and the square-cut {DOOR_GAP} gap at the door line.", 980)}
  {fig("section", "Cut across the floor on a cross purlin.", 900)}
  <div class="details">
    {fig("wall", "Wall purlin and the turned edge purlin, with the oven wall standing in its base track on the gasket, and the side flashing down over the edge purlin.", 620)}
    {fig("vrail", f"V rail on its runner, base plate and rail purlin. All {RAILS} rails are the same.", 620)}
    {fig("door", f"The rail purlin runs straight through the door line; only the rails and base plates are cut. The cleats at {FIXED}, in front of the line, hold the purlins' fixed point.", 620)}
    {fig("fab", "The crossing cleats (fixed and sliding), the sleeve, the anchor cleat, the noggin cope, the end stop, the base plate, and the runner and rail welds.", 1000, True)}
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
bep_step = (f'Lay the {w(N_BEP)} base edge purlins on their packs down the outer edges, webs at ±{BEP_Y}, open side out. Then stand each '
            'cross purlin on its packs between them, 2 short of their webs, and bolt each end to them with an edge cleat: ') if N_BEP else 'Stand each cross purlin on its packs, '
steps = [
    ('Before you start: hold point 1, then the shop work.',
     'Settle hold point 1 first: the punched holes fix the purlin lines, and the wheel size sets the end stops. Order to hold point 4. Roll and punch on '
     f'your machine: {n("cp")} cross purlins {sp(CP_L)} long, all the same, with hole pairs at y = {HOLES_Y}' + (f'; {w(N_BEP)} base edge purlins {sp(X1 - X0)} long' if N_BEP else '')
     + f'; {w(n("lp"))} rail purlins {sp(X1 - X0)} long and {w(n("wp", "ep"))} wall and edge purlins {sp(X1 - XT)} long, with hole pairs at every crossing '
     f'(A4 and A5 on the cutting list). Cut the {n("xcf")} fixed cleats (75 × 75 × 6) and {n("xcs")} sliding cleats (125 × 75 × 6, slotted), each 160 long '
     f'with leg A cut away above {CL_CUT:g}, the {n("acl")} anchor cleats, and the {n("slv")} sleeves, {SLEEVE_X["L"]:g} long with square ends. Finish the '
     'base plates now, before phase 4: weld the runners, check them straight, then stitch-weld the V rails and the end stops. Make two centring slugs '
     'for the slotted rivnuts.'),
    (PH[0] + '.',
     f'Door line and centreline on the slab, frame {sp(X1 - X0)} × {sp(2 * EDGE)}, diagonals {sp(round(math.hypot(X1 - X0, 2 * EDGE)))} within 5. Mark '
     f'the cross purlin webs at x = {CP_XS}. Take levels at all {PACK_ALL} pack spots: {PACK_SPOTS}, and '
     f'{n("apack")} anchor packs. The {SHIM} pack goes on the highest spot; grind (diamond cup wheel) any spot more than {GRIND} above it. Order the plates '
     f'by thickness from the survey, plus 15 %. {bep_step}C1 to C{CN - 1} open toward the door, C{CN} turned round flush with '
     f'the rear. Tape every web from C1 with one tape, each within ±2 of its mark, and level the tops ±2 over 12 m: at most 3 plates of {PLATES}, '
     f'thickest on top, no grout. Bolt on the {n("acl")} anchor cleats ({ANCH}, at y = ±{sp(ANCHOR_Y)}) and set the anchors: depth stop at '
     f'{DEPTH} + pack below the foot top ({DEPTH + SHIM} on a {SHIM} pack), so each hole is {EMBED} into the concrete.'),
    (PH[1] + '.',
     'Run a string line along each top purlin line. Bolt each cleat\'s leg A to the cross purlin through its upper punched hole: head on the cleat, '
     'washer and nut inside the C from the bay in front. Set every leg B to the string line, its outer face on the purlin\'s web line, then tighten. '
     f'Fixed cleats (A2) at {FIXED}, sliding cleats (A3) from {SLIDE0} to {LAST_CL}, slot along the purlin; none on C{CN}.'),
    (PH[2] + '.',
     f'{n("strip")} strips, {STRIP_N} across, {STRIP_W} wide, each laid between two cleat lines: 1.5 clear of the cleats, 0.5 under the next web line. '
     f'Strips under and between the rail purlins start at x = {sp(X0)}, the outer ones at {sp(XT)}. End joints on the middle of the {JOINTS} flanges '
     f'(x = {JOINT_X}). Screw them to every cross purlin with 10g-16 × 16 wafer heads, at most 300 apart, 12 clear of every purlin footprint, a row 16 '
     'each side of a joint, none under the noggins.'),
    (PH[3] + '.',
     f'Lay each rail purlin on the strips, web on the leg B line (y = {RAIL_Y}), x = {sp(X0)} to {sp(X1)}. At {FIXED} bolt through the round holes, nuts '
     f'tight: that is the fixed point. From {SLIDE0} back, drop a sleeve into each slot, push the bolt through it from the bay side with the {HW} OD '
     'washer under the head, then washer and nut inside the C through its open side (ring spanner between the lips), nuts tight. At 10 to 25 °C '
     f'each sliding bolt sits {BEHIND} from the heel end of its slot. Then the rivnuts: sit each finished base plate on its runner, runner edge on the '
     f'web\'s outer face, with {RUNNER["t"]} mm packers under its outer edge at both ends and in the middle so it sits level, and G-clamp it to the flange. '
     f'Mark through it with a {FIX_HOLE} transfer punch in the round holes and a centring slug in the slots, then pilot 5, drill {FIX_HOLE} and set the M10 '
     'rivnuts. A spare M10 bolt or a plastic cap in each keeps wool out of the thread until the plates go on.'),
    (PH[4] + '.',
     f'Hold point 2 first (RDM). Wall purlins at ±{WALL_Y} and edge purlins at ±{EDGE_Y} (turned, open side out), x = {sp(XT)} to {sp(X1)}, bolted '
     f'like the rail purlins: fixed at C2, sliding from {SLIDE0}. Fit the {n("stf")} door-post stiffeners into their x = {sp(NOGX["under front wall"])} '
     f'noggins on the bench, then cleat in all {n("nog")} noggins on the strips, flush with the purlin tops: the x = {sp(NOGX["front closer"])} row before '
     f'the x = {sp(NOGX["under front wall"])} row, because its screws in the {APRON_L} bays face the door with only {ROOM:.0f} to spare. Cleat screws are '
     f'12-24 × {parts.NS_L} hex #5 (F3c). Each back-to-back pair takes {w(len(NOG_CLEAT["zp"]))} 12-24 × 32 #5 (F3e) through both cleats and the web, '
     'from the wider bay. On outside faces, wafer screws (F3a) go in from outside. The apron front noggin is screwed through the strip into C1 (F3d). '
     f'The rear closer rides on the strips over C{CN}, not screwed down: keep {REAR_FREE} clear behind it.'),
    (PH[5] + '.',
     'Soft roll inside every C first, cut round the nuts and stiffeners, then two 100 layers of slab with staggered joints, layer 1 notched about '
     f'25 × 130 round each cleat. That leaves about {AIR} of still air under the pans. Lay a straightedge across each pair of purlins: never proud. Shave '
     'proud wool with a long insulation knife or a rasp board, and never pack slabs up. Leave the apron empty.'),
    (PH[6] + '.',
     f'Lay the pans loose, x = {sp(PANX0)} to {sp(PANX1)}: each run\'s front piece to a string line at {sp(PANX0)}, door-end piece on top at each {PAN_LAP} '
     f'lap, the notched S5a pieces at the front corners. Lay each base plate over its rivnuts and bolt down: {SPACER} mm spacer flat on every rivnut head, '
     'with every pan edge at least 2 clear of it; a sleeve in every slot, within ±1 of the slot centre at 10 to 25 °C; middle bolt tight; '
     f'high-temperature threadlocker (230 °C or more), about 25 Nm. Set the {SPLICE} gap at x = {sp(HOT_SPLICE[0])} with a spacer and level the rails across it. Rail top '
     f'about {Z_V:.0f}: measure the first rail.'),
    (PH[7] + '.',
     f'Cold rails on the apron, a square-cut {DOOR_GAP} gap at the door line, chequer plate between (x = {sp(CHQ_X[0])} to {sp(CHQ_X[1])}, '
     f'{PANX0 - CHQ_X[1]} short of the pans). Push an empty rack the full length and back on both lanes.'),
    (PH[8] + '.',
     f'Screw the side tracks to the wall purlins, x = 0 to {sp(TRACK["side_x1"])} in two {sp(TRACK["joint"])} lengths a side, and the front tracks to the '
     f'x = {sp(NOGX["under front wall"])} noggin. Lay the gasket and stand the panels: side walls loose in their tracks, front wall screwed (the fixed point), '
     'rear track loose on its noggin. Notch the rear outer insulation round the side-track ends. Fit the side flashings down over the edge purlins, '
     f'screwed to their top and bottom lips, and the rear flashing. Silicone {F8}. First heat-up after hold point 3, in steps: 60, 120, then 180 °C. '
     'No racks until hold point 5.'),
]
build = ('<section aria-labelledby="h-build">\n  <h2 id="h-build">Build order <span class="ref">Phases as in the construction manual PDF, with full steps '
         'and checks</span></h2>\n  <ol class="steps" style="counter-reset:s -1">\n'
         + "\n".join(f"    <li><span><b>{a}</b> {b}</span></li>" for a, b in steps) + "\n  </ol>\n</section>")
sub(r'<section aria-labelledby="h-build">.*?</section>', nb(build))

checks = [
    ('Hold point 1 · before anything is rolled and punched.',
     'Your rack wheel gauge and wheel loads, the wheel OD and groove-root diameter, the rack mass and push speed, and RDM\'s side wall line. The punched '
     f'holes fix the rail purlin webs at y = {RAIL_Y} and the wall purlin webs at ±{WALL_Y}, under the outside face of RDM\'s side walls (|y| '
     f'{sp(WALL["side"][0])} to {sp(WALL["side"][1])}), so settle these before you punch. Get the wheel loads before you roll the purlins: my rough check '
     f'allows about 1 t per wheel. The wheel size sets the end stops: the stop top ({STOP_TOP:.0f}) must stand at least 10 above the wheel axle.'),
    ('Hold point 2 · RDM doors, before phase 5.',
     f'Each door post must be centred {sp(POST[0])} to {sp(POST[1])} out from the oven centreline, so it sits over a stiffener. We need the door weight too, and '
     f'RDM\'s door bottom seal or sill: closed doors leave a gap under the {sp(2 * WALL["front_y"][0])} opening.'),
    ('Hold point 2 · RDM walls, before phase 5.',
     'Did RDM supply their own floor channel? It would replace our track S12. Is it OK to screw the track legs into their panel skins? Check the front and '
     f'rear wall positions: {WALL["side"][1] - WALL["side"][0]} mm panels, front wall at x = {sp(WALL["front"][0])} to {sp(WALL["front"][1])}, rear wall at '
     f'x = {sp(WALL["rear"][0])} to {sp(WALL["rear"][1])}. The front wall is the oven\'s fixed point: can the front panels take about 5 to 8 kN along the oven '
     f'through the {F3F_FRONT} track-leg screws (F3f), or will RDM give the front wall its own restraint? Tell RDM the floor is about {RISE} higher than '
     f'rev G: rail tops about {Z_V:.0f} above the packs.'),
    ('Hold point 3 · RDM, before the first heat-up.',
     'Is the oven rated for 180 °C? RDM\'s drawing says 30–80 °C, so confirm the seals, fans and controls. And its fume exhaust: ask for the bleed rate '
     'and whether it can be throttled. At full flow the 70 kW heater may not reach 180 °C.'),
    ('Hold point 4 · when ordering.',
     f'Gasket rated 550 °C or more. Base-plate threadlocker rated 230 °C or more. M16 × {BOLT_L} galv bolts, grade 4.6 or 8.8, with normal nuts. '
     f'F3c 12-24 × {parts.NS_L} hex with a #5 point. Rockwool slab thickness tolerance −1/+3 (EN 13162 T5) or tighter. Pack plates of {PLATES} by '
     'thickness from the slab survey, plus 15 %.'),
    ('Hold point 5 · engineer, before you roll the purlins and before loading racks.',
     'This is a concept design with rough hand checks, good to about 1 t per wheel. Have it signed off with your real rack loads. The engineer checks: '
     f'the {PT:g} mm webs crippling where each rail purlin crosses a cross purlin (the wheel load goes down one web, through the strip, into the other, '
     f'over its pack); the {n("anc")} anchors; and the fixed point, friction of 0.3 × (dead load + all wheel loads on one rail purlin) against the M16s '
     f'in the {FIXED} cleats, bearing on the {PT:g} webs, plus the apron noggin\'s cleats and its screws into C1. And the end stops, at a design force of '
     'at least 10 kN per stop at axle height.'),
    ('Getting racks to the oven.', f'Rail tops end up about {Z_V:.0f} mm above the slab plus packs: measure the first rail. You\'ll need a runway at the '
     'same height outside, or a short ramp.'),
]
conf = ('<section aria-labelledby="h-confirm">\n  <h2 id="h-confirm">Confirm before you build <span class="ref">Hold points stop the job until answered</span></h2>\n'
        '  <ul class="checks">\n' + "\n".join(f"    <li><span><b>{a}</b> {b}</span></li>" for a, b in checks) + "\n  </ul>\n</section>")
sub(r'<section aria-labelledby="h-confirm">.*?</section>', nb(conf))

# ------------------------------------------------------------------ image prompts
P1 = (f'Isometric technical cutaway illustration of an insulated steel floor platform for a large industrial box oven, {(X1 - X0) / 1000:g} m long and '
      f'{2 * EDGE / 1000:g} m wide, on a concrete factory floor. The layers are revealed in steps from the far end toward the near end: first '
      f'{n("cp")} galvanised C-section cross purlins every {PITCH} mm on small steel packs' + (', between two C-section edge members' if N_BEP else '')
      + f'; then thin galvanised steel strips laid across them; then {w(N_TOP)} galvanised C-section purlins running lengthwise on top, joined to the '
      'cross purlins at every crossing by small bolted angle cleats, with short C-section noggins across the ends; then dense yellow rock-wool slab '
      f'insulation 200 mm thick filling between the purlins; then loose galvanised steel floor pans. {RAILS.capitalize()} red steel V rails, angles set '
      f'apex up on flat base plates, run the full length on {RAILS} of the purlins, stop at the door line, and carry on as short separate rails across a '
      'steel chequer-plate apron outside the open double doors. Semi-transparent outline of the oven\'s insulated wall panels standing on the side purlins. '
      'Clean engineering-manual illustration style, white background, crisp dark linework, flat muted colours, soft shadows, no text, no labels.')
P2 = (f'Photorealistic render of a large galvanised-steel powder-coating box oven inside a clean industrial workshop, raised about {round(Z_PAN + SHIM, -1):.0f} mm '
      'off the concrete floor on a steel platform, with thick insulated walls clad in galvanised sheet. The front double doors are open, showing a smooth '
      f'galvanised floor inside with {RAILS} red steel V rails running from the back of the oven to the door line and on across a short chequer-plate apron. '
      'A heavy wheeled cantilever rack loaded with long powder-coated products is rolling out on the rails. The platform edge is a neat folded galvanised '
      'flashing over C-section steel purlins. Overhead LED high-bay lighting, wide-angle eye-level shot, realistic materials, sharp detail.')
sub(r'<pre id="p1">.*?</pre>', f'<pre id="p1">{e(P1)}</pre>')
sub(r'<pre id="p2">.*?</pre>', f'<pre id="p2">{e(P2)}</pre>')

# ------------------------------------------------------------------ 3D section, styles, scripts
sec3d = open(os.path.join(ROOT, "viewer", "section-3d.html")).read().strip()
sec3d = sec3d.replace("beams, channels, cleats, every bolt with its washers and nut, every screw,",
                      "purlins, cleats and strips, every bolt with its washers and nut, every sleeve, screw,")   # rev G wording in the viewer source
sub(r'<section aria-labelledby="h-3d">.*?</section>', sec3d)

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

# Text that rev H replaced (rev G's hot-rolled frame, studs, lock nuts and full sheets), plus older regressions. Each pattern is
# written so the current wording can't trip it: "no grout" / "too thin to grout", "2 × 45°" (rail-head chamfer), "the 45° groove",
# "not screwed to C21", "chemical anchor stud" (F2) and "lock nuts" only after "no".
STALE = [
    # rev G parts and words that rev H replaced
    (r"\bI-beams?\b|\b125 [×x] 125\b|\bbeams? out to out\b|(?i:\bbeam (?:packs?|flanges?|webs?|tops?)\b)", "C220 cross purlins on packs"),
    (r"\bPFCs?\b|(?i:\bhot-rolled (?:125 )?channels?\b)", "C220 cross purlins"),
    (r"\bC200(?:19|24)?\b|\bC2001\d\b|\bC2002\d\b", "C220 × 70 × 20 × 2.5 off the 400 coil"),
    (r"(?i)(?<!no )\block nuts?\b|\ball-metal lock|\bnyl?ocks?\b", "M16 with normal nuts, done up tight"),
    (r"(?i)\bpurlin studs?\b|\bstuds? (?:are |is )?welded\b|\bwelded studs?\b|\bstud set screws?\b|\bstud lines?\b|\bjoint studs?\b",
     "crossing cleats bolted through the punched holes"),
    (r"(?i)\banchor tabs?\b|\btabs? butt welded\b", f"{n('acl')} anchor cleats bolted to the cross purlins"),
    (r"(?i)\bquarter turn\b|\bsnugged\b|\bsnug,? then\b", "every nut tight; sliding bolts on a sleeve"),
    (r"(?i)\blap stitch|\bfiller strips?\b|\bsheet holes?\b|\bstep drill\b|\bdrilled \d+ where each stud", "1.2 strips between the cleat lines, no holes"),
    (r"\b1 ?250 / 1 ?115\b", "strips between the cleat lines"),
    (r"\bM10 [×x] 30\b", "no edge-purlin bolts: the edge purlins are cleated like the rest"),
    (r"(?i)rail tops? (?:about )?38\d\b|\b385 to 387\b|\b(?:floor|pans?)\b[^.;]{0,30}\b332\b", f"pans {Z_PAN:.0f}, rail top about {Z_V:.0f}"),
    (r"\b16 [×x] 46\b|(?i:\bround 16 holes?\b)", f"round {HOLE} holes at {FIXED}, a {CL_SLIDE['slot_w']} slot from {SLIDE0}"),
    (r"(?i)\b(?:Changed in|Rev) rev G\b|\bRev G ·|\brev G as it stands\b", f"rev {REV}"),
    # older regressions that must stay out
    (r"(?i)(?<!no )(?<!to )\bgrout", "steel packs, no grout"),
    (r"\bM10 [×x] 35\b", "M10 × 40 base-plate bolts"),
    (r"\b4 ?mm (?:spacer|slot)|[×x] 4 spacer", "a 6 mm spacer and an 8 slot beside the runner"),
    (r"(?<![×x] )\b45 ?°(?!C| groove)|\b45 deg\b|(?i:angled (?:gap|cut))", "a square door joint (2 × 45° is the rail-head chamfer only)"),
    (r"(?i)joint at (?:x = )?6 ?012|6 ?012 joint|butt joint of plate", "a 12 gap at x = 6 000"),
    (r"(?i)seal the pan upstands?|silicone (?:the |to the )?(?:pans?|upstands?|walls?)\b|walls with (?:high-temp )?silicone", "no silicone at the walls"),
    (r"(?i)C200 stiffener", "angle stiffeners fitted on the bench in phase 5"),
    (r"(?i)(?<!not )(?<!n't )screwed (?:down )?to C21|rows x = [−-]700 and 11 ?300|front apron row and rear closer", "the rear closer riding free"),
    (r"(?i)pans\),? m(?:2|²)\b", "pans ordered as whole sheets"),
    (r"\b[Rr]ev [EF]\b|\bREV [EF]\b|\b2 ?675 parts", f"rev {REV} and its part count"),
    (num(r"382(?:\.6)?") + r"|\b35\.4 above", f"rail top about {Z_V:.0f}: measure the first rail"),
    (r"\b0 ?(?:to|–|-) ?3 (?:mm )?below\b", "rockwool never proud of the purlin tops"),
    (num(r"[−-]1[34]0"), f"pans start at x = {sp(PAN_X[0][0])}"),
    (r"(?i)\bside (?:wall )?(?:tracks?|gaskets?)\b(?![^.;]*\bpast\b)[^.;(]{0,60}?" + num(r"11 ?100") + r"|\b2 [×x] 11 ?100\b",
     f"side tracks to x = {sp(TRACK['side_x1'])}, in two {sp(TRACK['joint'])} lengths"),
    (r"\b12-24 [×x] 2[02](?![\d\-–])|#4 point", f"F3c 12-24 × {parts.NS_L} hex, #5 point"),
    (r"(?i)\bfloor moves (?:about )?2[01]\b|\bmoves about 2[01] at the rear", "oven and floor move 10 to 20 relative to each other at the rear wall"),
    (num(r"2 ?340") + "|" + num("557") + "|" + num("856") + r"|\b620 (?:wide|\+ 80)\b|\b218 tongue\b|\btongue[^.;]{0,20}\b218\b",
     f"pans: rear piece {sp(PAN_X[-1][1] - PAN_X[-1][0])}, S3/S4 {PAN_MID}, outer {PAN_OUTW} + {PAN_UP}, {TONGUE} tongue"),
    (r"\b600 ±3\b|\b110 deep\b", f"anchor depth stop {DEPTH} + pack, below the foot top"),
    (r"(?i)\bcan(?:'|’)?t lift\b|\bcannot lift\b", "sliding bolts tight on a sleeve"),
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
