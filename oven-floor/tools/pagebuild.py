"""Rebuild oven-floor-platform.html in place from plans.json, the parts model and the viewer sources.
Safe to run again: every generated block is replaced, never appended.
Usage (from oven-floor/):  python3 plans.py . && python3 tools/pagebuild.py
  DRAFT=1   adds the draft banner under the header.
  STRICT=1  also fails when plans.json still carries out-of-date text or stale tables (normally that is only reported: plans.py owns it).
Every number and count in the page text comes from geom.py and parts.py (build(), schedules(), holds(), site_rules(), PHASES), never typed
here. Hold points are found by their 'when' text, never by number; each site rule is printed in its phase's build step.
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
HOLDS = parts.holds(DB)                     # (number, when, text): one wording for the plans, the manual and this page
RULES = parts.site_rules()                  # (phase, text): each one goes in its phase's build step, word for word
CNT = {T["key"]: T["count"] for T in DB.types}
MK = {T["key"]: T["mk"] for T in DB.types}
PHASE_OF = {T["key"]: T["ph"] for T in DB.types}
NOTE = {T["key"]: T["note"] for T in DB.types}
F = os.path.join(ROOT, "oven-floor-platform.html")
t = open(F).read()
FROM_PLANS = []          # every block copied from plans.json (drawings, tables, notes); checked on its own at the end


def n(*keys):
    return sum(CNT.get(k, 0) for k in keys)


def of(key):
    """Every part of one type, as parts.build() places it."""
    return [p for p in DB.parts if DB.types[int(p["t"])]["key"] == key]


FIXD = {r[0]: r for r in S["FIX"]}


def fx(mark):
    return FIXD[mark][2]


def fdesc(mark):
    """The fixings list's name, short: '12-24 x 25 hex self-drilling screw, #5 point' -> '12-24 × 25 hex, #5 point'."""
    return FIXD[mark][1].replace(" self-drilling screw", "").replace(" x ", " × ")


def fsize(mark):
    """Just the size: '12-24 × 25', 'M10 × 40'."""
    return re.match(r"[\w-]+ x \d+", FIXD[mark][1]).group(0).replace(" x ", " × ")


def found(pat, s, g=0):
    """A phrase the model text carries (so the page says it the same way and never retypes its numbers)."""
    m = re.search(pat, s)
    assert m, f"model text changed: no {pat!r} in {s[:90]!r}"
    return m.group(g)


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


def an(v):
    """'an' before a number said with a vowel sound (8, 11, 18, 80 …), else 'a'."""
    s = f"{v:g}"
    return "an" if s[0] == "8" or re.match(r"1[18](?:\D|$)|1[18]\d\d(?:\D|$)", s) else "a"


NBSP = "\u00a0"


def nb(s, times=True):
    """Keep numbers in one piece on a phone with no-break spaces: '1 250', '180 °C', 'x = 6 000' and, in running text, '50 × 50'.
    Only for this script's own text, never the drawings (it would break their viewBox). times=False for narrow cells."""
    s = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", NBSP, s)
    s = re.sub(r"(?<=\d) (?=(?:°C|mm|m²|m|kW|Nm|t|OD)\b)", NBSP, s)
    s = re.sub(r"\b([xy]) = ", rf"\1{NBSP}={NBSP}", s)
    s = re.sub(r"(?<=\d) (?=%)", NBSP, s)
    if times:
        s = re.sub(r"(?<=\w) × (?=[\d±])", f"{NBSP}×{NBSP}", s)
        s = re.sub(rf"(?<![\w-])(\d+g?-\d+{NBSP}×{NBSP}\d+)", r'<span class="nw">\1</span>', s)   # screw sizes: 12-24 × 25 in one piece
    return s


def plan(s):
    """A block copied from plans.json: used as it is, and checked for stale text on its own at the end."""
    FROM_PLANS.append(s)
    return s


def joined(xs):
    xs = list(xs)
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
SEC = f"C{PD} × {PB} × {PL} × {PT:g}"                                   # C220 × 70 × 20 × 2.5, the one section
GIRTH = PD + 2 * PB + 2 * PL                                             # rolled from the 400 coil
BOLT = f"M{2 * M16['r']:g}"                                              # M16
GRADE = found(r"grade [\d.]+ or [\d.]+", FIXD["F1"][1])                  # grade 4.6 or 8.8
M16N = fx("F1")                                                          # every M16 × 35
NOGX = {nm: xw for (xw, fd, i0, i1, nm) in NOG}                          # noggin rows by name
RAILS = w(len(VR))                                                       # 'four'
RAIL_Y = " and ".join(f"±{sp(y)}" for y in sorted({abs(v) for v in VR}))  # ±200 and ±1 200
GAUGE = sorted(VR)[1] - sorted(VR)[0]                                    # 1 000 between the two rails of a rack
ROLE_L = {r: sp(max(l[3] - l[2] for l in LONG if l[4] == r)) for r in ("rail", "wall", "edge")}   # 12 000, 11 500, 11 500
ROLE_X = {r: next(l[2] for l in LONG if l[4] == r) for r in ("rail", "wall", "edge")}             # where each kind starts
WALL_Y = sp(max(abs(l[0]) for l in LONG if l[4] == "wall"))             # 1 950
EDGE_Y = sp(max(abs(l[0]) for l in LONG if l[4] == "edge"))             # 2 105, the top edge purlins
PITCH = CPX[3] - CPX[2]                                                  # 600
CN = len(CPX)                                                            # C21
CP_L = round(2 * CP_HALF)                                                # cross purlin length
CPS = lambda ks: joined([f"C{k + 1}" for k in ks])                       # noqa: E731
FIXED = CPS(list(FIXED_CPS))                                             # 'C1 and C2'
SLIDE0 = f"C{max(FIXED_CPS) + 2}"                                        # C3, the first sliding cleat
LAST_CL = f"C{max(CLEATED_CPS) + 1}"                                     # C20, the last cleated cross purlin
CP_XS = f"{sp(CPX[0])}, {sp(CPX[1])}, then {sp(CPX[2])} to {sp(CPX[-2])} at {PITCH}, and {sp(CPX[-1])}"
JOINTS = CPS(STRIP_JOINT_CPS)                                            # C6, C11 and C16
JOINT_X = joined([sp(CPX[k] + CP_DIR[k] * PB / 2) for k in STRIP_JOINT_CPS])   # 2 300, 5 300 and 8 300: the middle of each flange
LN = lambda li: f"L{li + 1}"                                             # noqa: E731
# crossing cleats: where the fixed ones are, from the parts the model places
_fix = {}
for p in of("xcf"):
    _fix.setdefault(p["meta"]["k"], []).append(p["meta"]["li"])
FIXED_AT = joined([f"C{k + 1} under {LN(min(v))}–{LN(max(v))}" for k, v in sorted(_fix.items())])     # C1 under L3–L6 and C2 under L2–L7
WALL_LI = [i for i, l in enumerate(LONG) if l[4] == "wall"]
FIX_WALL = CPS(sorted(k for k, v in _fix.items() if set(v) & set(WALL_LI)))   # the wall purlins' fixed crossing: C2
N_TOP = n("lp", "wp", "ep")                                              # 8 top purlins
N_CLEAT = n("xcf", "xcs")                                                # 118 crossing cleats
PER_LEG = n("cb") // N_CLEAT                                             # one bolt through each leg
WASHERS = int(found(r"(\d+) washers", DB.types[DB.tix["cb"]]["n"], 1))   # two washers on each cleat bolt
CL_FIX_SIZE = f"{CL_FIX['b']} × {CL['a']} × {CL['t']}"                   # 75 × 75 × 6
CL_SLIDE_SIZE = f"{CL_SLIDE['b']} × {CL['a']} × {CL['t']}"               # 125 × 75 × 6
CL_CUT = CL["a_top"] - CL["z0"]                                          # leg A cut away above 73
TRAVEL = CL_SLIDE["c1"] - CL_SLIDE["cold"]                               # free toward the rear, past the cold bolt position
BEHIND = CL_SLIDE["cold"] - CL_SLIDE["c0"]                               # from the heel end of the slot, cold
SLOT = f"{CL_SLIDE['c0']} to {CL_SLIDE['c1']}"                           # bolt centres along the slot, from the heel
HW = round(2 * M16["hw_r"])                                              # 50 OD washer under the sliding bolt heads
SLV = f"{SLEEVE_X['od']:g} × {(SLEEVE_X['od'] - SLEEVE_X['id']) / 2:g}"  # 26.9 × 3.2 tube
SLV_OVER = SLEEVE_X["L"] - CL["t"]                                       # how much longer the sleeve is than the cleat is thick
FEELER = found(r"a ([\d.]+) feeler must pass between the cleat and the \d+ OD washer", NOTE["slv"], 1)   # the sliding check
HEADS = found(r"the heads overhang the strip edges", NOTE["pb"])         # why the top purlin bolts go in after the strips
NO_CLAMP = found(r"no bolts and no clamps until the strips are down", NOTE["lp"])   # phase 3: each top purlin just sits against leg B
PULL = found(r"then bolted, the bolt pulling the web onto leg B", NOTE["lp"])     # phase 4: the bolt pulls the web onto leg B
N_FXS = n("fxs")                                                         # fixed-crossing screws, flange to flange
FXS_PER = N_FXS // n("xcf")                                              # two at each fixed crossing
# base edge purlins and their full-height edge brackets
N_BEP = n("bep")                                                         # 2 base edge purlins
BEP_Y = sp(abs(BEP[0][0]))                                               # their webs, ±2 105
BEP_GAP = abs(BEP[0][0]) - CP_HALF                                       # the cross purlins stop 2 short of them
N_ECL = n("ecl")                                                         # 42 edge brackets
ECL_SIZE = f"{EDGE_CL['a']} × {EDGE_CL['a']} × {EDGE_CL['t']}"           # 75 × 75 × 6
ECL_BOLTS = len(EDGE_CL["zh"])                                           # 2 bolts each leg
# punched holes in the cross purlins: the cleat bolts (leg A) and the edge bracket bolts, as placed
HOLES_Y = joined([f"±{sp(y)}" for y in sorted({abs(round(p["c"][0][2], 1)) for p in of("cb")} |
                                               {abs(round(p["c"][0][2], 1)) for p in of("ecb") if "cp" in p["through"]})])
