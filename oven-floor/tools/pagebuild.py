"""Rebuild oven-floor-platform.html in place from plans.json, the parts model and the viewer sources.
Safe to run again: every generated block is replaced, never appended.
Usage (from oven-floor/):  python3 plans.py . && python3 tools/pagebuild.py
  DRAFT=1   adds the draft banner under the header.
  STRICT=1  also fails when plans.json still carries out-of-date text or stale tables (normally that is only reported: plans.py owns it).
Every number and count in the page text comes from geom.py and parts.py (build(), schedules(), holds(), PHASES), never typed here.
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
CNT = {T["key"]: T["count"] for T in DB.types}
MK = {T["key"]: T["mk"] for T in DB.types}
PHASE_OF = {T["key"]: T["ph"] for T in DB.types}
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
TRAVEL = CL_SLIDE["c1"] - CL_SLIDE["cold"]                               # 28 free toward the rear
BEHIND = CL_SLIDE["cold"] - CL_SLIDE["c0"]                               # 4 from the heel end, cold
HW = round(2 * M16["hw_r"])                                              # 50 OD washer under the sliding bolt heads
SLV = f"{SLEEVE_X['od']:g} × {(SLEEVE_X['od'] - SLEEVE_X['id']) / 2:g}"  # 26.9 × 3.2 tube
SLV_OVER = SLEEVE_X["L"] - CL["t"]                                       # sleeve 0.5 longer than the cleat is thick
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
# insulation
INS = {r[0]: r for r in S["INSUL"]}
SOFT = str(INS["N2"][2]).replace("m2", "m²")
SLABS = INS["N1"][2]
WASTE = found(r"plus (\d+ ?%) cutting waste", INS["N1"][3], 1)
INS_T = round(Z_W1 - Z_W0)                                               # 200 of slab
LAYERS = sum(1 for k in CNT if re.fullmatch(r"wool\d", k))               # in two layers
assert LAYERS * SLAB["T"] == INS_T, "slab layers do not fill the insulation depth"
GAP_W = round(Z_P - Z_ST)                                                # 219 between the strips and the purlin tops
AIR = round(Z_P - Z_W1)                                                  # about 19 of still air under the pans
STAGGER = SLAB["L"] // 2                                                 # layer 2 joints 600 off layer 1
OUTER_T = int(found(r"(\d+) mm", DB.types[DB.tix["outer"]]["n"], 1))     # 200 of outer insulation on the walls and roof (yours, later)
# levels and the rise since the last drawings
RISE = round(Z_PAN - parts.REV_G_PAN)                                    # about 111
FL_BELOW = FLASH["down"] - Z_P                                           # flashings run to 2 below the base frame
# packs, as placed
_pk = [(p["l"].startswith("Pack under the base edge"), abs(round((p["b"][0][2] + p["b"][0][3]) / 2, 1))) for p in of("shim")]
PK_CP = sorted({y for e_, y in _pk if not e_})                           # 235, 1 235, 1 915
PK_BE = sorted({y for e_, y in _pk if e_})                               # 2 137.5, flush with the platform edge
PACK_SPOTS = (f'{sum(1 for e_, _ in _pk if not e_)} under the cross purlins at y = {joined([f"±{sp(y)}" for y in PK_CP])}, and '
              f'{sum(1 for e_, _ in _pk if e_)} under the base edge purlins at {joined([f"±{sp(y)}" for y in PK_BE])}, flush with the platform edge')
PLATES = joined([f"{v:g}" for v in PACK_PLATES])                         # 1, 2, 5 and 10
F7 = FIXD["F7"][3]
MAX_PLATES = int(found(r"[Aa]t most (\d+) plates", F7, 1))               # at most 3 plates a pack
PLUS = found(r"plus (\d+ ?%)", F7, 1)                                    # order the plates plus 15 %
MIN_PACK = int(found(r"every size from (\d+) to", parts.CONNS[0]["check"], 1))   # the thinnest pack the plates make
GRIND = SHIM - MIN_PACK                                                  # grind spots more than 4 above the datum
DIAG = sp(round(math.hypot(X1 - X0, 2 * EDGE)))                          # 12 764
# expansion: the top purlins grow rearward from the fixed cleats, as the model's sliding-crossing card says it
CONN = {c["id"]: c for c in parts.CONNS}
GROW = found(r"about \d+ at C\d+ at \d+ °C", CONN["slide"]["check"])    # 'about 22 at C20 at 180 °C'
HOT_C = int(found(r"at (\d+) °C$", GROW, 1))                             # the running temperature
COLD_LO = int(found(r"At (\d+) to \d+ °C", CONN["slide"]["check"], 1))  # the coldest the sliding bolts are set at
ALPHA = 12e-6                                                            # steel, per °C
RACK_GROW = round(ALPHA * (HOT_C - COLD_LO) * GAUGE)                     # a hot rack grows about 2 across its wheels
FLOAT = RACK_GROW + 1                                                    # so give the wheels on one side about 3 of side float
RDM_T = found(r"RDM's drawing says ([\d–-]+) °C", next(h[2] for h in HOLDS if "heat-up" in h[1]), 1)   # what RDM's drawing rates the oven for
LEVEL_TOL = found(r"Level the cross purlin tops to (±\d+ over \d+ m)", CONN["cross"]["check"], 1)
SS_PITCH = found(r"at most \d+ apart across each strip", CONN["strip"]["check"])
SS_JOINT = found(r"one row \d+ each side of a joint", CONN["strip"]["check"])
# rails, end stops, pans, chequer plate
VR_SEC = found(r"\d+ × \d+ × \d+ angle", DB.types[DB.tix["vr"]]["n"])    # 50 × 50 × 6 angle
M10 = fsize("F5")                                                        # M10 × 40
RIVNUT = found(r"M\d+ steel rivnut", FIXD["F5"][1])                      # M10 steel rivnut
THREADLOCK = found(r"high-temperature threadlocker \(\d+ C or more\), about \d+ Nm", FIXD["F5"][3]).replace(" C ", " °C ")
SLOT_CENTRE = found(r"within ±[\d.]+ of its slot centre", DB.types[DB.tix["rns"]]["note"]).replace("its", "the")
COLD_T = found(r"At (\d+ to \d+ °C)", DB.types[DB.tix["cslot"]]["note"], 1)   # 10 to 25 °C: where the bolts are set
DOOR_GAP, SPLICE = HOT0 - COLD1, HOT_SPLICE[1] - HOT_SPLICE[0]           # 15, 12
_rn = next(c for c in of("rn")[0]["c"] if c[7] == "wash")                # the spacer on a rivnut
SPACER_CLEAR = PAN_GAP_B - BASE_BOLT_Y - _rn[4]                          # bolt-side pan edge clear of the spacer
PAN_X, _a = [], PANX0                                                    # pan pieces along each run, as parts.build() lays them
while True:
    _b = min(_a + PAN_L, PANX1)
    PAN_X.append((_a, _b))
    if _b >= PANX1:
        break
    _a = _b - PAN_LAP
PAN_MID = PANS[1][1] - PANS[1][0]                                        # S3/S4 852 wide
PAN_OUTW = PAN_OUT - (VR[-1] + PAN_GAP_B)                                # outer pans 616 + 80 up
TONGUE = PAN_NOTCH["y"] - (VR[-1] + PAN_GAP_B)                           # S5a tongue 214
# wall base
TRK_PAST = TRACK["side_x1"] - WALL["rear"][1]                            # side tracks run 50 past the rear wall
TRK_N = round(TRACK["side_x1"] / TRACK["joint"])                         # two lengths a side
GSK_W = WALL["side"][1] - WALL["side"][0]                                # 50 gasket under the 50 panels
MOVE = found(r"At the rear wall the oven and the floor move [^.]*\.", next(c for c in parts.CONNS if c["id"] == "rear-wall")["check"])
F8 = FIXD["F8"][3][0].lower() + FIXD["F8"][3][1:]                        # where silicone goes, and where it never goes
OVEN = (WALL["rear"][1] - WALL["front"][0], 2 * WALL["side"][1])         # 11 100 × 3 900 outside
OVEN_IN = (WALL["rear"][0] - WALL["front"][1], 2 * WALL["side"][0], WALL["H"])   # 11 000 × 3 800 × 2 500 inside
# coil and order
_coil = next(r for r in S["ORDER"] if "coil" in r[0] and r[0].rstrip().endswith(", m"))
COIL_M = _coil[1]
COIL_KG = next(r for r in S["ORDER"] if "coil, kg" in r[0])[1]
SPARE = found(r"a (\d+ m) spare", _coil[0], 1)
WHEEL = found(r"about [\d.]+ t per wheel", HOLDS[-1][2])                 # 'about 1 t per wheel', as the hold points say it
PH = parts.PHASES


# hold points: the page refers to them by what they hold up, so a renumbered list still reads right
def hp(*keys):
    ks = [k for k, when, _ in HOLDS if any(x in when for x in keys)]
    assert ks, f"no hold point for {keys}"
    return ks


def hps(ks):
    return ("hold point " if len(ks) == 1 else "hold points ") + joined([str(k) for k in ks])


HP_PUNCH = hp("rolled and punched", "roll the purlins")                  # 1 and 5
HP_ORDER = hp("ordering")                                                # 4
HP_HEAT = hp("heat-up")                                                  # 3
HP_RACKS = hp("loading racks")                                           # 5
HP_ENG = hp("engineer")                                                  # 5
HP_RDM = hp("RDM doors")                                                 # 2
HP_PHASE = {}                                                            # phase -> the hold points to clear before it
for _k, _when, _ in HOLDS:
    _m = re.search(r",? before phase (\d+)$", _when)
    if _m:
        HP_PHASE.setdefault(int(_m.group(1)), []).append(f"Hold point {_k} first ({_when[:_m.start()]}).")
PH_RIVNUT = PHASE_OF["lp"]                                               # the rivnuts go in once the rail purlins are on (phase 3)

# ------------------------------------------------------------------ header
lede = (f'<p class="lede">An insulated all-steel floor for the powder-coating oven, good for {HOT_C} °C. Rev {REV} builds the whole frame from one section '
        f'rolled and punched on your own machine: {SEC}, holed for {BOLT}. {n("cp")} cross purlins and {w(N_BEP)} base edge purlins sit on steel packs on the slab. '
        f'{w(N_TOP).capitalize()} top purlins run along the oven straight on top of them: the {w(n("lp", "wp"))} rail and wall purlins are bolted to the cross purlins '
        f'through angle cleats, and the {w(n("ep"))} edge purlins are screwed down to the base edge purlins. Every frame bolt is {BOLT} with a normal nut, done up tight, '
        f'and nothing on the frame is welded. {SHEET_T:g} mm strips between the top purlins close the underside, {INS_T} mm of rockwool fills between them, and the '
        f'purlins carry the walls and the {RAILS} V rails. Nothing is fixed to the slab: the weight of the floor and the oven holds it on its packs. '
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
      <dt>Floor insulation</dt><dd>{INS_T} mm rockwool</dd>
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
         f'through each leg: {N_ECL} brackets. The frame sits on {n("shim")} steel packs, no grout. Nothing is fixed to the slab: the weight of the floor and the '
         'oven holds it.'),
    card("Crossing cleats", "A bolted angle at every crossing",
         'The top purlins sit straight on the cross purlins, with no plate between. Your punch puts the holes in the webs only, so each rail and wall purlin '
         f'meets each cross purlin from C1 to {LAST_CL} at an angle cleat in the corner, on the outside faces of both webs: {N_CLEAT} cleats, {CL["H"]} long. '
         f'Leg A bolts to the cross purlin\'s upper hole, leg B to the top purlin\'s lower hole: {w(PER_LEG)} {BOLT} × {BOLT_L} each leg, {w(WASHERS)} washers and a normal nut, '
         f'done up tight. Leg A is cut away above {CL_CUT:g} so the strips pass over it. The {n("xcf")} fixed cleats ({MK["xcf"]}) at {FIXED} are '
         f'{CL_FIX_SIZE} with round holes; the other {n("xcs")} ({MK["xcs"]}) are {CL_SLIDE_SIZE} with a slot (see Expansion). The edge purlins have no cleats.'),
    card("Purlin frame", f"C{PD} top purlins carry the rails and walls",
         f'{w(N_TOP).capitalize()} top purlins of the same C{PD} run lengthwise, straight on the cross purlins: {w(n("lp"))} rail purlins ({MK["lp"]}), '
         f'{ROLE_L["rail"]} long, with their webs right under the rails (y = {RAIL_Y}); {w(n("wp"))} wall purlins ({MK["wp"]}) under the side walls (±{WALL_Y}); '
         f'and {w(n("ep"))} edge purlins ({MK["ep"]}, ±{EDGE_Y}) with no holes, turned open side out and sitting web over web on the base edge purlins, '
         f'screwed down every {EPS_PITCH}. The wall and edge purlins are {ROLE_L["wall"]} long; the side flashing covers the open sides. {n("nog")} noggins '
         f'({MK["nog"]}) close the ends and carry the front and rear walls, coped past the purlin lips and cleated. Their tops are flush with the purlins, '
         f'except the rear closer, which sits on the strips over C{CN}, {SHEET_T:g} higher.'),
    card("Strips", f"{SHEET_T:g} mm strips between the top purlins",
         f'{n("strip")} strips of {SHEET_T:g} galv ({MK["strip"]}), {w(STRIP_N)} across, one in each bay between the top purlins, laid on the cross purlins '
         f'after the purlins: {STRIP_W} wide, cut from {STRIP_SHEETS} sheets of {SHEET_SIZE}. Each stops {STRIP_GAP} clear of a purlin\'s lips and of the '
         f'crossing cleats, so nothing needs a hole or a notch. End joints land on the {JOINTS} flanges. {n("ss")} low wafer-head screws hold them down. '
         f'The strips only carry the rockwool. The noggins at x = {PRESS_X} hang flush with the purlins and push the strip under them down {SHEET_T:g}; '
         f'the rear closer sits on the strips over C{CN}.'),
    card("Insulation", "Soft roll in the Cs, rigid slab between",
         f'The rigid slab won\'t go past the purlin lips, so every C is packed with soft stone-wool roll first ({MK["soft"]}, {e(SOFT)}), cut round the nuts and '
         f'stiffeners. Then {w(LAYERS)} {SLAB["T"]} layers of {sp(SLAB["L"])} × {SLAB["W"]} slab ({MK["wool1"]}) are cut square to fit between the purlins on the '
         f'strips, joints staggered {STAGGER}, layer 1 notched round each cleat: {e(SLABS)}, which includes {WASTE} for cutting. They fill {INS_T} of the '
         f'{GAP_W} between the strips and the purlin tops, so about {AIR} of still air stays under the pans. Never proud of the purlin tops, because a proud '
         'slab lifts the pans. Check with a straightedge across each pair of purlins, shave any proud spot, and never pack slabs up.'),
    card("Rails", f"{RAILS.capitalize()} V rails on bolted base plates",
         f'Each V rail ({MK["vr"]}) is a {VR_SEC}, apex up, stitch-welded in the shop to a {BASE_W} × {BASE_T} base plate ({MK["bp"]}) with a '
         f'{RUNNER["w"]} × {RUNNER["t"]} runner ({MK["run"]}) welded underneath. The runner sits right over the purlin web, so the wheel load goes straight '
         f'down it. The square-cut angle stands on its inner toe corners, so the rail top is about {Z_V:.0f}: measure the first rail. The plate bolts to the '
         f'purlin\'s top flange with {M10} bolts into steel rivnuts, {BASE_BOLT_Y} off the rail line on the flange side, the last one clear of the end stop. '
         f'{an(SPACER).capitalize()} {SPACER} mm spacer on each rivnut leaves {an(RUNNER["t"])} {RUNNER["t"]} slot beside the runner for the loose pan edges. '
         f'The rails break with {an(SPLICE)} {SPLICE} gap at x = {sp(HOT_SPLICE[0])} and a square-cut {DOOR_GAP} gap at the door line. Welded end stops '
         f'({MK["stop"]}) sit at x = {sp(STOP["x"])}, their tops high enough to catch the wheels ({hps(hp("rolled and punched"))}).'),
    card("Expansion", f"Fixed at {FIXED}, sliding from {SLIDE0}",
         f'The top purlins run hot and grow lengthwise toward the rear: {GROW}. The base frame sits under the insulation '
         f'and stays cold. Each rail purlin is held at {FIXED} and each wall purlin at {FIX_WALL} (they start at x = {sp(ROLE_X["wall"])}): round holes, nuts '
         f'tight, both cold and in front of the door line. From {SLIDE0} to {LAST_CL} leg B has {an(CL_SLIDE["slot_w"])} {CL_SLIDE["slot_w"]} slot. A short '
         f'sleeve ({MK["slv"]}, {SLV} tube, {SLEEVE_X["L"]:g} long) stands in the slot on the purlin web, {SLV_OVER:g} longer than the cleat is thick, with a '
         f'{HW} OD washer under the bolt head: the nut goes up tight on the sleeve and the cleat still slides. Cold, the bolt sits {BEHIND} from the heel end of '
         f'the slot and moves away from it as the purlin grows, with {TRAVEL} available. C{CN} has no cleats: the purlins just rest on it. The edge purlins '
         'stay cold, screwed down; the rear closer has no cleats at them and slides past. The hot base plates slide on their bolts too, and the rear closer '
         f'moves with the purlins: keep {REAR_FREE} clear behind x = {sp(X1)}. The pans are loose. Give the V wheels on one side of each rack about {FLOAT} mm '
         f'of side float: a hot rack grows about {RACK_GROW} mm across a {GAUGE / 1000:g} m wheel spacing.'),
    card("Oven walls", "Walls stand in a track on a gasket",
         f'The wall panels stand on {GSK_W} × {GASKET} glass-fibre gasket ({MK["gsk"]}) in a {TRACK["t"]:g} galv U track ({MK["trk"]}), {TRACK["inside"]} '
         f'inside. The side tracks are screwed to the wall purlins and run {TRK_PAST} past the rear wall, to x = {sp(TRACK["side_x1"])}. The side panels stand '
         f'loose in them, so the side walls and the floor can slide past each other. {MOVE} The front wall is screwed to its track on the '
         f'x = {sp(NOGX["under front wall"])} noggin: that is the oven\'s fixed point, where the floor hardly moves. The rear track sits loose on the '
         f'x = {sp(NOGX["under rear wall"])} noggin, screwed to the rear panel only. Galv flashings close the side and rear edges, down over the open sides of '
         f'the edge purlin and the base edge purlin to {FL_BELOW:g} below the base frame. No silicone inside the oven or between the pans and the walls.'),
    card("Trade-off · heat", "Heat runs down the purlin webs",
         f'The top purlin webs cross the full {INS_T} of insulation and sit straight on the cross purlins, steel on steel, so some heat runs down them from '
         f'the pans into the base frame. The thin {PT:g} webs limit it. The cross purlins, the packs and the slab under them will run warm, which is fine for '
         'the steel and the concrete.'),
    card("Wheel loads", f"Good to {WHEEL}",
         f'The wheel load goes from the rail and its runner straight down the {PT:g} web of a rail purlin, through its bottom flange onto the top flange of '
         'the cross purlin under it, and down that web to the pack under the crossing. There is no plate between them, so the thin webs and flanges at the '
         f'crossings are the limit. The continuous {BASE_W} × {BASE_T} base plate spreads the load between cross purlins. My rough check allows {WHEEL}; the '
         f'engineer checks it with your real rack loads before you roll the purlins ({hps(HP_ENG)}). Rack wheels need high-temperature bearings or bronze bushes.'),
]
changed = [
    f'<b>One section for the whole frame, rolled on your own machine.</b> Every purlin is {SEC} off the {GIRTH} × {PT:g} coil: {n("cp")} cross purlins '
    f'({MK["cp"]}), {w(N_BEP)} base edge purlins ({MK["bep"]}), {w(n("lp"))} rail purlins ({MK["lp"]}), {w(n("wp"))} wall purlins ({MK["wp"]}), '
    f'{w(n("ep"))} edge purlins ({MK["ep"]}) and {n("nog")} noggins ({MK["nog"]}): about {COIL_M} m, {sp(COIL_KG)} kg of coil, {SPARE} spare included. '
    f'Your punch puts the holes in: {HOLE} for {BOLT}, in the web only, in pairs {HOLE_IN} in from the top and the bottom ({HOLE_CC} apart). Each cross '
    f'purlin gets hole pairs at y = {HOLES_Y}.',
    f'<b>Bolted, not welded.</b> Every steel joint in the frame is an {BOLT} × {BOLT_L} galv bolt ({GRADE}) with a normal nut, through the punched '
    f'holes: {M16N} in all, all done up tight. Nothing is welded to a purlin: the only welding is shop work on the rail base plates.',
    f'<b>Nothing is fixed to the slab.</b> The floor stays put by its own weight and the oven\'s: friction on its {n("shim")} steel packs, no grout. The '
    f'engineer checks this ({hps(HP_ENG)}).',
    f'<b>Top purlins straight on the cross purlins,</b> with no plate between. A crossing cleat in each corner keeps the purlin in line and holds it down: '
    f'{n("xcf")} fixed ({MK["xcf"]}) at {FIXED_AT}, {n("xcs")} sliding ({MK["xcs"]}) at {SLIDE0} to {LAST_CL}, {w(PER_LEG)} {BOLT} each leg. A sliding cleat has '
    f'{an(CL_SLIDE["slot_w"])} {CL_SLIDE["slot_w"]} slot and a sleeve ({MK["slv"]}), so its bolt is tight and the cleat still slides.',
    f'<b>The edges.</b> A full-height edge bracket ({MK["ecl"]}) joins each cross purlin to a base edge purlin with {w(2 * ECL_BOLTS)} bolts: {N_ECL} '
    f'brackets. The edge purlins ({MK["ep"]}) are turned open side out, sit web over web on the base edge purlins and have no holes: {n("eps")} screws '
    f'({MK["eps"]}) hold them down, {EPS_PER} a side.',
    f'<b>Strips only between the top purlins.</b> The {SHEET_T:g} strips ({MK["strip"]}) go in the {w(STRIP_N)} bays between the top purlins, laid after '
    f'the purlins, with no holes or notches: {n("strip")} strips from {STRIP_SHEETS} sheets.',
    f'<b>The floor is about {RISE} higher than on the last drawings.</b> Pans {Z_PAN:.0f} above the packs ({Z_PAN + SHIM:.0f} above the slab at its highest spot), rail '
    f'tops about {Z_V:.0f}: measure the first rail and send RDM the figure ({hps(HP_RDM)}). The runway or ramp outside goes up by the same.',
    f'<b>About {AIR} of still air under the pans.</b> {w(LAYERS).capitalize()} {SLAB["T"]} layers fill {INS_T} of the {GAP_W} between the strips and the purlin tops. Notch '
    'layer 1 round each crossing cleat.',
    f'<b>Deeper flashings.</b> The side flashings ({MK["fls"]}) now run {FLASH["down"]:.0f} down over the open sides of the edge purlin and the base edge '
    f'purlin, and the rear flashing ({MK["flr"]}) down over C{CN}, both to {FL_BELOW:g} below the base frame. A short apron flashing ({MK["fla"]}) covers '
    f'the base edge purlin in front of the box (x = {sp(X0)} to {sp(XT)}).',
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
    found_, entries = {}, re.split(r"\n    \(", body)[1:]
    for i, ent in enumerate(entries, 1):
        keys = re.findall(r'dwg\("(\w+)"', ent)
        keys += ["notes"] * ("{notes}" in ent) + ["conns"] * ('P["conns"]' in ent) + ["lists"] * ('P["cut"]' in ent or 'P["fix"]' in ent)
        keys += ["packs"] * bool(re.search(r"\+ packs\b", ent)) + ["punch"] * bool(re.search(r"\+ punch\b", ent))
        for k in keys:
            found_.setdefault(k, []).append(f"{i:02d}")
    return found_, len(entries)


def dkey(*alts):
    """The drawing key plans.json uses now (a drawing may have been renamed), or None."""
    return next((k for k in alts if k in D), None)


SHEETS, N_SHEETS = pdf_sheets()
K = dict(frame=dkey("frame", "base"), strips=dkey("sheet", "strips", "strip"), nest=dkey("nest"), purlins=dkey("purlins", "top"), pans=dkey("pans"),
         section=dkey("section"), wall=dkey("wall"), vrail=dkey("vrail"), door=dkey("door"), slide=dkey("slide"), fab=dkey("fab"))
for nm, k in K.items():
    if k is None:
        print(f"WARNING plans.json: no '{nm}' drawing, so the page leaves it out")
USUAL_SHEETS = {"notes": ["01"], "frame": ["02"], "packs": ["02"], "sheet": ["03"], "nest": ["03"], "purlins": ["04"], "pans": ["05"], "section": ["06"],
                "wall": ["06"], "vrail": ["07"], "fab": ["08"], "slide": ["08"], "punch": ["08"], "door": ["09"], "conns": ["10", "11"], "lists": ["12", "13"]}
_need = ["notes", "conns", "lists", "packs", "punch"] + [k for k in K.values() if k]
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


SET_HEAD = P.get("setting_head") or ["Purlin", "Web at y", "Flange points", "Section", "Length", "x range", "Role"]
FAB = heads("fab")
draw = f'''<section aria-labelledby="h-set">
  <h2 id="h-set">Construction drawings <span class="ref">Floor only · same sheets as the PDF</span></h2>
  <p class="note">These are the drawings from the {N_SHEETS}-sheet A3 plan set, rev {REV}, which prints to scale. The PDF also has the notes and levels ({sheet_ref("notes")}), a slab survey table to write your pack levels in ({sheet_ref("packs")}), the punching table ({sheet_ref("punch")}), the connection schedule ({sheet_ref("conns")}) and the cutting lists and stock order ({sheet_ref("lists")}). On this page those are the joint cards under the 3D model and the tables below. On a phone, scroll each drawing sideways.</p>
  {fig("frame", nb(f"The {n('cp')} cross purlins at {PITCH} centres and the {w(N_BEP)} base edge purlins on their {n('shim')} packs, with the {N_ECL} edge brackets that join them."), 980)}
  {fig("strips", nb(f"The {n('strip')} strips of {SHEET_T:g} galv in the {w(STRIP_N)} bays between the top purlins: widths, the end joints on {JOINTS}, the screw rows and where the noggins press the strip down."), 980)}
  {fig("nest", nb(f"How the {n('strip')} strips are cut from {STRIP_SHEETS} sheets of {SHEET_SIZE}."), 980)}
  {fig("purlins", nb(f"The top purlins straight on the cross purlins, the {N_CLEAT} crossing cleats (fixed at {FIXED}), the noggins and the door-post stiffeners. The table gives every purlin line."), 980)}
  {table(SET_HEAD, P["setting"], (1, 4))}
  {fig("pans", nb(f"Loose floor pans and the {RAILS} V rails, with the {SPLICE} gap at x = {sp(HOT_SPLICE[0])} and the square-cut {DOOR_GAP} gap at the door line."), 980)}
  {fig("section", "Every layer of the floor, from the packs on the slab to the rails, with its level.", 900)}
  <div class="details">
    {fig("wall", "Wall purlin and edge purlin, the oven wall standing in its base track on the gasket, and the side flashing down over the open sides of the edge purlin and the base edge purlin.", 620)}
    {fig("vrail", nb(f"V rail on its runner, base plate and rail purlin. All {RAILS} rails are the same."), 620)}
    {fig("door", nb(f"The rail purlin runs straight through the door line; only the rails and base plates are cut. The cleats at {FIXED}, in front of the line, hold the purlins' fixed point."), 620)}
    {fig("slide", nb(f"Every sliding crossing, {SLIDE0} to {LAST_CL}: the sleeve through the slot, the {HW} OD washer under the head and the nut tight on the sleeve."), 300, wmax=440)}
    {fig("fab", nb("Shop details, with every hole and cut: the " + joined(FAB) + "." if FAB else "Shop details, with every hole and cut."), 1000, True)}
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
  <h3>Notes on the drawings</h3>
  {plan('<ol class="plain">' + "".join(f"<li>{keep(x)}</li>" for x in P["notes"]) + "</ol>")}
</section>'''
sub(r'<section aria-labelledby="h-bom">.*?</section>', bom)

# ------------------------------------------------------------------ build order (short form of the manual's phases)
steps = [
    ('Before you start: hold points, then the shop work.',
     f'Settle {hps(HP_PUNCH)} before anything is rolled and punched: the punched holes fix the purlin lines, the wheel size sets the end stops, and the '
     f'engineer signs off the frame. Order to {hps(HP_ORDER)}. Roll and punch on your machine, and punch one of each mark and check it before you run the '
     f'rest: {n("cp")} cross purlins ({MK["cp"]}) {sp(CP_L)} long, all the same, with hole pairs at y = {HOLES_Y}; {w(N_BEP)} base edge purlins '
     f'({MK["bep"]}) {sp(X1 - X0)} long, with hole pairs at every cross purlin; {w(n("lp"))} rail purlins ({MK["lp"]}) {ROLE_L["rail"]} long and '
     f'{w(n("wp"))} wall purlins ({MK["wp"]}) {ROLE_L["wall"]} long, with hole pairs at every crossing; {w(n("ep"))} edge purlins ({MK["ep"]}) '
     f'{ROLE_L["edge"]} long, no holes. The punching table under the cutting list gives every hole. Cut the {N_ECL} edge brackets ({MK["ecl"]}, {ECL_SIZE}, '
     f'{EDGE_CL["L"]} long), the {n("xcf")} fixed cleats ({MK["xcf"]}, {CL_FIX_SIZE}) and {n("xcs")} sliding cleats ({MK["xcs"]}, {CL_SLIDE_SIZE}, slotted), '
     f'each {CL["H"]} long with leg A cut away above {CL_CUT:g}, and the {n("slv")} sleeves ({MK["slv"]}), {SLEEVE_X["L"]:g} long with square ends. Finish '
     f'the base plates now, before phase {PH_RIVNUT}: weld the runners, check them straight, then stitch-weld the V rails and the end stops. Make the '
     'centring slugs for the slotted rivnuts.'),
    (PH[0] + '.',
     f'Door line and centreline on the slab, frame {sp(X1 - X0)} × {sp(2 * EDGE)}, diagonals equal ({DIAG}). Mark the cross purlin webs at '
     f'x = {CP_XS}. Take levels at all {n("shim")} pack spots: {PACK_SPOTS}. The {SHIM} pack goes on the highest spot; grind (diamond cup wheel) any spot '
     f'more than {GRIND} above it. Order the plates by thickness from the survey, plus {PLUS}. Lay the {w(N_BEP)} base edge purlins ({MK["bep"]}) on their '
     f'packs down the outer edges, webs at ±{BEP_Y}, open side out. Stand each cross purlin on its packs between them, {BEP_GAP:g} short of their webs: C1 to '
     f'C{CN - 1} open toward the door, C{CN} turned round flush with the rear. Tape every web from the front with one tape, and level '
     f'the tops to {LEVEL_TOL}: at most {MAX_PLATES} plates of {PLATES}, thickest on top, no grout. Square the frame, then bolt on the '
     f'{N_ECL} edge brackets ({MK["ecl"]}): {w(ECL_BOLTS)} {BOLT}s through each leg and both punched holes, nuts tight. Nothing is fixed to the slab.'),
    (PH[1] + '.',
     'Run a string line along each rail and wall purlin line. Bolt each cleat\'s leg A to the cross purlin through its upper punched hole: head on the '
     'cleat, washer and nut inside the C from the bay in front. Set every leg B to the string line, its outer face on the purlin\'s web line, then tighten. '
     f'Fixed cleats ({MK["xcf"]}) at {FIXED_AT}; sliding cleats ({MK["xcs"]}) from {SLIDE0} to {LAST_CL}, slot along the purlin. None on C{CN}, and none for '
     'the edge purlins.'),
    (PH[2] + '.',
     f'Lay the {w(n("lp"))} rail purlins ({MK["lp"]}, x = {sp(ROLE_X["rail"])} to {sp(X1)}) and the {w(n("wp"))} wall purlins ({MK["wp"]}, from '
     f'x = {sp(ROLE_X["wall"])}) straight on the cross purlins, each web on its leg B line, and bolt them through their lower punched holes. At {FIXED} use '
     f'the round holes, nuts tight: that is the fixed point. From {SLIDE0} back, drop a sleeve into each slot, push the bolt through it from the bay side '
     f'with the {HW} OD washer under the head, then washer and nut inside the C through its open side (ring spanner between the lips), nut tight. At '
     f'{COLD_T} each sliding bolt sits {BEHIND} from the heel end of its slot. Sit the {w(n("ep"))} edge purlins ({MK["ep"]}) web over web on the base edge '
     f'purlins, open side out, x = {sp(ROLE_X["edge"])} to {sp(X1)}, and screw each down with {EPS_PER} screws ({MK["eps"]}, {fdesc(MK["eps"])}), one every '
     f'{EPS_PITCH}, driven from outside through the open side (right-angle drill or stubby driver). Then the rivnuts, before any wool goes in: sit each '
     f'finished base plate on its runner over the rail purlin web, packed level and G-clamped. Mark through it with a {FIX_HOLE} transfer punch in the round '
     f'holes and a centring slug in the slots, then drill {FIX_HOLE} and set the {RIVNUT}s. A spare bolt or a plastic cap in each keeps wool out of '
     'the thread until the plates go on.'),
    (PH[3] + '.',
     f'{n("strip")} strips ({MK["strip"]}), {w(STRIP_N)} across, {STRIP_W} wide, laid on the cross purlins in the bays between the top purlins: '
     f'{STRIP_GAP} clear of a purlin\'s lips and of the crossing cleats ({CLEAT_EDGE} from a web with cleats); beside the edge purlins they '
     f'stop at the cross purlin ends. They run from x = {sp(STRIP_X0)} (on the {STRIP_ON} flange) to {sp(X1)}, {STRIP_LEN}, with the end joints on the middle of the {JOINTS} '
     f'flanges (x = {JOINT_X}). Screw them to the cross purlin flanges, {SS_CS}, with {n("ss")} screws ({MK["ss"]}, {fdesc(MK["ss"])}): {SS_PITCH}, '
     f'{SS_JOINT}, none where the noggins go. Walk on the purlins, not the strips.'),
    (PH[4] + '.',
     " ".join(HP_PHASE.get(5, [])) + (" " if HP_PHASE.get(5) else "") +
     f'Fit the {n("stf")} door-post stiffeners ({MK["stf"]}) into their x = {sp(NOGX["under front wall"])} noggins on the bench. Then cleat in all '
     f'{n("nog")} noggins ({MK["nog"]}) between the top purlin webs, in rows at x = {NOG_XS}: each cut to web-to-web less {NOG_SHORT:g} and coped where it '
     f'meets the open side of a purlin. Tops flush with the purlins, except the rear closer, which sits on the strips over C{CN}; the x = {PRESS_X} rows push '
     f'the strip under them down {SHEET_T:g}. Fit the x = {sp(NOGX["front closer"])} row before the x = {sp(NOGX["under front wall"])} row, because its '
     f'screws in the {APRON_L} bays face the door with only {ROOM:.0f} to spare. Cleat screws are {fdesc("F3c")} (F3c), {w(len(NOG_CLEAT["zn"]))} each leg. '
     f'Each back-to-back pair takes {w(len(NOG_CLEAT["zp"]))} {fdesc("F3e")} (F3e) through both cleats and the web, from the wider bay. On outside faces, '
     f'wafer-head screws ({MK["nso"]}) go in from outside. Screw the apron front noggin down into C1 ({n("nps")} {MK["nps"]}). The rear closer is not '
     f'screwed down and has no cleats at the edge purlins: keep {REAR_FREE} clear behind it.'),
    (PH[5] + '.',
     f'Soft roll ({MK["soft"]}) inside every C first, folded double and pushed in past the lips, cut round the nuts and stiffeners. Then {w(LAYERS)} {SLAB["T"]} '
     f'layers of slab ({MK["wool1"]}) on the strips between the top purlins, cut square, joints staggered {STAGGER}, layer 1 notched round each cleat. That '
     f'leaves about {AIR} of still air under the pans. Lay a straightedge across each pair of purlins: never proud. Shave proud wool with a long insulation '
     'knife or a rasp board, and never pack slabs up. Leave the apron empty.'),
    (PH[6] + '.',
     f'Lay the pans loose ({MK["pan"]}), x = {sp(PANX0)} to {sp(PANX1)}: each run\'s front piece to a string line at {sp(PANX0)}, door-end piece on top at '
     f'each {PAN_LAP} lap, the notched {MK["pann"]} pieces at the front corners. Lay each base plate over its rivnuts and bolt down: {an(SPACER)} {SPACER} mm '
     f'spacer flat on every rivnut head, with the pan edge beside it {SPACER_CLEAR:g} clear; a sleeve in every slot, {SLOT_CENTRE} at {COLD_T}; middle '
     f'bolt tight; {THREADLOCK}. Set the {SPLICE} gap at x = {sp(HOT_SPLICE[0])} with a spacer and level the rails across it. Rail top about {Z_V:.0f}: '
     'measure the first rail.'),
    (PH[7] + '.',
     f'Cold rails on the apron ({MK["vrc"]} on {MK["bpc"]}), a square-cut {DOOR_GAP} gap at the door line, chequer plate ({MK["chq"]}) between '
     f'(x = {sp(CHQ_X[0])} to {sp(CHQ_X[1])}, {sp(PANX0 - CHQ_X[1])} short of the pans). Push an empty rack the full length and back on both lanes.'),
    (PH[8] + '.',
     f'Screw the side tracks ({MK["trk"]}) to the wall purlins, x = {sp(WALL["front"][0])} to {sp(TRACK["side_x1"])} in {w(TRK_N)} {sp(TRACK["joint"])} lengths a side, and the '
     f'front tracks to the x = {sp(NOGX["under front wall"])} noggin. Lay the gasket ({MK["gsk"]}) and stand the panels: side walls loose in their tracks, '
     'front wall screwed (the fixed point), rear track loose on its noggin. Notch the rear outer insulation round the side-track ends. Fit the side '
     f'flashings ({MK["fls"]}) down over the open sides of the edge purlin and the base edge purlin, screwed to the edge purlin\'s top and bottom lips and '
     f'the base edge purlin\'s bottom lip, the apron flashings ({MK["fla"]}), and the rear flashing ({MK["flr"]}), screwed to the rear closer only. Silicone '
     f'{F8}. First heat-up after {hps(HP_HEAT)}, in steps up to {HOT_C} °C, as the manual gives them. No racks until {hps(HP_RACKS)}.'),
]
assert len(steps) == len(PH) + 1, "one build step per phase in parts.PHASES"
build = ('<section aria-labelledby="h-build">\n  <h2 id="h-build">Build order <span class="ref">Phases as in the construction manual PDF, with full steps '
         'and checks</span></h2>\n  <ol class="steps" style="counter-reset:s -1">\n'
         + "\n".join(f"    <li><span><b>{a}</b> {b}</span></li>" for a, b in steps) + "\n  </ol>\n</section>")
sub(r'<section aria-labelledby="h-build">.*?</section>', nb(build))

checks = [(f'Hold point {k} · {e(when)}.', html.escape(txt, quote=False)) for k, when, txt in HOLDS]   # word for word, as parts.holds() gives them
checks.append(('Getting racks to the oven.', f'Rail tops end up about {Z_V:.0f} mm above the slab plus packs: measure the first rail. You\'ll need a '
               'runway at the same height outside, or a short ramp.'))
conf = ('<section aria-labelledby="h-confirm">\n  <h2 id="h-confirm">Confirm before you build <span class="ref">Hold points stop the job until answered</span></h2>\n'
        '  <ul class="checks">\n' + "\n".join(f"    <li><span><b>{a}</b> {b}</span></li>" for a, b in checks) + "\n  </ul>\n</section>")
sub(r'<section aria-labelledby="h-confirm">.*?</section>', nb(conf))

# ------------------------------------------------------------------ image prompts
P1 = (f'Isometric technical cutaway illustration of an insulated steel floor platform for a large industrial box oven, {(X1 - X0) / 1000:g} m long and '
      f'{2 * EDGE / 1000:g} m wide, on a concrete factory floor. The layers are revealed in steps from the far end toward the near end: first '
      f'{n("cp")} galvanised C-section cross purlins every {PITCH} mm on small steel packs, between {w(N_BEP)} C-section edge members, bolted together at the '
      f'corners with angle brackets; then {w(N_TOP)} galvanised C-section purlins running lengthwise straight on top of them, joined to the cross purlins by '
      'small bolted angle cleats at the crossings; then thin galvanised steel strips laid in the bays between those purlins; then short C-section noggins '
      f'across the ends; then dense yellow rock-wool slab insulation {INS_T} mm thick filling between the purlins; then loose galvanised steel floor pans. '
      f'{RAILS.capitalize()} red steel V rails, angles set apex up on flat base plates, run the full length on {RAILS} of the purlins, stop at the door line, '
      'and carry on as short separate rails across a steel chequer-plate apron outside the open double doors. Semi-transparent outline of the oven\'s '
      'insulated wall panels standing on the side purlins. Clean engineering-manual illustration style, white background, crisp dark linework, flat muted '
      'colours, soft shadows, no text, no labels.')
P2 = (f'Photorealistic render of a large galvanised-steel powder-coating box oven inside a clean industrial workshop, raised about {round(Z_PAN + SHIM, -1):.0f} mm '
      'off the concrete floor on a steel platform, with thick insulated walls clad in galvanised sheet. The front double doors are open, showing a smooth '
      f'galvanised floor inside with {RAILS} red steel V rails running from the back of the oven to the door line and on across a short chequer-plate apron. '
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
    assert bad not in page, bad

# Text that rev H replaced (rev G's hot-rolled frame, welded studs, lock nuts, slab fixings and the full sheet under the purlins, and the
# first rev H draft's edge cleats and strips under the purlins), plus older regressions. Each pattern is written so the current wording
# can't trip it: "no grout" / "too thin to grout", "2 × 45°" (rail-head chamfer), "the 45° groove", "not screwed to C21", and "no anchors",
# "not anchored", "nothing is anchored" (the model and hold point 5 say so).
STALE = [
    # rev G parts and words that rev H replaced
    (r"(?i:\bI-beams?\b)|\b125 [×x] 125\b|\bbeams? out to out\b|(?i:\bbeam (?:packs?|flanges?|webs?|tops?)\b)", "C220 cross purlins on packs"),
    (r"\bPFCs?\b|(?i:\bhot-rolled (?:125 )?channels?\b)", "C220 cross purlins"),
    (r"\bC200(?:19|24)?\b|\bC2001\d\b|\bC2002\d\b", f"{SEC} off the {GIRTH} coil"),
    (r"(?i)\block[- ]?nuts?\b|\ball-metal lock|\bnyl?ocs?\b|\bnyl?ocks?\b", f"{BOLT} with normal nuts, done up tight"),
    (r"(?i)\bstuds?\b|\bset ?screws?\b|\bstud lines?\b", "crossing cleats bolted through the punched holes"),
    (r"(?i)(?<!no )(?<!not )(?<!nothing is )\banchor(?:s|ed|ing)?\b|\banchor (?:cleats?|tabs?|packs?|bolts?)\b|\btabs? butt welded\b|\bchemical\b"
     r"|\bresin\b|\bM12\b|\bdepth stop\b|\b600 ±3\b|\b110 deep\b", "nothing fixed to the slab: the weight holds the floor on its packs"),
    (r"(?i)\bquarter turn\b|\bsnugged\b|\bsnug,? then\b", "every nut tight; sliding bolts on a sleeve"),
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
    (r"\b4 ?mm (?:spacer|slot)|[×x] 4 spacer", f"{an(SPACER)} {SPACER} mm spacer and {an(RUNNER['t'])} {RUNNER['t']} slot beside the runner"),
    (r"(?<![×x] )\b45 ?°(?!C| groove)|\b45 deg\b|(?i:angled (?:gap|cut))", "a square door joint (2 × 45° is the rail-head chamfer only)"),
    (r"(?i)joint at (?:x = )?6 ?012|6 ?012 joint|butt joint of plate", f"{an(SPLICE)} {SPLICE} gap at x = {sp(HOT_SPLICE[0])}"),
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
    (num(r"2 ?340") + "|" + num("557") + "|" + num("856") + r"|\b620 (?:wide|\+ 80)\b|\b218 tongue\b|\btongue[^.;]{0,20}\b218\b",
     f"pans: rear piece {sp(PAN_X[-1][1] - PAN_X[-1][0])}, S3/S4 {PAN_MID}, outer {PAN_OUTW} + {PAN_UP}, {TONGUE} tongue"),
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
# the hold points go on the page word for word
for k, when, txt in HOLDS:
    assert f"Hold point {k} · {when}." in own and re.sub(r"\s+", " ", txt) in own, f"hold point {k} is not on the page word for word"
for key, sk in (("cut", "CUT"), ("sheet", "SHEET"), ("insul", "INSUL"), ("fix", "FIX"), ("order", "ORDER")):
    if P[key] != [list(r) for r in S[sk]]:
        stale_plans.append(f"the {key} table is not what parts.py gives now: run python3 plans.py . first")
if P.get("holds") and [list(h) for h in P["holds"]] != [list(h) for h in HOLDS]:
    stale_plans.append("the hold points are not what parts.holds() gives now: run python3 plans.py . first")
if P.get("phases") and P["phases"] != PH:
    stale_plans.append("the phases are not parts.PHASES: run python3 plans.py . first")
for msg in stale_plans:
    print("WARNING plans.json:", msg)
assert not (stale_plans and os.environ.get("STRICT")), "plans.json is stale (STRICT=1)"
open(F, "w").write(t)
print("page", len(t), "bytes,", t.count("<script"), "scripts,", len(DB.parts), "parts")