# edge purlins screwed down
EPS_PITCH = parts.EPS_X[1] - parts.EPS_X[0]                              # every 600
EPS_PER = n("eps") // n("ep")                                            # 20 a side
# strips
ROWS = parts.strip_rows()
STRIP_W = joined([f"{v:g}" for v in sorted({round(b - a, 1) for a, b, _ in ROWS}, reverse=True)])   # 920, 606, 384 and 145
STRIP_N = len(ROWS)                                                      # 7 bays across
STRIP_SHEETS = S["strip_sheets"]
SHEET_SIZE = f"{sp(STRIP_SHEET[0])} × {sp(STRIP_SHEET[1])}"              # 1 250 × 3 000
_slen = sorted({p["meta"]["L"] for p in of("strip")})
STRIP_LEN = f"{sp(max(_slen))} long" + (f", the front ones {sp(min(_slen))}" if len(_slen) > 1 else "")
CLEAT_EDGE = CL["t"] + STRIP_GAP                                         # a strip edge 8 from a web with cleats
STRIP_ON = next(f"C{k + 1}" for k in range(CN) if min(CPX[k], CPX[k] + CP_DIR[k] * PB) <= STRIP_X0 <= max(CPX[k], CPX[k] + CP_DIR[k] * PB))
_ssc = sorted({int(re.search(r"C(\d+)", p["l"]).group(1)) for p in of("ss")})
SS_CS = f"C{_ssc[0]} to C{_ssc[-1]}"                                     # the strip screws go into C2 to C20
PRESS_X = joined([sp(x) for x in NOG_PRESS])                             # the flush noggins at x = 0 and 11 100 press the strip down
# noggins
NOG_XS = joined([sp(r[0]) for r in NOG])                                 # −700, −450, −200, 0, 11 100 and 11 300
_g = next(parts.nog_pieces())
NOG_SHORT = (_g["fb"] - _g["fa"]) - (_g["yb"] - _g["ya"])                # web to web less 6
ROOM = NOGX["under front wall"] - (NOGX["front closer"] + T_STD + NOG_CLEAT["t"])   # 194 from the x = −200 cleats to the x = 0 web
_APRON = next(r for r in NOG if r[4] == "apron front")
APRON_L = f"L{_APRON[2] + 1}–L{_APRON[3] + 1}"                           # L3–L6: the bays where the x = −200 noggin-leg screws face the door
# insulation: soft roll in the Cs, then two layers of slab that fill right up to the pans (the pans lie on the wool)
INS = {r[0]: r for r in S["INSUL"]}
SOFT = str(INS["N2"][2]).replace("m2", "m²")
LAYERS = sum(1 for k in CNT if re.fullmatch(r"wool\d", k))               # in two layers
INS_T = round(Z_W1 - Z_W0)                                               # the wool's depth: from the strips right up to the purlin tops
assert Z_W1 == Z_P and SLAB["T"] + SLAB2["T"] >= Z_W1 - Z_W0, "the two slab layers no longer fill up to the pans"
assert (SLAB["L"], SLAB["W"]) == (SLAB2["L"], SLAB2["W"]), "the page calls both layers the same size of slab"
SLABS1, SLABS2 = S["slabs1"], S["slabs2"]                                # slabs a layer, from the lane-by-lane cutting plan
TRIMS = found(r"(\d+ or \d+ slabs) for end trims", INS["N1"][3], 1)      # what the counts allow for end trims
STAGGER = found(r"Joints staggered (\d+) from layer 1", NOTE["wool2"], 1)
PROUD = found(r"it starts (about \d+ proud)", NOTE["wool2"], 1)          # layer 2 before it is rasped
RASP = found(r"rasp it flush with a board run along the purlins", NOTE["wool2"])
RASP_OK = found(r"\((0 to \d+ below is fine, never proud)\)", NOTE["wool2"], 1)
NO_L2 = found(r"No \d+ slabs\? [^.]*\.", NOTE["wool2"])                  # what to lay if there are no layer 2 slabs
OUTER_T = int(found(r"(\d+) mm", DB.types[DB.tix["outer"]]["n"], 1))     # 200 of outer insulation on the walls and roof (yours, later)
# levels and the rise since the last drawings
RISE = round(Z_PAN - parts.REV_G_PAN)                                    # about 111
FL_BELOW = FLASH["down"] - Z_P                                           # flashings run to 2 below the base frame
# packs, as placed: under a crossing, centred where the two webs cross; under the base edge purlins, flush with the edge
_pk = [(p["l"].startswith("Pack under the base edge"), abs(round((p["b"][0][2] + p["b"][0][3]) / 2, 1))) for p in of("shim")]
PK_BE = sorted({y for e_, y in _pk if e_})                               # 2 137.5, flush with the platform edge
PACK_CROSS = found(r"centred on the point where the two webs cross: chalk both web lines on the slab", NOTE["shim"])
PACK_SET = found(r"set the pack on the cross, half of it showing past the cross purlin web", NOTE["shim"])
PACK_BE = found(r"centred on the cross purlin's web line and flush with the platform edge", NOTE["shim"])   # the base edge purlin packs
PACK_SPOTS = (f'{sum(1 for e_, _ in _pk if not e_)} under the cross purlins, each {PACK_CROSS.replace(": chalk", " (chalk")}), and '
              f'{sum(1 for e_, _ in _pk if e_)} under the base edge purlins at {joined([f"±{sp(y)}" for y in PK_BE])}, {PACK_BE}')
PLATES = joined([f"{v:g}" for v in PACK_PLATES])                         # 1.2, 2.5 and 3
F7 = FIXD["F7"][3]
PLUS = found(r"plus (\d+ ?%)", F7, 1)                                    # order the plates plus 15 %
GLUE = found(r"a dab of construction adhesive holds each pack while you level", parts.CONNS[0]["check"])
# the datum rule, as the model's cross purlin card gives it: a 6 pack at the datum spot, thinner above it, thicker below, else grind or ask
DATUM = found(rf"pick a datum spot for a {SHIM:g} pack: [^.]*?any lower, stop and ask\.", parts.CONNS[0]["check"])
DATUM = DATUM[0].upper() + DATUM[1:]
DIAG = sp(round(math.hypot(X1 - X0, 2 * BEP_W)))                         # the diagonals hold point 'square' gives: base edge purlin web corners
# expansion: the top purlins grow rearward from the fixed cleats, as the model's sliding-crossing card says it
CONN = {c["id"]: c for c in parts.CONNS}
GROW = found(r"about \d+ at C\d+ at \d+ °C", CONN["slide"]["check"])    # 'about 22 at C20 at 180 °C'
HOT_C = int(found(r"at (\d+) °C$", GROW, 1))                             # the running temperature
COLD_LO = int(found(r"At (\d+) to \d+ °C", CONN["slide"]["check"], 1))  # the coldest the sliding bolts are set at
RACK_GROW = round(ALPHA * (HOT_C - COLD_LO) * GAUGE)                     # a hot rack grows about 2 across its wheels (ALPHA from geom)
FLOAT = RACK_GROW + 1                                                    # so give the wheels on one side about 3 of side float
GROW_END = round(parts.GROW_END)                                         # the purlin ends, rear closer and rear flashing move out this much
RDM_T = found(r"RDM's drawing says ([\d–-]+) °C", next(h[2] for h in HOLDS if "heat-up" in h[1]), 1)   # what RDM's drawing rates the oven for
LEVEL_TXT = found(rf"Level the cross purlin tops to (±{LEVEL_TOL} over \d+ m)", CONN["cross"]["check"], 1)   # geom's LEVEL_TOL, as the model says it
SS_PITCH = found(r"at most \d+ apart across each strip \(\d+ on C\d+\)", NOTE["ss"])     # 300, and closer on C2
SS_C2 = found(r"at most \d+ apart across each strip on every cross purlin \(\d+ on C\d+, where the strips also hold C\d+ back as the floor heats up\)",
              CONN["strip"]["check"])
SS_JOINT = found(r"one row \d+ each side of a joint", CONN["strip"]["check"])
SLIDE_DO = found(r"Drop the sleeve into the slot at the hole, then the bolt through it from the bay side, and do the nut up tight on the sleeve",
                 CONN["slide"]["access"])                                # setting a sliding bolt, phase 4
PLUG = found(r"Clean any coating runs off leg B within \d+ of the slot: a [\d.]+ plug must pass the whole slot", CONN["slide"]["check"])
BTB_HOLD = found(r"hold both cleats tight to the web \(a helper pushes the far one with a block\)", CONN["nog-btb"]["check"])
# bearing stiffeners at the front end: in C1 under each rail purlin web (phase 2), in each rail purlin's end over C1's web (phase 3)
N_BSC, N_BSL = n("bsc"), n("bsl")
BSC_PER, BSL_PER = n("bscs") // N_BSC, n("bsls") // N_BSL                # screws per stiffener
BEAR_L = round(BEAR["L"])                                                # about 214: each is cut to the measured clear height
BEAR_SIZE = found(r"\d+ × \d+, \d+ mm folded", DB.types[DB.tix["bsc"]]["n"])   # 25 × 25 × 3 angle
BSC_Z = joined([f"{z:g}" for z in BEAR["zc"]])                           # screw heights in C1, from its underside
BSL_Z = joined([f"{z - Z_S:g}" for z in BEAR["zs"]])                     # screw heights in a rail purlin, from its underside
SNIPE = found(r"heel sniped \d+ × \d+ both ends", NOTE["bsc"])
BSC_SET = found(r"the standing leg in line with the cleat's leg B face \(the rail purlin web line\), the flat leg on C1's web, running away from the cleat",
                NOTE["bsc"])
BSC_IN = found(r"turned upright inside the C through its open side and tapped tight", NOTE["bsc"])
BSC_SCREWS = found(r"from behind C1 \(the C1 to C2 bay\) through C1's web", NOTE["bscs"])
BSL_AT = found(r"the standing leg's back face \d+ from the purlin's front end", NOTE["bsl"])
BSL_IN = found(r"slid in from the front end on the bench and tapped tight", NOTE["bsl"])
BSL_SCREWS = found(r"from outside through the rail purlin web into the stiffener's flat leg, \d+ behind C1's web", NOTE["bsls"])
BSL_ABOVE = found(r"above the fixed cleat", NOTE["bsl"])                 # where the rail purlin stiffener screws go
PB_NUT_W = found(r"(\d+) OD washer and nut inside the C", NOTE["pb"], 1)   # the small washer under each nut: 34 OD
BEAR_WHY = found(r"The rail purlins end \d+ past C1's web, so a wheel on the apron end loads the purlin web right beside its cut end, where a [\d.]+ web "
                 r"can fold\.", CONN["bearing"]["check"])
BEAR_HOW = found(r"One stiffener stands inside the end of each rail purlin, right over C1's web, and one inside C1, right under each rail purlin web: "
                 r"the wheel load goes down steel on steel\.", CONN["bearing"]["check"])
# rails, end stops, pans, chequer plate
VR_SEC = found(r"\d+ × \d+ × \d+ angle", DB.types[DB.tix["vr"]]["n"])    # 50 × 50 × 6 angle
M10 = fsize("F5")                                                        # M10 × 40
RIVNUT = found(r"M\d+ steel rivnut", FIXD["F5"][1])                      # M10 steel rivnut
THREADLOCK = found(r"high-temperature threadlocker \(\d+ C or more\), about \d+ Nm", FIXD["F5"][3]).replace(" C ", " °C ")
SLOT_CENTRE = found(r"within ±[\d.]+ of its slot centre", DB.types[DB.tix["rns"]]["note"]).replace("its", "the")
COLD_T = found(r"At (\d+ to \d+ °C)", DB.types[DB.tix["cslot"]]["note"], 1)   # 10 to 25 °C: where the bolts are set
DOOR_GAP = HOT0 - COLD1                                                  # 15
XR_XS = joined([sp(x) for x in XR_X])                                    # the four cross rails
# the apron: its rails bolted tight, chequer plate between them; corner covers a step down beside it, threshold covers level with it
APRON_RUN = -X0                                                          # the rail purlins run this far in front of the door line
DOOR_RAILS = "The oven's " + found(r"The oven's rails start at x = \d+; the apron rails end at x = [−-]\d+\.", CONN["door"]["check"].replace("Both lane rails: the oven's start", "The oven's rails start"))[11:]
APRON_GROWS = found(r"the apron hardly grows", NOTE["bpc"])
TC_DESC = found(r"\d+ mm chequer plate \d+ × \d+$", DB.types[DB.tix["tcv"]]["n"])   # 6 mm chequer plate 190 × 454, as the cutting list gives it
TC_PLATE = found(r"\d+ mm chequer plate", TC_DESC)                       # 6 mm chequer plate
TCS_CLOSER, TCS_WALL = len(TCOVER["sy"]), len(TCOVER["sa"])              # screws into the front closer's top flange, into the wall purlin's
TC_LEVEL = "3 above the apron plates"
TC_CLEAR = found(r"[\d.]+ clear of the front track", NOTE["tcv"])
TCS_PER = n("tcs") // n("tcv")                                           # screws per threshold cover
TCS_WHERE = found(r"\d+ per cover into the front closer's top flange, \d+ into the wall purlin's", NOTE["tcs"])
assert [int(v) for v in re.findall(r"\d+", TCS_WHERE)] == [TCS_CLOSER, TCS_WALL] and TCS_CLOSER + TCS_WALL == TCS_PER, \
    "the threshold cover screw note no longer matches the screws placed"
CPC_DESC = f"two layers of 3 mm sheet, {CORNER['x1'] - CORNER['x0']:g} × {CORNER['y1'] - CORNER['y0']:g}"
CPC_ON = found(r"Lies on C1's top flange, the base edge purlin's top flange \(clear of the apron flashing\) and a ledge on the front closer",
               NOTE["cpc"])
CPC_STEP = found(r"a step down from the apron", CONN["covers"]["check"])
LEDGE_FIRST = found(r"The ledge first, square and level with the cross purlin tops", CONN["covers"]["access"])
CPL_AT = found(r"Screwed to the outside face of the front closer(?=, its flat leg level with the cross purlin tops)", NOTE["cpl"])
CPL_SIZE = found(r"\d+ × \d+, \d+ mm folded", DB.types[DB.tix["cpl"]]["n"])   # 50 × 50 × 3 angle
CPCS_PER, CPLS_PER = n("cpcs") // n("cpc"), n("cpls") // n("cpl")        # screws per corner cover and per ledge
CPCS_WHERE = found(r"Two into C1's top flange, two into the base edge purlin's top flange, two into the ledge", NOTE["cpcs"])
CPLS_WHERE = found(r"Three through the ledge into the front closer web", NOTE["cpls"])
assert sum(WORDS.index(v.lower()) for v in re.findall(r"\b(?:[Tt]wo|[Tt]hree|[Ff]our)\b", CPCS_WHERE)) == CPCS_PER, "corner cover screw note changed"
assert WORDS.index(CPLS_WHERE.split()[0].lower()) == CPLS_PER, "corner cover ledge screw note changed"
# wall base
TRK_PAST = TRACK["side_x1"] - WALL["rear"][1]                            # side tracks run 50 past the rear wall
TRK_N = round(TRACK["side_x1"] / TRACK["joint"])                         # two lengths a side
GSK_W = WALL["side"][1] - WALL["side"][0]                                # 50 gasket under the 50 panels
MOVE = found(r"At the rear wall the oven and the floor move [^.]*\.", next(c for c in parts.CONNS if c["id"] == "rear-wall")["check"])
F8 = FIXD["F8"][3][0].lower() + FIXD["F8"][3][1:]                        # where silicone goes, and where it never goes
# the front wall beside the doors: a 2.5 track whose legs bear on the panel, 1.3 higher than the side walls
TRKF_T = TRACK_F["t"]
FRONT_UP = Z_WALL_F - Z_WALL                                             # 1.3
FW_DRAG = found(r"The side and rear walls drag on their gaskets as the floor grows and shrinks, up to about \d+ kN along the oven, both ways every "
                r"heat cycle", CONN["front-wall"]["check"])
FW_BEAR = found(rf"the {TRKF_T:g} track legs hold that by bearing on the panel, so the leg screws only locate it", CONN["front-wall"]["check"])
FW_UP = found(rf"The front wall stands {FRONT_UP:.1f} higher than the side walls", CONN["front-wall"]["check"])
TSFA_PER = n("tsfa") // n("trkf")                                        # wafer screws per front track, into the x = 0 noggin
TSL_FACE = int(found(r"front panels (\d+) per face, only to locate them", NOTE["tsl"], 1))
# flashings: the front ends folded round to close the open purlin ends; the rear one moves, so it stays off the slab
FLS_END = found(r"At x = [−\d ]+ its upper part runs on \d+ and is folded round to close the edge purlin's open end", NOTE["fls"])
FLA_END = found(r"At x = [−\d ]+ it runs on \d+ and is folded round to close the base edge purlin's open end", NOTE["fla"])
FL_REAR = Z_P - FLASH["down_r"]                                          # the rear flashing stops this far above the bottom of the frame
FL_REAR_SLAB = found(r"about \d+ above the slab \(at least \d+ on the thinnest packs\)", NOTE["flr"])   # so it never scrapes the slab
# the finish: every cut, holed or welded steel part hot-dip galvanised after it is made; the purlins and noggins come off your coil
GALV = found(r"Finish: nothing is hot-dip galvanised\. [^\n]*", "\n".join(r[0] for r in S["ORDER"]))
GALV_PARTS = found(r"rated 200 °C or more: (.*)$", GALV, 1)   # A2, A3 … A18, the chequer plate and the pack plates
COIL_MARKS = joined(sorted({T["mk"] for T in DB.types if T["mk"] and "C220" in T["n"]}, key=lambda m: int(m[1:])))   # A1, A4, A5, A6, A14 and A16
OVEN = (WALL["rear"][1] - WALL["front"][0], 2 * WALL["side"][1])         # 11 100 × 3 900 outside
OVEN_IN = (WALL["rear"][0] - WALL["front"][1], 2 * WALL["side"][0], WALL["H"])   # 11 000 × 3 800 × 2 500 inside
# coil and order
_coil = next(r for r in S["ORDER"] if "coil" in r[0] and r[0].rstrip().endswith(", m"))
COIL_M = _coil[1]
COIL_KG = next(r for r in S["ORDER"] if "coil, kg" in r[0])[1]
SPARE = found(r"a (\d+ m) spare", _coil[0], 1)
PH = parts.PHASES


# hold points: the page refers to them by what they hold up (their 'when' text), never by a typed number, so a renumbered
# or longer list still reads right
def hp(*keys):
    ks = [k for k, when, _ in HOLDS if any(x in when for x in keys)]
    assert ks, f"no hold point for {keys}"
    return ks


def hp1(key):
    """The one hold point whose 'when' text has this in it."""
    ks = hp(key)
    assert len(ks) == 1, f"more than one hold point for {key!r}: {ks}"
    return ks


def hps(ks):
    return ("hold point " if len(ks) == 1 else "hold points ") + joined([str(k) for k in ks])


def hold_text(ks):
    return next(txt for k, _, txt in HOLDS if k == ks[0])


HP_OWNER = hp1("rolled and punched")                                     # your rack data, before anything is rolled
HP_PUNCH = hp("rolled and punched", "roll the rest of the purlins")                  # everything to settle before anything is rolled: yours and the engineer's
HP_FIRST = hp1("first pieces")                                           # the first pieces off the roll-former
HP_SQUARE = hp1("square")                                                # frame square and level
HP_CLOSE = hp1("closing up")                                             # bolts, screws and rivnuts checked before the wool
HP_ORDER = hp1("ordering")
HP_HEAT = hp1("heat-up")
HP_RACKS = hp1("loading racks")
HP_ENG = hp1("engineer")
HP_RDM = hp1("RDM doors")
HP_SLAB = hp1("slab")                                                    # the slab survey, before phase 1
HP_RACK1 = hp1("first rack")                                             # the first rack, before the roll test
assert HP_ENG == [HOLDS[-1][0]], "the engineer's hold point is no longer the last"
HP_PHASE = {}                                                            # phase -> the hold points to clear before it
for _k, _when, _ in HOLDS:
    _m = re.search(r",? before phase (\d+)$", _when)
    if _m:
        HP_PHASE.setdefault(int(_m.group(1)), []).append(f"Hold point {_k} first ({_when[:_m.start()]}).")
WHEEL = found(r"about [\d.]+ t per wheel", hold_text(HP_ENG))            # 'about 1 t per wheel', as the hold points say it
BUFFER = found(r"a buffer on each stop face or on each rack", hold_text(HP_ENG))   # the end stops get a buffer, the engineer's (3)
SKIRT = found(r"a flexible skirt on each leaf \(PTFE-coated glass-fibre cloth, [^)]*\)", hold_text(HP_RDM))   # RDM's door seal, never silicone
RUNWAY = found(r"its V rail \([^)]*\) and flat rail \([^)]*\) meet the apron rails at x = [−\d ]+ level \([^)]*\) and in line, both within \d+, with a \d+ gap", hold_text(HP_OWNER)).replace("its V rail", "the booth floor's V rail", 1)
STEP = found(r"A step onto the apron, [^.]*?stands outside the door swing", hold_text(HP_RACK1))
GALV_HP = found(r"bare, not galvanised: you coat the bare steel parts yourselves \(spray or similar\); a coating on parts inside the hot box must be rated 200 °C or more", hold_text(HP_ORDER))   # the ordering hold point says it too
HOT_RULE = found(r"HOT SURFACE at the door threshold: while the oven runs, and for about an hour after, the apron rails and plates run at about "
                 r"\d+ to \d+ °C", "\n".join(r for _, r in RULES))
HOT_PH = next(ph for ph, r in RULES if HOT_RULE in r)                    # the phase the HOT rule is printed in
COVERS_WHY = found(r"Beside the apron, in front of the wall beside each door, the frame would be open down to the slab", CONN["covers"]["check"])
CHQ_T = "3 mm sheet"
SILICONE = found(r"silicone craters powder coat", FIXD["F8"][3])
# the rivnuts: set at the end of the top purlin phase, before the strips and the soft roll (they belong to the phase 7 bolts)
PH_RIVNUT = int(found(r"Rivnuts set at the end of phase (\d+)", CONN["baseplate"]["access"], 1))
RIVNUT_WHEN = found(r"Rivnuts set at the end of phase \d+, (before [^.]+)", CONN["baseplate"]["access"], 1)
assert all(1 <= ph <= len(PH) for ph, _ in RULES), "a site rule is outside parts.PHASES"

# ------------------------------------------------------------------ header
lede = (f'<p class="lede">An insulated all-steel floor for the powder-coating oven, good for {HOT_C} °C. Rev {REV} builds the whole frame from one section '
        f'rolled and punched on your own machine: {SEC}, holed for {BOLT}. {n("cp")} cross purlins and {w(N_BEP)} base edge purlins sit on steel packs on the slab. '
        f'{w(N_TOP).capitalize()} top purlins run along the oven straight on top of them: the {w(n("lp", "wp"))} rail and wall purlins are bolted to the cross purlins '
        f'through angle cleats, and the {w(n("ep"))} edge purlins are screwed down to the base edge purlins. Every frame bolt is {BOLT} with a normal nut, done up tight, '
        f'and nothing on the frame is welded. {SHEET_T:g} mm strips between the top purlins close the underside, rockwool fills between them right up to the '
        f'floor pans, and the '
        f'purlins carry the walls and the two lane rails, one V and one flat, with four cross rails for the transfer car. Nothing is fixed to the slab: the weight of the floor and the oven holds it on its packs. '
        f'All {sp(len(DB.parts))} parts are in the 3D model, down to each bolt, sleeve, washer, nut, screw, rivnut and weld, with a close-up of each kind '
        'of joint, so you can check it all before you roll, cut and order.</p>')
sub(r'<p class="lede">.*?</p>', nb(lede))
dl = f'''<dl>
      <dt>Oven, external</dt><dd>{sp(OVEN[0])} × {sp(OVEN[1])} ({sp(OVEN[0] + 2 * OUTER_T)} × {sp(OVEN[1] + 2 * OUTER_T)} clad)</dd>
      <dt>Oven, internal</dt><dd>{sp(OVEN_IN[0])} × {sp(OVEN_IN[1])} × {sp(OVEN_IN[2])}</dd>
      <dt>Platform</dt><dd>{sp(X1 - X0)} × {sp(2 * EDGE)} out to out</dd>
      <dt>Frame</dt><dd>{SEC}, rolled from the {GIRTH} coil</dd>
      <dt>Walls / roof</dt><dd>+{OUTER_T} mm rockwool outside</dd>
      <dt>Running temp</dt><dd>{HOT_C} °C (RDM drg says {RDM_T})</dd>
      <dt>Floor insulation</dt><dd>{SLAB["T"]} + {SLAB2["T"]} mm rockwool, up to the pans</dd>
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
    card("Base frame", "Cross purlins and base edge purlins on steel packs",
         f'{n("cp")} cross purlins ({MK["cp"]}), all {SEC} off your {GIRTH} coil and all the same: {sp(CP_L)} long, punched at the same places. '
         f'Webs at x = {CP_XS}. C1 to C{CN - 1} open toward the door; C{CN} is turned round, flush with the rear end. {w(N_BEP).capitalize()} base edge purlins '
         f'({MK["bep"]}), the same C{PD}, run the full {sp(X1 - X0)} down the outer edges, webs at ±{BEP_Y}, open side out. The cross purlins stop {BEP_GAP:g} short '
         f'of them, and a full-height edge bracket ({MK["ecl"]}, {ECL_SIZE}, {EDGE_CL["L"]} tall) in each corner bolts the two together, {w(ECL_BOLTS)} {BOLT}s '
         f'through each leg: {N_ECL} brackets. The frame sits on {n("shim")} steel packs, no grout; under the cross purlins each pack is '
         f'{PACK_CROSS.split(":")[0]}, and under the base edge purlins it is {PACK_BE}. Survey the slab first, with a level at every pack spot '
         f'({hps(HP_SLAB)}). Nothing is fixed to the slab: the weight of the floor and the oven holds it.'),
    card("Crossing cleats", "A bolted angle at every crossing",
         'The top purlins sit straight on the cross purlins, with no plate between. Your punch puts the holes in the webs only, so each rail and wall purlin '
         f'meets each cross purlin from C1 to {LAST_CL} at an angle cleat in the corner, on the outside faces of both webs: {N_CLEAT} cleats, {CL["H"]} long. '
         f'Leg A bolts to the cross purlin\'s upper hole, leg B to the top purlin\'s lower hole: {w(PER_LEG)} {BOLT} × {BOLT_L} each leg, {w(WASHERS)} washers and a normal nut, '
         f'done up tight. Leg A is cut away above {CL_CUT:g} so the strips pass over it. Each top purlin sits with its web against leg B, {NO_CLAMP}, '
         f'because {HEADS.replace("the heads", "the bolt heads")}; {PULL.replace("then bolted,", "then it is bolted,")}. '
         f'The {n("xcf")} fixed cleats ({MK["xcf"]}) at {FIXED} are {CL_FIX_SIZE} with round holes, and at each of those crossings {w(FXS_PER)} screws '
         f'({MK["fxs"]}) also go down through the top purlin\'s bottom flange into the cross purlin\'s top flange: {N_FXS} in all. The other {n("xcs")} '
         f'({MK["xcs"]}) are {CL_SLIDE_SIZE} with a slot (see Expansion). The edge purlins have no cleats.'),
    card("Purlin frame", f"C{PD} top purlins carry the rails and walls",
         f'{w(N_TOP).capitalize()} top purlins of the same C{PD} run lengthwise, straight on the cross purlins: {w(n("lp"))} rail purlins ({MK["lp"]}), '
         f'{ROLE_L["rail"]} long, with their webs right under the rails (y = {RAIL_Y}); {w(n("wp"))} wall purlins ({MK["wp"]}) under the side walls (±{WALL_Y}); '
         f'and {w(n("ep"))} edge purlins ({MK["ep"]}, ±{EDGE_Y}) with no holes, turned open side out and sitting web over web on the base edge purlins, '
         f'screwed down every {EPS_PITCH}. The wall and edge purlins are {ROLE_L["wall"]} long; the side flashing covers the open sides. {n("nog")} noggins '
         f'({MK["nog"]}) close the ends and carry the front and rear walls, coped past the purlin lips and cleated. Their tops are flush with the purlins, '
         f'except the rear closer, which sits on the strips over C{CN}, {SHEET_T:g} higher.'),
    card("Strips", f"{SHEET_T:g} mm strips between the top purlins",
         f'{n("strip")} strips of {SHEET_T:g} galv ({MK["strip"]}), {w(STRIP_N)} across, one in each bay between the top purlins, laid on the cross purlins '
         f'once the top purlins are on and before their bolts go in: {STRIP_W} wide, cut from {STRIP_SHEETS} sheets of {SHEET_SIZE}. Each stops '
         f'{STRIP_GAP} clear of a purlin\'s lips and of the crossing cleats, so nothing needs a hole or a notch. End joints land on the {JOINTS} flanges. '
         f'{n("ss")} low wafer-head screws hold them down, {SS_C2}. The noggins at x = {PRESS_X} hang flush with the purlins and push the strip under them '
         f'down {SHEET_T:g}; the rear closer sits on the strips over C{CN}.'),
    card("Insulation", "Soft roll in the Cs, slab up to the pans",
         f'The rigid slab won\'t go past the purlin lips, so every C is packed with soft stone-wool roll first ({MK["soft"]}, {e(SOFT)}), cut round the nuts and '
         f'stiffeners. Then {w(LAYERS)} layers of {sp(SLAB["L"])} × {SLAB["W"]} slab fill the {INS_T} between the strips and the purlin tops, right up to the '
         f'pans: layer 1 {SLAB["T"]} ({MK["wool1"]}, {SLABS1} slabs), notched round each cleat, and layer 2 {SLAB2["T"]} ({MK["wool2"]}, {SLABS2} slabs), '
         f'joints staggered {STAGGER}. They are cut square lane by lane, and each count allows {TRIMS} for end trims. The floor pans lie on the wool, so '
         f'layer 2 starts {PROUD} and is rasped flush with the purlin tops: {RASP_OK}, because a proud slab lifts the pans. Never pack slabs up. {NO_L2}'),
    card("Rails", "One V rail, one flat rail, four cross rails",
         f'The V rail ({MK["vr"]}) is a {VR_SEC}, apex up, stitch-welded in the shop to a {BASE_W} × {BASE_T} bar ({MK["bp"]}) that sits on two loose '
         f'{RUNNER["w"]} × 2.5 strips ({MK["run"]}). It runs on L4, {V_LANE} right of the centreline looking in from the door, its top about {Z_V:.0f}: measure the first one. The flat rail '
         f'({MK["fr"]}, {FRW} × {FRT}) runs on L3, {sp(F_LANE)} right, on a channel folded from 3 mm strip ({MK["fch"]}), top {Z_F:g}. Nothing beside it stands '
         f'higher than the pans, so the wheel flanges pass. Both bolt into {RIVNUT}s in the purlin\'s top flange, with slots so they can grow. Four cross '
         f'rails ({MK["xr"]}, {XR["w"]} × {XR["t"]}) at x = {XR_XS} carry the transfer car. End stops ({MK["stop"]}) at x = {sp(STOP["x"])} are bolted to the '
         f'purlin webs ({hps(HP_OWNER)}), with {BUFFER} ({hps(HP_ENG)}). The V rail stitches are the only welds in the floor.'),
    card("Transfer car", "The gaps in the V rail, and the order of work",
         f'The V rail has a {2 * V_GAP} gap at each cross rail so the car\'s wheels can pass. The car carries its own hinged fillers (car pack, rev D): they drop into the '
         f'gaps by themselves when it is right across, and stand on the cross rails on two 3 mm edges 47 apart. A rack wheel drops up to 11 into an empty gap. '
         f'<b>{parts.GAP_RULE}</b> If the car is out of the oven, no rack goes past the first gap.</p><ol class="plain">'
         + "".join(f"<li>{t}</li>" for t in parts.CAR_ORDER) + '</ol><p>This is the order in the car\'s pack, which is the master copy.'),
    card("Apron", "Plates in front of the doors, covers beside them",
         f'The rail purlins run on {sp(APRON_RUN)} in front of the door line: that is the apron. Its rails ({MK["vrc"]} on {MK["bpc"]}, and {MK["frc"]}) are bolted tight '
         f'through round holes, because {APRON_GROWS}. {DOOR_RAILS} Between and beside them, {CHQ_T} ({MK["chq"]}) lies on the apron noggins. '
         f'{COVERS_WHY}, so a corner cover ({MK["cpc"]}, {CPC_DESC}) closes it, {CPC_STEP} at cross purlin level: it lies on C1, the base edge purlin '
         f'and a ledge ({MK["cpl"]}) on the front closer. Up on the front closer, a threshold cover ({MK["tcv"]}, {TC_DESC}) lies over the wool in front '
         f'of the wall, {TC_LEVEL}. The booth floor\'s oven lane meets the apron rails ({hps(HP_OWNER)}), and {STEP[0].lower() + STEP[1:]} ({hps(HP_RACK1)}). '
         f'{HOT_RULE} (site rule, phase {HOT_PH}).'),
    card("Expansion", f"Fixed at {FIXED}, sliding from {SLIDE0}",
         f'The top purlins run hot and grow lengthwise toward the rear: {GROW}. The base frame sits under the insulation '
         f'and stays cold. Each rail purlin is held at {FIXED} and each wall purlin at {FIX_WALL} (they start at x = {sp(ROLE_X["wall"])}), both cold and in '
         f'front of the door line: round holes, nuts tight, and {w(FXS_PER)} screws ({MK["fxs"]}) flange to flange at each of those crossings. From {SLIDE0} '
         f'to {LAST_CL} leg B has {an(CL_SLIDE["slot_w"])} {CL_SLIDE["slot_w"]} slot, bolt centres {SLOT} from the heel. A short '
         f'sleeve ({MK["slv"]}, {SLV} tube, {SLEEVE_X["L"]:g} long) stands in the slot on the purlin web, {SLV_OVER:g} longer than the cleat is thick, with a '
         f'{HW} OD washer under the bolt head: the nut goes up tight on the sleeve and the cleat still slides. With the nut tight, {an(float(FEELER))} {FEELER} '
         f'feeler must pass between the cleat and the washer. Cold, the bolt sits {BEHIND} from the heel end of the slot and moves away from it as the purlin '
         f'grows, with {TRAVEL} available. C{CN} has no cleats: the purlins just rest on it. The edge purlins stay cold, screwed down; the rear closer has no '
         f'cleats at them and slides past. The hot rails slide on their bolts too. The purlin ends, the rear closer and the rear flashing move out up to '
         f'about {GROW_END} when hot: keep {REAR_FREE} clear behind x = {sp(X1)}. The pans are loose. Give the V wheels on one side of each rack about {FLOAT} mm '
         f'of side float: a hot rack grows about {RACK_GROW} mm across a {GAUGE / 1000:g} m wheel spacing.'),
    card("Oven walls", "Walls stand in a track on a gasket",
         f'The wall panels stand on {GSK_W} × {GASKET} glass-fibre gasket ({MK["gsk"]}) in a galv U track, {TRACK["inside"]} inside. The side tracks '
         f'({MK["trk"]}, {TRACK["t"]:g}) are screwed to the wall purlins and run {TRK_PAST} past the rear wall, to x = {sp(TRACK["side_x1"])}. The side '
         f'panels stand loose in them, so the side walls and the floor can slide past each other. {MOVE} The rear track sits loose on the '
         f'x = {sp(NOGX["under rear wall"])} noggin, screwed to the rear panel only. The front wall beside each door is the oven\'s fixed point, on the '
         f'x = {sp(NOGX["under front wall"])} noggin where the floor hardly moves, in a {TRKF_T:g} track ({MK["trkf"]}): '
         f'{FW_DRAG[0].lower() + FW_DRAG[1:]}, and {FW_BEAR}. {FW_UP} ({hps(HP_RDM)}). RDM seals the gap under the doors with {SKIRT}. Galv '
         f'flashings close the edges, folded round the open purlin ends at the front. The side flashings run down over the open sides of the edge purlin and '
         f'the base edge purlin to {FL_BELOW:g} below the base frame. The rear flashing moves with the hot purlins, so it stops {FL_REAR:g} above the '
         f'bottom of the frame, {FL_REAR_SLAB}.'),
    card("Trade-off · heat", "Heat runs down the purlin webs",
         f'The top purlin webs cross the full {INS_T} of insulation and sit straight on the cross purlins, steel on steel, so some heat runs down them from '
         f'the pans into the base frame. The thin {PT:g} webs limit it. The cross purlins, the packs and the slab under them will run warm, which is fine for '
         'the steel and the concrete.'),
    card("Wheel loads", f"Good to {WHEEL}",
         f'The wheel load goes from the rail and the bar under it down the {PT:g} web of a rail purlin, through its bottom flange onto the top flange of '
         'the cross purlin under it, and down that web to the pack under the crossing. There is no plate between them, so the thin webs and flanges at the '
         f'crossings are the limit. {BEAR_WHY} Bearing stiffeners ({MK["bsc"]}, {w(N_BSC + N_BSL)} in all) stop that. {BEAR_HOW} The '
         f'{BASE_W} × {BASE_T} bar under the V rail spreads the load between cross purlins. My rough check allows {WHEEL}; the engineer checks it with your real rack '
         f'loads before you roll the rest of the purlins ({hps(HP_ENG)}). Rack wheels need high-temperature bearings or bronze bushes.'),
    card("Finish", "Nothing is galvanised: you coat the bare steel parts yourselves",
         f'Every cut, holed or welded steel part is {GALV_HP}: {GALV_PARTS} ({hps(HP_ORDER)}). The purlins and noggins ({COIL_MARKS}) are rolled from your '
         f'coil, so they are not on that list. A thick coating can bind a sliding cleat, so {PLUG[0].lower() + PLUG[1:]}. No silicone inside the oven or between '
         f'the pans and the walls: {SILICONE}.'),
]
changed = [
    f'<b>The rails are on the right (rev {REV}).</b> Looking in through the oven door, the V rail and the flat rail are now on the right-hand side, in line with the booth\'s oven '
    f'lane; revs L and M had them on the left. The cross rails, end stops, pans, apron plates and slab cuts go with them. The purlins, noggins, cleats and folded brackets have not changed.',
    f'<b>Mind the signs.</b> Here y grows to the left looking in, so the rails are at y = {sp(V_LINE)} and {sp(F_LINE)}. The booth\'s and the transfer car\'s packs count y to the right: '
    f'their +{V_LANE} and +{sp(F_LANE)} are the same two lines.',
    f'<b>End stop posts</b> ({MK["stop"]}) are the other hand from the rev M sheets. The A10 bracket file already shows them this way.',
    f'<b>One V rail and one flat rail</b> ({MK["vr"]} on L4, {MK["fr"]} on L3), in line with the booth floor\'s oven lane, and '
    f'<b>four cross rails</b> ({MK["xr"]}) so the transfer car can carry a rack across inside the oven.',
    f'<b>No loose fillers.</b> The transfer car (its pack, rev D) carries hinged fillers that drop into the four {2 * V_GAP} gaps in the V rail by themselves. The loose fillers A22, pegs F11, peg holes and hooks of rev L are gone.',
    f'<b>The first flat rail joint</b> is at x = {sp(F_SEGS[0][1])} to {sp(F_SEGS[1][0])}, 20 further in than rev L, so the car\'s filler slides over solid bar and not along the gap.',
    f'<b>End stops bolted, not welded</b> ({MK["stop"]}): {STOP["a"]} × {STOP["b"]} × {STOP["t"]} angle standing on end behind each rail, '
    f'{w(n("stb") // n("stop"))} {BOLT}s each into the purlin web.',
    '<b>Made in-house:</b> every cleat, bracket and stiffener is folded from 3 mm strip, and the pans, apron plates and corner covers are 3 mm sheet.',
    f'<b>One section for the whole frame, rolled on your own machine.</b> Every purlin is {SEC} off the {GIRTH} × {PT:g} coil: {n("cp")} cross purlins '
    f'({MK["cp"]}), {w(N_BEP)} base edge purlins ({MK["bep"]}), {w(n("lp"))} rail purlins ({MK["lp"]}), {w(n("wp"))} wall purlins ({MK["wp"]}), '
    f'{w(n("ep"))} edge purlins ({MK["ep"]}) and {n("nog")} noggins ({MK["nog"]}): about {COIL_M} m, {sp(COIL_KG)} kg of coil, {SPARE} spare included. '
    f'Your punch puts the holes in: {HOLE} for {BOLT}, in the web only, in pairs {HOLE_IN} in from the top and the bottom ({HOLE_CC} apart). Each cross '
    f'purlin gets hole pairs at y = {HOLES_Y}.',
    f'<b>Bolted, not welded.</b> Every steel joint in the frame is an {BOLT} × {BOLT_L} galv bolt ({GRADE}) with a normal nut, through the punched '
    f'holes: {M16N} in all, all done up tight. Nothing is welded to a purlin: the only welds are the stitches holding the V rail to its bar.',
    f'<b>Nothing is fixed to the slab.</b> The floor stays put by its own weight and the oven\'s: friction on its {n("shim")} steel packs, no grout. The '
    f'engineer checks this ({hps(HP_ENG)}).',
    f'<b>Top purlins straight on the cross purlins,</b> with no plate between. A crossing cleat in each corner keeps the purlin in line and holds it down: '
    f'{n("xcf")} fixed ({MK["xcf"]}) at {FIXED_AT}, {n("xcs")} sliding ({MK["xcs"]}) at {SLIDE0} to {LAST_CL}, {w(PER_LEG)} {BOLT} each leg. A sliding cleat has '
    f'{an(CL_SLIDE["slot_w"])} {CL_SLIDE["slot_w"]} slot and a sleeve ({MK["slv"]}), so its bolt is tight and the cleat still slides.',
    f'<b>The edges.</b> A full-height edge bracket ({MK["ecl"]}) joins each cross purlin to a base edge purlin with {w(2 * ECL_BOLTS)} bolts: {N_ECL} '
    f'brackets. The edge purlins ({MK["ep"]}) are turned open side out, sit web over web on the base edge purlins and have no holes: {n("eps")} screws '
    f'({MK["eps"]}) hold them down, {EPS_PER} a side.',
    f'<b>Strips only between the top purlins.</b> The {SHEET_T:g} strips ({MK["strip"]}) go in the {w(STRIP_N)} bays between the top purlins, laid once '
    f'the top purlins are on and before they are bolted down, with no holes or notches: {n("strip")} strips from {STRIP_SHEETS} sheets.',
    f'<b>The floor is about {RISE} higher than on the first drawings RDM saw.</b> Pans {Z_PAN:.0f} above the packs ({Z_PAN + SHIM:.0f} above the slab at the datum '
    f'spot), rail tops about {Z_V:.0f}: measure the first rail and send RDM the figure ({hps(HP_RDM)}). The rails outside go up by the same: '
    f'{RUNWAY} ({hps(HP_OWNER)}).',
    f'<b>Deeper flashings.</b> The side flashings ({MK["fls"]}) now run {FLASH["down"]:.0f} down over the open sides of the edge purlin and the base edge '
    f'purlin, to {FL_BELOW:g} below the base frame. The rear flashing ({MK["flr"]}) runs down over C{CN} but moves with the hot purlins, so it stops '
    f'{FL_REAR:g} above the bottom of the frame and stays off the slab. A short apron flashing ({MK["fla"]}) covers the base edge purlin in front of the box '
    f'(x = {sp(X0)} to {sp(XT)}).',
    f'<b>After the design review:</b> the wool fills up to the pans ({MK["wool1"]} {SLAB["T"]} and {MK["wool2"]} {SLAB2["T"]}, rasped flush); the top '
    f'purlins are bolted after the strips, with no clamps; longer sleeves ({SLEEVE_X["L"]:g}) and slot ({SLOT} from the heel); packs centred where the two '
    f'webs cross; {N_FXS} fixed-crossing screws ({MK["fxs"]}); bearing stiffeners ({MK["bsc"]}) at the front end; apron corner covers ({MK["cpc"]}); '
    f'threshold covers in {TC_PLATE} ({MK["tcv"]}); a {TRKF_T:g} front wall track ({MK["trkf"]}); folded flashing ends; nothing galvanised; '
    f'and new hold points for the slab survey ({hps(HP_SLAB)}), the first pieces off the roll-former ({HP_FIRST[0]}), squaring the frame '
    f'({HP_SQUARE[0]}), closing up ({HP_CLOSE[0]}) and the first rack ({HP_RACK1[0]}).',
]
review = f'''<section aria-labelledby="h-review">
  <h2 id="h-review">The build <span class="ref">Rev {REV} · every joint modelled</span></h2>
  <div class="findings">
{chr(10).join(cards)}
  </div>
  <h3>Changed in revs L, M and {REV}</h3>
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
    found_, entries = {}, re.split(r"\n    \(", body)[1:]
    for i, ent in enumerate(entries, 1):
        keys = re.findall(r'dwg\("(\w+)"', ent)
        keys += ["notes"] * ("{notes}" in ent) + ["conns"] * ('P["conns"]' in ent) + ["lists"] * ('P["cut"]' in ent or 'P["fix"]' in ent)
        keys += ["packs"] * bool(re.search(r"\+ packs\b", ent)) + ["punch"] * bool(re.search(r"\+ punch\b", ent))
        keys += ["tools"] * bool(re.search(r"\+ tools\b", ent))
        for k in keys:
            found_.setdefault(k, []).append(f"{i:02d}")
    return found_, len(entries)


def dkey(*alts):
    """The drawing key plans.json uses now (a drawing may have been renamed), or None."""
    return next((k for k in alts if k in D), None)


SHEETS, N_SHEETS = pdf_sheets()
K = dict(frame=dkey("frame", "base"), strips=dkey("sheet", "strips", "strip"), nest=dkey("nest"), purlins=dkey("purlins", "top"), pans=dkey("pans"),
         section=dkey("section"), wall=dkey("wall"), rear=dkey("rear"), vrail=dkey("vrail"), door=dkey("door"), thresh=dkey("thresh"),
         slide=dkey("slide"), fab=dkey("fab"), flat=dkey("flat"), cross=dkey("cross"), stop=dkey("stop"), fab2=dkey("fab2"))
for nm, k in K.items():
    if k is None:
        print(f"WARNING plans.json: no '{nm}' drawing, so the page leaves it out")
USUAL_SHEETS = {"notes": ["01"], "frame": ["02"], "packs": ["02"], "sheet": ["03"], "nest": ["03"], "purlins": ["04"], "pans": ["05"], "section": ["06"],
                "wall": ["06"], "rear": ["06"], "vrail": ["07"], "flat": ["07"], "cross": ["14"], "stop": ["14"], "fab2": ["14"], "fab": ["08"], "slide": ["08"], "punch": ["08"], "door": ["09"], "thresh": ["09"],
                "conns": ["10", "11"], "lists": ["12", "13"], "tools": ["13"]}
_need = ["notes", "conns", "lists", "packs", "punch", "tools"] + [k for k in K.values() if k]
if not N_SHEETS or any(k not in SHEETS for k in _need):
    print("WARNING make_pdf.py: could not find every drawing in its sheet list, so the page quotes the usual sheet numbers for those")
    for k in _need:
        SHEETS.setdefault(k, USUAL_SHEETS.get(k, ["–"]))
    N_SHEETS = N_SHEETS or 13


def sheet_ref(k):
    return ("sheet " if len(SHEETS[k]) == 1 else "sheets ") + joined(SHEETS[k])


def fig(nm, cap, wmin, wide=False, wmax=None):
    key = K[nm]
    if key is None:
        return ""
    d = D[key]
    style = f"min-width:{wmin}px" + (f";max-width:{wmax}px;margin:0 auto" if wmax else "")
    svg = plan(render(d, style_attr=f'style="{style}" '))
    title = plan(f"<b>{e(d['title'])}</b>")
    cap = nb(f"Sheet {SHEETS[key][0]} · 1:{d['sc']:g}. {cap}")
    return f'<figure{" class=wide" if wide else ""}><div class="fig">{svg}</div><figcaption>{title} {cap}</figcaption></figure>'


def keep(s):
    """Text from plans.json, escaped, with spaced thousands kept in one piece on a phone (11 300)."""
    return re.sub(r"(?<=\d) (?=\d{3}(?!\d))", NBSP, e(s))


def table(head, rows, qcols=(2, 3)):
    if rows and len(head) != len(rows[0]):
        head = list(head[:len(rows[0])]) + [""] * (len(rows[0]) - len(head))
    cell = keep
    return plan('<div class="tablewrap"><table><thead><tr>' + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr></thead><tbody>"
                + "".join("<tr>" + "".join(f'<td{" class=q" if i in qcols else ""}>{cell(c)}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
                + "</tbody></table></div>")


def heads(key):
    """The part headings on a detail sheet ('A2 FIXED CROSSING CLEAT · 10 off' -> 'A2 fixed crossing cleat'), so the caption lists what is drawn."""
    if K.get(key) is None:
        return []
    out = []
    for s in re.findall(r'<text[^>]*class="tb"[^>]*>([^<]*)</text>', D[K[key]]["body"]):
        s = html.unescape(s).split(" ·")[0].strip()
        if re.match(r"[A-Z]\d+[a-z]? ", s):
            for part in re.split(r" (?:and|AND|\+|&) (?=[A-Z]\d)", s):              # 'A9 V rail and A13 runner' is two parts
                out.append(" ".join(x if re.fullmatch(r"[A-Z]\d+[a-z]?|V", x) else x.lower() for x in part.split()))
    return out


def drawn(key):
    """A drawing's own labels, as a reader sees them, so a caption names only what the drawing shows."""
    return re.sub(r"\s+", " ", html.unescape(" ".join(re.findall(r"<text[^>]*>(.*?)</text>", D[K[key]]["body"], flags=re.S)))) if K.get(key) else ""


_door = re.sub(r"<[^>]+>", "", drawn("door"))
FXS_DRAWN = bool(re.search(rf"\b{FXS_PER} {MK['fxs']} screws each\b", _door))           # Section B-B shows the fixed-crossing screws
BEAR_DRAWN = len(re.findall(rf"Bearing stiffener {MK['bsl']}\b", _door)) >= 2           # and both bearing stiffeners
DOOR_CAP = (f"The rail purlin runs straight through the door line; only the rails are cut. The cleats at {FIXED}, in front of the "
            f"line, hold the purlins' fixed point" + (f", with {w(FXS_PER)} fixed-crossing screws ({MK['fxs']}) at each, down through the purlin's "
            f"bottom flange into the cross purlin's" if FXS_DRAWN else "") + "."
            + (f" Bearing stiffeners ({MK['bsl']}) stand inside the purlin's front end over C1's web and inside C1 under the purlin web, so the "
               f"wheel load goes down steel on steel." if BEAR_DRAWN else ""))
_thr = re.sub(r"<[^>]+>", "", drawn("thresh"))
THRESH_CAP = (f"Beside the doors: the threshold cover ({MK['tcv']}, {TC_DESC}), {TC_LEVEL}, on the front closer's and the wall purlin's top "
              f"flanges, {TC_CLEAR}, {w(TCS_PER)} screws ({MK['tcs']}) each: {w(TCS_CLOSER)} into the closer, {w(TCS_WALL)} into the wall purlin."
              + (f" A step down beside it, the corner cover ({MK['cpc']}) on C1, the base edge purlin and its ledge ({MK['cpl']})."
                 if MK["cpc"] in _thr and MK["cpl"] in _thr else "")
              + (f" The front wall stands in its {TRKF_T:g} track ({MK['trkf']}), {FRONT_UP:.1f} higher than the side walls."
                 if MK["trkf"] in _thr else ""))
SET_HEAD = P.get("setting_head") or ["Purlin", "Web at y", "Flange points", "Section", "Length", "x range", "Role"]
FAB = heads("fab")
draw = f'''<section aria-labelledby="h-set">
  <h2 id="h-set">Construction drawings <span class="ref">Floor only · same sheets as the PDF</span></h2>
  <p class="note">These are the drawings from the {N_SHEETS}-sheet A3 plan set, rev {REV}, which prints to scale. The PDF also has the notes and levels ({sheet_ref("notes")}), a slab survey table to write your pack levels in ({sheet_ref("packs")}), the punching table ({sheet_ref("punch")}), the connection schedule ({sheet_ref("conns")}), the cutting lists and stock order ({sheet_ref("lists")}) and the tools to have ({sheet_ref("tools")}). On this page those are the joint cards under the 3D model and the tables below. On a phone, scroll each drawing sideways.</p>
  {fig("frame", nb(f"The {n('cp')} cross purlins (webs at x = {CP_XS}) and the {w(N_BEP)} base edge purlins on their {n('shim')} packs, with the {N_ECL} edge brackets that join them. Under the cross purlins each pack is {PACK_CROSS.split(':')[0]}; under the base edge purlins it is {PACK_BE}."), 980)}
  {fig("strips", nb(f"The {n('strip')} strips of {SHEET_T:g} galv in the {w(STRIP_N)} bays between the top purlins: widths, the end joints on {JOINTS}, the screw rows and where the noggins press the strip down."), 980)}
  {fig("nest", nb(f"How the {n('strip')} strips are cut from {STRIP_SHEETS} sheets of {SHEET_SIZE}."), 980)}
  {fig("purlins", nb(f"The top purlins straight on the cross purlins, the {N_CLEAT} crossing cleats (fixed at {FIXED}, with {w(FXS_PER)} screws flange to flange at each fixed crossing), the noggins, the door-post stiffeners and the {w(N_BSC + N_BSL)} bearing stiffeners ({MK['bsl']}) at the rail purlins' front ends. Each rail and wall purlin sits with its web against leg B, {NO_CLAMP}. The table gives every purlin line."), 980)}
  {table(SET_HEAD, P["setting"], (1, 4))}
  {fig("pans", nb(f"Loose floor pans lying on the wool and the lane rails, the V rail broken by a {2 * V_GAP} gap at each of the four cross rails, and the square-cut {DOOR_GAP} gap at the door line. In front of the doors, the apron plates ({MK['chq']}) between and beside the apron rails, the {w(n('cpc'))} corner covers ({MK['cpc']}) beside it, a step down, and the {w(n('tcv'))} threshold covers ({MK['tcv']}) beside the doors."), 980)}
  {fig("section", "Every layer of the floor, from the packs on the slab to the rails, with its level: the wool fills right up to the pans.", 900)}
  <div class="details">
    {fig("wall", "Wall purlin and edge purlin, the oven wall standing in its base track on the gasket, and the side flashing down over the open sides of the edge purlin and the base edge purlin.", 620)}
    {fig("rear", nb(f"The rear end: C{CN} turned round under the rear closer, which rides on the strips, and the rear flashing ({MK['flr']}) screwed to the closer only. It moves with the hot purlins, so it stops {FL_REAR:g} above the bottom of the frame, {FL_REAR_SLAB}. Keep {REAR_FREE} clear behind x = {sp(X1)}."), 420, wmax=620)}
    {fig("vrail", "The V rail: the angle on its bar, the two packer strips and the rail purlin, cut at a slotted bolt.", 620)}
    {fig("flat", "The flat rail: the bar on its folded channel, cut at a bolt, head flush.", 520)}
    {fig("cross", "A cross rail passing through the gap in the V rail. Dashed: the transfer car's own filler.", 620)}
    {fig("stop", "End stop bolted to the purlin web.", 520)}
    {fig("slide", nb(f"Every sliding crossing, {SLIDE0} to {LAST_CL}: the sleeve through the slot, the {HW} OD washer under the head and the nut tight on the sleeve, {an(float(FEELER))} {FEELER} feeler passing between the cleat and the washer."), 300, wmax=440)}
    {fig("fab", nb("Shop details, with every hole and cut: the " + joined(FAB) + "." if FAB else "Shop details, with every hole and cut."), 1000, True)}
    {fig("fab2", "Every lane rail and cross rail piece, with its holes: lengths, centres, slots and countersinks.", 1000, True)}
    {fig("door", nb(DOOR_CAP), 980, True)}
    {fig("thresh", nb(THRESH_CAP), 980, True)}
  </div>
</section>'''
sub(r'<section aria-labelledby="h-set">.*?</section>', draw)

punch = ''
if P.get("punch"):
    punch = (f'''<h3>Punching</h3>
  {plan('<p class="note">' + keep(P.get("punch_note", "")) + '</p>') if P.get("punch_note") else ""}
  {table(P.get("punch_head") or ["Mark", "Part", "Length", "Qty", "Hole pairs", "Holes used"], P["punch"], (2, 3))}
  ''')
bom = f'''<section aria-labelledby="h-bom">
  <h2 id="h-bom">Cutting list <span class="ref">Also in the PDF and the CSV file</span></h2>
  <h3>Steel</h3>
  {table(["Mark", "Section", "Cut length", "Qty", "Where it goes", "Stock"], P["cut"])}
  {punch}<h3>Sheet</h3>
  {table(["Mark", "Sheet", "Size", "Qty", "Use"], P["sheet"], (3,))}
  <h3>Insulation</h3>
  {table(["Mark", "Material", "Qty", "Notes"], P["insul"], (2,))}
  <h3>Bolts and fixings</h3>
  {table(["Mark", "Fixing", "Qty", "Where"], P["fix"], (2,))}
  <h3>Stock to order</h3>
  {table(["Item", "Qty"], P["order"], (1,))}
  <h3>Tools to have</h3>
  {table(["Tools", "How many, what for"], P["tools"], ())}
  <h3>Notes on the drawings</h3>
  {plan('<ol class="plain">' + "".join(f"<li>{keep(x)}</li>" for x in P["notes"]) + "</ol>")}
</section>'''
sub(r'<section aria-labelledby="h-bom">.*?</section>', bom)

# ------------------------------------------------------------------ build order (short form of the manual's phases)
# Each phase's step opens with the hold points to clear before it and ends with that phase's site rules, word for word. Both are placed
# by the phase the model gives them, and so are the rivnuts (the model says in which phase they are set).
TOP_WEBS = joined([f"±{sp(y)}" for y in sorted({abs(l[0]) for l in LONG if l[4] != "edge"})])   # the rail and wall purlin web lines
RIVNUTS = (f'Then the rivnuts, {RIVNUT_WHEN}: set each finished rail on its line on the rail purlin, V rail on its packer strips and flat rail on its channel, and clamp it.'
           f' Mark through it with a {FIX_HOLE} transfer punch in the round holes and a centring slug in the slots, then drill '
           f'{FIX_HOLE} and set the {RIVNUT}s. A spare bolt or a plastic cap in each keeps wool out of the thread until the rails go on.')
shop = ('Before you start: hold points, then the shop work.',
        f'Survey the slab first ({hps(HP_SLAB)}): the engineer needs it, and the pack plates are ordered from it. Settle {hps(HP_PUNCH)} before '
        f'the purlins are rolled and punched (only the first pieces come sooner: the engineer needs their bend radius): the punched holes fix the purlin lines, the wheel size sets the end stops, and the engineer signs off the '
        f'frame and the slab. Order to {hps(HP_ORDER)}, and get the tools listed under the cutting list. Roll and punch on your machine, '
        f'and check the first pieces off the roll-former before you run the rest ({hps(HP_FIRST)}): {n("cp")} cross purlins ({MK["cp"]}) {sp(CP_L)} long, '
        f'all the same, with hole pairs at y = {HOLES_Y}; {w(N_BEP)} base edge purlins ({MK["bep"]}) {sp(X1 - X0)} long, with hole pairs at every cross '
        f'purlin; {w(n("lp"))} rail purlins ({MK["lp"]}) {ROLE_L["rail"]} long and {w(n("wp"))} wall purlins ({MK["wp"]}) {ROLE_L["wall"]} long, with hole '
        f'pairs at every crossing; {w(n("ep"))} edge purlins ({MK["ep"]}) {ROLE_L["edge"]} long, no holes. The punching table under the cutting list gives '
        f'every hole. Cut the {N_ECL} edge brackets ({MK["ecl"]}, {ECL_SIZE}, {EDGE_CL["L"]} long), the {n("xcf")} fixed cleats ({MK["xcf"]}, {CL_FIX_SIZE}) '
        f'and {n("xcs")} sliding cleats ({MK["xcs"]}, {CL_SLIDE_SIZE}, slotted), each {CL["H"]} long with leg A cut away above {CL_CUT:g}, and the '
        f'{n("slv")} sleeves ({MK["slv"]}), {SLEEVE_X["L"]:g} long with square ends. Finish the rails now, before phase {PH_RIVNUT}: drill the bars, '
        f'stitch-weld the V rails to them, and drill and countersink the flat rails and cross rails. Make the centring slugs for the slotted rivnuts. Every cut, holed or '
        f'welded steel part is {GALV_HP}: {GALV_PARTS}. After you coat the cleats: {PLUG[0].lower() + PLUG[1:]}.')
body = {
    1: f'Door line and centreline on the slab. Chalk the base edge purlin web lines at ±{BEP_Y}, x = {sp(X0)} to {sp(X1)}, with the diagonals between '
       f'their corners equal (about {DIAG}); then the cross purlin webs at x = {CP_XS}, and the top purlin web lines at y = {TOP_WEBS}. Mark all '
       f'{n("shim")} pack spots: {PACK_SPOTS}. From the survey levels, {DATUM[0].lower() + DATUM[1:]} Order the plates by thickness from the '
       f'survey, plus {PLUS}. Set each cross purlin pack on its chalked cross{PACK_SET.split("on the cross", 1)[1]}. Lay the {w(N_BEP)} base edge purlins '
       f'({MK["bep"]}) on their packs down the outer edges, webs at ±{BEP_Y}, open side out. Stand each cross purlin on its packs between them, '
       f'{BEP_GAP:g} short of their webs: C1 to C{CN - 1} open toward the door, C{CN} turned round flush with the rear. Tape every web from the front '
       f'with one tape, and level the tops to {LEVEL_TXT}: at most {PACK_MAX_PLATES} plates of {PLATES}, thickest on top, no grout; {GLUE}. Square the '
       f'frame, diagonals equal within {SQUARE_TOL} (a ratchet strap corner to corner pulls it in), then bolt on the {N_ECL} edge brackets ({MK["ecl"]}): '
       f'{w(ECL_BOLTS)} {BOLT}s through each leg and both punched holes, nuts tight. Nothing is fixed to the slab.',
    2: 'Run a string line along each rail and wall purlin line. Bolt each cleat\'s leg A to the cross purlin through its upper punched hole: head on the '
       'cleat, washer and nut inside the C from the bay in front. Set every leg B to the string line, its outer face on the purlin\'s web line, then tighten. '
       f'Fixed cleats ({MK["xcf"]}) at {FIXED_AT}; sliding cleats ({MK["xcs"]}) from {SLIDE0} to {LAST_CL}, slot along the purlin. None on C{CN}, and none for '
       f'the edge purlins. Then the {w(N_BSC)} bearing stiffeners in C1 ({MK["bsc"]}, {BEAR_SIZE}), one under each rail purlin web: {BSC_SET}. Each is '
       f'cut to the clear height measured in the first rolled pieces (about {BEAR_L}), {SNIPE}; {BSC_IN}. {w(BSC_PER).capitalize()} screws ({MK["bscs"]}) each, '
       f'{BSC_SCREWS}, {BSC_Z} up.',
    3: f'Fit each rail purlin\'s bearing stiffener ({MK["bsl"]}, {BEAR_SIZE}, cut to the clear height measured in the first rolled pieces, about '
       f'{BEAR_L}, {SNIPE}) before you lay it: {BSL_IN}, {BSL_AT}; then {w(BSL_PER)} screws ({MK["bsls"]}), {BSL_SCREWS}, '
       f'{BSL_Z} up from its underside, {BSL_ABOVE}. Lay the {w(n("lp"))} rail purlins ({MK["lp"]}, x = {sp(ROLE_X["rail"])} to '
       f'{sp(X1)}) and the {w(n("wp"))} wall purlins ({MK["wp"]}, from x = {sp(ROLE_X["wall"])}) straight on the cross purlins, each web tight against '
       f'leg B of every cleat: {NO_CLAMP}. Sit the {w(n("ep"))} edge purlins ({MK["ep"]}) web over web on the base edge purlins, open '
       f'side out, x = {sp(ROLE_X["edge"])} to {sp(X1)}, and screw each down with {EPS_PER} screws ({MK["eps"]}, {fdesc(MK["eps"])}), one every '
       f'{EPS_PITCH}, driven from outside through the open side (right-angle drill or stubby driver).',
    4: f'{n("strip")} strips ({MK["strip"]}), {w(STRIP_N)} across, {STRIP_W} wide, laid on the cross purlins in the bays between the top purlins: '
       f'{STRIP_GAP} clear of a purlin\'s lips and of the crossing cleats ({CLEAT_EDGE} from a web with cleats); beside the edge purlins they '
       f'stop at the cross purlin ends. They run from x = {sp(STRIP_X0)} (on the {STRIP_ON} flange) to {sp(X1)}, {STRIP_LEN}, with the end joints on the '
       f'middle of the {JOINTS} flanges (x = {JOINT_X}). Screw them to the cross purlin flanges, {SS_CS}, with {n("ss")} screws ({MK["ss"]}, '
       f'{fdesc(MK["ss"])}): {SS_PITCH}, {SS_JOINT}, none where the noggins go. Then bolt the top purlins down, {PULL.split("bolted, ", 1)[1]}: the '
       f'bolts wait for the strips because {HEADS}. At {FIXED} use the round holes, nuts tight, and drive the {N_FXS} fixed-crossing screws '
       f'({MK["fxs"]}), {w(FXS_PER)} at each crossing, down through the purlin\'s bottom flange into the cross purlin\'s top flange with a right-angle '
       f'drill from the open side: that is the fixed point. From {SLIDE0} back, each bolt takes a sleeve ({MK["slv"]}) and the {HW} OD washer under its '
       f'head. {SLIDE_DO}: the {PB_NUT_W} OD washer and the nut go inside the C through its open side (ring spanner between the lips). With the nut tight, '
       f'{an(float(FEELER))} {FEELER} feeler must pass between the cleat and the {HW} OD washer. At {COLD_T} each sliding bolt sits {BEHIND} from the '
       f'heel end of its slot.',
    5: f'Fit the {n("stf")} door-post stiffeners ({MK["stf"]}) into their x = {sp(NOGX["under front wall"])} noggins on the bench. Then cleat in all '
       f'{n("nog")} noggins ({MK["nog"]}) between the top purlin webs, in rows at x = {NOG_XS}: each cut to web-to-web less {NOG_SHORT:g} and coped where it '
       f'meets the open side of a purlin. Tops flush with the purlins, except the rear closer, which sits on the strips over C{CN}; the x = {PRESS_X} rows push '
       f'the strip under them down {SHEET_T:g}. Fit the x = {sp(NOGX["front closer"])} row before the x = {sp(NOGX["under front wall"])} row, because its '
       f'screws in the {APRON_L} bays face the door with only {ROOM:.0f} to spare. Cleat screws are {fdesc("F3c")} (F3c), {w(len(NOG_CLEAT["zn"]))} each leg. '
       f'Where a web has a noggin on both faces in the same row, {BTB_HOLD}, then drive {w(len(NOG_CLEAT["zp"]))} {fdesc("F3e")} (F3e) through both '
       f'cleats and the web, from the wider bay. On outside faces, '
       f'wafer-head screws ({MK["nso"]}) go in from outside. Screw the apron front noggin down into C1 ({n("nps")} {MK["nps"]}). The rear closer is not '
       f'screwed down and has no cleats at the edge purlins: keep {REAR_FREE} clear behind it. Bolt up the two end stops ({MK["stop"]}) now, before the wool.',
    6: f'Soft roll ({MK["soft"]}) inside every C first, folded double and pushed in past the lips, cut round the nuts and stiffeners. Then the slab on the '
       f'strips between the top purlins, cut square lane by lane: layer 1 {SLAB["T"]} ({MK["wool1"]}), notched round each cleat, then layer 2 '
       f'{SLAB2["T"]} ({MK["wool2"]}), joints staggered {STAGGER} from layer 1. The pans lie on the wool, so layer 2 finishes flush with the purlin tops: '
       f'it starts {PROUD}; {RASP}. {RASP_OK[0].upper() + RASP_OK[1:]}, and never pack slabs up. {NO_L2} Leave the apron empty.',
    7: f'Screw the four cross rails ({MK["xr"]}) to their noggins at x = {XR_XS}. Lay the pans loose ({MK["pan"]}) on the wool, x = {sp(PANX0)} to {sp(PANX1)}: each run\'s front piece to a string line at {sp(PANX0)}, pieces stopping 3 clear '
       f'of the cross rails, the outer runs lapped {PAN_LAP} with the door-end piece on top, the notched {MK["pann"]} pieces at the front corners. Lay the {w(n("tcv"))} threshold covers '
       f'({MK["tcv"]}, {TC_DESC}) over the wool in front of the wall beside the doors, {TC_LEVEL}: on the front closer\'s and the wall purlin\'s top '
       f'flanges, {TC_CLEAR}. {w(TCS_PER).capitalize()} screws ({MK["tcs"]}) each, {w(TCS_CLOSER)} into the closer and {w(TCS_WALL)} into the wall '
       f'purlin. Bolt the V rail down: packers over the '
       f'rivnut heads, a sleeve in every slot, {SLOT_CENTRE} at {COLD_T}; middle bolt tight; {THREADLOCK}. Then the flat rail on its channel, heads flush. '
       f'Check the four gaps in the V rail: {2 * V_GAP} wide, the cross rail clean in each. V rail top about {Z_V:.0f}, flat rail {Z_F:g}: measure the first of each.',
    8: f'Apron rails ({MK["vrc"]} on {MK["bpc"]}), bolted tight through round holes: {APRON_GROWS}. {DOOR_RAILS[:-1]}: a square-cut {DOOR_GAP} gap '
       f'at the door line, the rails lined up and level across it. Apron plates ({MK["chq"]}) between and beside them (x = {sp(CHQ_X[0])} to {sp(CHQ_X[1])}, '
       f'{sp(PANX0 - CHQ_X[1])} short of the pans). Then the corner covers beside the apron. {LEDGE_FIRST}: each ledge ({MK["cpl"]}, {CPL_SIZE}) '
       f'{CPL_AT[0].lower() + CPL_AT[1:]} with {w(CPLS_PER)} screws ({MK["cpls"]}) through it into the closer web. Each corner '
       f'cover ({MK["cpc"]}, {CPC_DESC}) {CPC_ON[0].lower() + CPC_ON[1:]}, {CPC_STEP}: {w(CPCS_PER)} screws ({MK["cpcs"]}), '
       f'{CPCS_WHERE[0].lower() + CPCS_WHERE[1:]}. The roll test puts the first rack on the rails, so clear {hps(HP_RACK1)} first. Then put the transfer car right '
       f'across, look that its four fillers are down, and push an empty rack the full length and back on the door lane: no tight spots, and the V wheels on '
       f'the apex all the way. Until the car is there, the rack stops before the first gap, x = {sp(XR_X[0] - V_GAP)}.',
    9: f'Screw the side tracks ({MK["trk"]}) to the wall purlins, x = {sp(WALL["front"][0])} to {sp(TRACK["side_x1"])} in {w(TRK_N)} '
       f'{sp(TRACK["joint"])} lengths a side, and the {TRKF_T:g} front tracks ({MK["trkf"]}) to the x = {sp(NOGX["under front wall"])} noggin, '
       f'{w(TSFA_PER)} wafer-head screws ({MK["tsfa"]}) each. Lay the gasket ({MK["gsk"]}) and stand the panels: side walls loose in their tracks, '
       f'rear track loose on its noggin, and the front wall, the fixed point, in its {TRKF_T:g} track: {w(TSL_FACE)} screws ({MK["tsl"]}) per face '
       f'through the track legs into the panel, only to locate it, because the legs bear on the panel and take the side and rear walls\' drag. '
       f'{FW_UP}. Notch the rear outer insulation '
       f'round the side-track ends, and keep its cladding {REAR_FREE} clear of the floor\'s rear end. Fit the side flashings ({MK["fls"]}) down over '
       f'the open sides of the edge purlin and the base edge purlin to {FL_BELOW:g} below the base frame, screwed to the edge purlin\'s top and bottom '
       f'lips and the base edge purlin\'s bottom lip. On each front piece, {FLS_END[0].lower() + FLS_END[1:]}. Then each apron flashing ({MK["fla"]}): '
       f'{FLA_END[0].lower() + FLA_END[1:]}. The rear '
       f'flashing ({MK["flr"]}) is screwed to the rear closer only and moves with it, so it stops {FL_REAR:g} above the bottom of the frame, '
       f'{FL_REAR_SLAB}. Silicone {F8}. First heat-up after {hps(HP_HEAT)}, in steps up to {HOT_C} °C, as the manual gives them. '
       f'{hps(HP_RACKS)[0].upper() + hps(HP_RACKS)[1:]} before loading racks.',
}
assert sorted(body) == list(range(1, len(PH) + 1)), "one build step per phase in parts.PHASES"
body[PH_RIVNUT] += " " + RIVNUTS


def phase_step(i):
    """Phase i's build step: the hold points to clear before it, the work, then the phase's site rules word for word."""
    pre = "".join(f"{h} " for h in HP_PHASE.get(i, []))
    rules = " ".join(html.escape(r, quote=False) for ph, r in RULES if ph == i)
    return pre + body[i] + (f" <b>Watch out.</b> {rules}" if rules else "")


steps = [shop] + [(PH[i - 1] + ".", phase_step(i)) for i in range(1, len(PH) + 1)]
build = ('<section aria-labelledby="h-build">\n  <h2 id="h-build">Build order <span class="ref">Phases as in the construction manual PDF, with full steps '
         'and checks</span></h2>\n  <ol class="steps" style="counter-reset:s -1">\n'
         + "\n".join(f"    <li><span><b>{a}</b> {b}</span></li>" for a, b in steps) + "\n  </ol>\n</section>")
sub(r'<section aria-labelledby="h-build">.*?</section>', nb(build))

checks = [(f'Hold point {k} · {e(when)}.', html.escape(txt, quote=False)) for k, when, txt in HOLDS]   # word for word, as parts.holds() gives them
checks.append(('Getting racks to the oven.', f'Rail tops end up about {Z_V:.0f} above the packs: measure the first rail. The racks reach the apron '
               f'rails off the booth floor, which is not in this design: {hps(HP_OWNER)} gives how it meets the apron rails, and {hps(HP_RACK1)} what must '
               f'be in place before the first rack goes on.'))
conf = ('<section aria-labelledby="h-confirm">\n  <h2 id="h-confirm">Confirm before you build <span class="ref">Hold points stop the job until answered</span></h2>\n'
        '  <ul class="checks">\n' + "\n".join(f"    <li><span><b>{a}</b> {b}</span></li>" for a, b in checks) + "\n  </ul>\n</section>")
sub(r'<section aria-labelledby="h-confirm">.*?</section>', nb(conf))

# ------------------------------------------------------------------ image prompts
P1 = (f'Isometric technical cutaway illustration of an insulated steel floor platform for a large industrial box oven, {(X1 - X0) / 1000:g} m long and '
      f'{2 * EDGE / 1000:g} m wide, on a concrete factory floor. The layers are revealed in steps from the far end toward the near end: first '
      f'{n("cp")} galvanised C-section cross purlins about every {PITCH} mm on small steel packs, between {w(N_BEP)} C-section edge members, bolted together at the '
      f'corners with angle brackets; then {w(N_TOP)} galvanised C-section purlins running lengthwise straight on top of them, joined to the cross purlins by '
      'small bolted angle cleats at the crossings; then thin galvanised steel strips laid in the bays between those purlins; then short C-section noggins '
      f'across the ends; then dense yellow rock-wool slab insulation {INS_T} mm thick filling between the purlins up to their tops; then loose galvanised '
      'steel floor pans lying on it. '
      'Two red steel rails run the full length, one an angle set apex up and one a flat bar, crossed by four flat bars, stop at the door line, '
      'and carry on as short separate rails across a smooth steel apron outside the open double doors. Semi-transparent outline of the oven\'s '
      'insulated wall panels standing on the side purlins. Clean engineering-manual illustration style, white background, crisp dark linework, flat muted '
      'colours, soft shadows, no text, no labels.')
P2 = (f'Photorealistic render of a large galvanised-steel powder-coating box oven inside a clean industrial workshop, raised about {round(Z_PAN + SHIM, -1):.0f} mm '
      'off the concrete floor on a steel platform, with thick insulated walls clad in galvanised sheet. The front double doors are open, showing a smooth '
      f'galvanised floor inside with two red steel rails, one V and one flat, running from the back of the oven to the door line and on across a short steel apron. '
      'A heavy wheeled cantilever rack loaded with long powder-coated products is rolling out on the rails. The platform edge is a neat folded galvanised '
      'flashing over C-section steel purlins. Overhead LED high-bay lighting, wide-angle eye-level shot, realistic materials, sharp detail.')
sub(r'<pre id="p1">.*?</pre>', f'<pre id="p1">{e(P1)}</pre>')
sub(r'<pre id="p2">.*?</pre>', f'<pre id="p2">{e(P2)}</pre>')

# ------------------------------------------------------------------ 3D section, styles, scripts
sec3d = open(os.path.join(ROOT, "viewer", "section-3d.html")).read().strip()
_cuts = len(re.findall(r'id="v3d-cut[xyz]"', sec3d))
sec3d = sec3d.replace("and the two cuts to look inside", f"and the {w(_cuts)} cuts to look inside")   # the viewer has a cut across, along and in height
sub(r'<section aria-labelledby="h-3d">.*?</section>', sec3d)

css = []
for rule in P["style"].split("}"):
    if "{" not in rule:
        continue
    sel, body = rule.split("{", 1)
    css.append(",".join("svg.pl " + x.strip() for x in sel.split(",") if x.strip()) + "{" + body.strip() + "}")
gen = ("\n\n.draft{border:1.5px solid var(--accent);padding:12px 16px;font-size:15px;max-width:none}\n.nw{white-space:nowrap}\nol.plain{margin:0;padding-left:22px;display:grid;gap:8px;font-size:15px;max-width:80ch}\nfigure.wide{grid-column:1/-1}\n.details figure{align-content:start}\n"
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
    assert bad not in page.replace("rack rev B", "rack"), bad

# Text that rev H replaced (rev G's hot-rolled frame, welded studs, lock nuts, slab fixings and the full sheet under the purlins, and the
# first rev H draft's edge cleats and strips under the purlins), plus older regressions. Each pattern is written so the current wording
# can't trip it: "no grout" / "too thin to grout", "2 × 45°" (rail-head chamfer), "the 45° groove", "not screwed to C21", and "no anchors"
# (the model's base frame view says it). Otherwise the documents say "nothing is fixed to the slab", never "anchored".
STALE = [
    # rev G parts and words that rev H replaced
    (r"(?i:\bI-beams?\b)|\b125 [×x] 125\b|\bbeams? out to out\b|(?i:\bbeam (?:packs?|flanges?|webs?|tops?)\b)", "C220 cross purlins on packs"),
    (r"\bPFCs?\b|(?i:\bhot-rolled (?:125 )?channels?\b)", "C220 cross purlins"),
    (r"\bC200(?:19|24)?\b|\bC2001\d\b|\bC2002\d\b", f"{SEC} off the {GIRTH} coil"),
    (r"(?i)\block[- ]?nuts?\b|\ball-metal lock|\bnyl?ocs?\b|\bnyl?ocks?\b", f"{BOLT} with normal nuts, done up tight"),
    (r"(?i)\bstuds?\b|\bset ?screws?\b|\bstud lines?\b", "crossing cleats bolted through the punched holes"),
    (r"(?i)(?<!no )\banchor(?:s|ed|ing)?\b|\banchor (?:cleats?|tabs?|packs?|bolts?)\b|\btabs? butt welded\b|\bchemical\b"
     r"|\bresin\b|\bM12\b|\bdepth stop\b|\b600 ±3\b|\b110 deep\b", "nothing fixed to the slab: the weight holds the floor on its packs"),
    (r"(?i)\bsnugged\b|\bsnug,? then\b", "every nut tight; sliding bolts on a sleeve"),
    (r"(?i)\bsheets? (?:goes |go |laid )?under the (?:top |rail )?purlins\b|\bstrips? under the (?:top |rail )?purlins\b|\bunder-?sheet\b"
     r"|\bfull (?:1\.2 )?(?:mm )?(?:galv )?sheet\b|\bS2a?\b", "strips only in the bays between the top purlins"),
    (r"(?i)\blap stitch|\bfiller strips?\b|\bsheet holes?\b|\bstep drill\b|\bdrilled \d+ where each stud", "strips with no holes"),
    (r"\b1 ?250 / 1 ?115\b", "strips between the top purlins"),
    (r"\b(?:F2|F3d|F4|F7a|A11)\b", "only the marks on the cutting list (CUT, SHEET, FIX, INSUL)"),
    (r"\bM10 [×x] 30\b", "edge purlins screwed down to the base edge purlins"),
    (r"(?i)rail tops? (?:about )?38\d\b|\b385 to 387\b|\b(?:floor|pans?)\b[^.;]{0,30}\b332\b", f"pans {Z_PAN:.0f}, rail top about {Z_V:.0f}"),
    (r"\b16 [×x] 46\b|(?i:\bround 16 holes?\b)", f"round {HOLE} holes at {FIXED}, {an(CL_SLIDE['slot_w'])} {CL_SLIDE['slot_w']} slot from {SLIDE0}"),
    (r"(?i)\brev\.? ?G\b|\bREV_G\b", f"rev {REV}; the rise is 'than the last drawings'"),
    # the first rev H draft, which the final rev H changed
    (r"(?i)\bedge cleats?\b", f"full-height edge brackets ({MK['ecl']})"),
    (r"(?i)\bcleat lines?\b|\bstands? in an? \d+(?:\.\d)? gap\b|\b0\.5 under the next\b|\b1\.5 (?:short|clear) of the cleats?\b",
     f"strips stop {STRIP_GAP} clear of the lips and the cleats"),
    (r"(?i)\bstrips?\b[^.;]{0,40}\bbefore the (?:top |rail )?purlins\b|\blengthwise on the strips\b"
     r"|\bpurlins? (?:\w+ )?(?:bears?|sits?|stands?|rests?|lies?|runs?) (?:\w+ ){0,2}on the strips?\b"
     r"|\b(?:lay|laid) (?:each|the|all) (?:\w+ ){0,2}purlins? on the strips?\b|\ball \d+ noggins on the strips\b",
     "strips laid after the top purlins; the purlins sit straight on the cross purlins"),
    (r"(?i)\b[45] to 6 kW\b", "no heat-loss figure the model does not give"),
    # older regressions that must stay out
    (r"(?i)(?<!no )(?<!to )\bgrout", "steel packs, no grout"),
    (r"\bM10 [×x] 35\b", f"{M10} base-plate bolts"),
    (r"(?<![×x] )\b45 ?°(?!C| groove)|\b45 deg\b|(?i:angled (?:gap|cut))", "a square door joint (2 × 45° is the rail-head chamfer only)"),
    (r"(?i)\brunners?\b|\bbase plates?\b|\bchequer plate apron\b|\bcover strips?\b", "rev L rails: bar, packers, channel"),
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
    (r"\b12-24 [×x] 2[02](?![\d\-–])|#4 point", f"F3c {fsize('F3c')} hex, #5 point"),
    (r"(?i)\bfloor moves (?:about )?2[01]\b|\bmoves about 2[01] at the rear", "oven and floor move 10 to 20 relative to each other at the rear wall"),
    (r"(?i)\bcan(?:'|’)?t lift\b|\bcannot lift\b", "sliding bolts tight on a sleeve"),
]
# Text the design review of rev H replaced: the air gap under the pans, the short sleeves and slot, the top purlins bolted before the strips,
# walking on the purlins, the old rear clearance and the old end-stop force. Page text must be clear of these; a hit in the model's own text
# (parts.js) is only reported, because parts.py is not this script's to change.
STALE_REVIEW = [
    (r"(?i)\bstill air\b|\b\d+ of (?:still )?air\b|\bair (?:gap|space) under the pans\b", "the wool fills right up to the pans"),
    (r"(?i)\bsleeves?\b[^.;]{0,60}\b6\.5\b|\b6\.5 long\b|\b50 to 82\b|\b4 from the heel\b",
     f"sleeves {SLEEVE_X['L']:g} long, bolt centres {SLOT} from the heel"),
    (r"(?i)\bwalk on the purlins\b", "crawl boards spanning at least two top purlins"),
    (r"(?i)\b25 clear (?:behind|of the floor)|\bkeep (?:everything )?(?:at least )?25 clear\b", f"keep {REAR_FREE} clear behind x = {sp(X1)}"),
    (r"(?i)\b10 kN per stop\b|\bat least 10 kN\b", f"{BUFFER}, as the engineer's hold point says"),
    (r"(?i)\bbolt them through their lower punched holes\b", "top purlins set against leg B in phase 3, bolted after the strips in phase 4"),
    # the final model: no clamps on the top purlins, a datum spot instead of the highest one, your runway instead of a ramp, the threshold
    # covers in chequer plate, a PTFE door skirt, bearing stiffeners, the 2.5 front track and the apron rails, which run hot
    (r"(?i)\bG-?clamps?\b|\b(?:clamped|clamp them) (?:at|to (?:their|the|its) cleats?)\b|\bonly clamped\b|\bpurlins (?:on|in place), clamped\b"
     r"|\btake the (?:G-)?clamps off\b|\bclamped (?:in place )?(?:while|until) the strips\b|\bonce the top purlins are clamped\b",
     f"no clamps: phase 3 sets each top purlin against leg B, phase 4 bolts it after the strips"),
    (r"(?i)\bon the highest spot\b|\bat its highest spot\b", f"a {SHIM:g} pack at the datum spot, from the slab survey"),
    (r"(?i)\bor a ramp\b|\bramp outside\b", f"your runway ({hps(HP_OWNER)})"),
    (r"\bS5b\b|(?i:\b3 ?mm threshold covers?\b|\bthreshold covers?\b[^.;]{0,80}\btwo screws\b)", f"threshold covers {MK['tcv']} in {TC_PLATE}"),
    (r"(?i)\bsilicone-coated\b", "a PTFE-coated glass-fibre skirt, never silicone"),
    (r"(?i)\bspreader(?: plates?| bars?)?\b|\bbacking plates?\b", f"bearing stiffeners ({MK['bsl']}) at the rail purlins' front ends"),
    (r"(?i)\b16 track(?:-leg)? screws\b", f"{TSFA_PER} {MK['tsfa']} per front track into the noggin, {TSL_FACE} {MK['tsl']} per face only to locate the panel"),
    (r"(?i)\bcold (?:apron )?(?:rails?|base plates?|plates?|runners?|rail assembl(?:y|ies))\b", f"apron rails ({MK['vrc']} on {MK['bpc']}): they run hot"),
]
PLACEHOLDER = re.compile(r"\{[A-Za-z_][\w\[\]'\"() +\-*/.]*(?::[^{}]*)?\}")   # an f-string field that was never filled in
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


model_parts = flat("\n".join(strings(json.loads(pjs.strip()[len("window.OVEN_PARTS="):].rstrip(";")))))   # parts.js text, decoded
model = model_parts + "\n" + vjs                                         # and the viewer's own text
plans_txt = words("\n".join(FROM_PLANS))                                # drawings, tables and notes from plans.json
stale_plans, stale = [], []
for pat, instead in STALE:
    for name, s in (("page text", own), ("model data (parts.js / viewer.js)", model)):
        stale += [f"out-of-date text in the {name}: ...{ctx(s, m)}... (rev {REV}: {instead})" for m in re.finditer(pat, s)]
    hits = list(re.finditer(pat, plans_txt))
    if hits:
        stale_plans.append(f"out-of-date text, {len(hits)} × ...{ctx(plans_txt, hits[0])}... (rev {REV}: {instead})")
model_warn = []                                                          # problems in parts.py's own text: reported, not fixed here
for pat, instead in STALE_REVIEW:
    stale += [f"out-of-date text in the page text: ...{ctx(own, m)}... (rev {REV}: {instead})" for m in re.finditer(pat, own)]
    model_warn += [f"out-of-date text: ...{ctx(model_parts, m)}... (now: {instead})" for m in re.finditer(pat, model_parts)]
    hits = list(re.finditer(pat, plans_txt))
    if hits:
        stale_plans.append(f"out-of-date text, {len(hits)} × ...{ctx(plans_txt, hits[0])}... (rev {REV}: {instead})")
stale += [f"an unfilled placeholder in the page text: ...{ctx(own, m)}..." for m in PLACEHOLDER.finditer(own)]
model_warn += [f"an unfilled placeholder (f-string without its f?): ...{ctx(model_parts, m)}..." for m in PLACEHOLDER.finditer(model_parts)]
assert not stale, "\n".join(stale)
# the hold points go on the page word for word, and each site rule in its phase's build step
for k, when, txt in HOLDS:
    assert f"Hold point {k} · {when}." in own and re.sub(r"\s+", " ", txt) in own, f"hold point {k} is not on the page word for word"
build_txt = words(t[t.index('<section aria-labelledby="h-build">'):t.index("</section>", t.index('<section aria-labelledby="h-build">'))])
for ph, rule in RULES:
    assert re.sub(r"\s+", " ", rule) in build_txt, f"the phase {ph} site rule is not in the build order word for word"
# every hold point is named in the build order, where the work stops for it
_named = {int(k) for m in re.finditer(r"[Hh]old points? (\d+(?:(?:, | and )\d+)*)", build_txt) for k in re.findall(r"\d+", m.group(1))}
assert _named == {k for k, _, _ in HOLDS}, f"hold points missing from the build order: {sorted({k for k, _, _ in HOLDS} - _named)}"
for key, sk in (("cut", "CUT"), ("sheet", "SHEET"), ("insul", "INSUL"), ("fix", "FIX"), ("order", "ORDER"), ("tools", "TOOLS")):
    if P.get(key) != [list(r) for r in S[sk]]:
        stale_plans.append(f"the {key} table is not what parts.py gives now: run python3 plans.py . first")
if P.get("holds") and [list(h) for h in P["holds"]] != [list(h) for h in HOLDS]:
    stale_plans.append("the hold points are not what parts.holds() gives now: run python3 plans.py . first")
if P.get("rules") is not None and [list(r) for r in P["rules"]] != [list(r) for r in RULES]:
    stale_plans.append("the site rules are not what parts.site_rules() gives now: run python3 plans.py . first")
if P.get("phases") and P["phases"] != PH:
    stale_plans.append("the phases are not parts.PHASES: run python3 plans.py . first")
for msg in model_warn:
    print("WARNING model text (parts.py, shown in the 3D model's part notes and joint cards):", msg)
for msg in stale_plans:
    print("WARNING plans.json:", msg)
assert not (stale_plans and os.environ.get("STRICT")), "plans.json is stale (STRICT=1)"
open(F, "w").write(t)
print("page", len(t), "bytes,", t.count("<script"), "scripts,", len(DB.parts), "parts")
