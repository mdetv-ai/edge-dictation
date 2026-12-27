"""Phase-by-phase construction manual (A4 landscape HTML, printed to PDF with Chromium).
Usage: python3 make_manual.py <dir with the 3D renders listed in stages_h.json: p1.png ... p9.png, the close-ups, cover.png>
       python3 make_manual.py --views <stages_h.json>    writes that view list from the model (render it with shot4.js)
Every number and count comes from the model (geom.py, parts.py); a hold point is found by its 'when' text, never by its number.
Pages are laid out from estimated text heights: text that does not fit runs on to another column or page.
"""
import base64, html, io, itertools, json, math, os, re, sys
from collections import Counter
from PIL import Image
import parts
from geom import *

here = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(here, "plans.json")))
D = P.get("drawings") or {}
DATE = "27 Dec 2026"
_DB = parts.build()
_S = parts.schedules(_DB)
_CNT = {T["key"]: T["count"] for T in _DB.types}
_CONN = {c["id"]: c for c in parts.CONNS}
HOLDS = parts.holds(_DB)                                      # (number, when, text): never reworded here
SITE = parts.site_rules()                                     # (phase, text): printed in that phase's Watch out box


def hp(word):
    """The number of the hold point whose 'when' says `word` (as plans.py finds them). Never a typed number."""
    return next((h for h, w_, t in HOLDS if word in w_), None) or next(h for h, w_, t in HOLDS if word in f"{w_}. {t}")


HP_ROLL, HP_FIRST, HP_RDM, HP_SQUARE = hp("rolled and punched"), hp("first pieces"), hp("RDM doors"), hp("square and level")
HP_CLOSE, HP_HEAT, HP_ORDER, HP_ENG = hp("closing up"), hp("first heat-up"), hp("ordering"), hp("engineer")
HP_SLAB, HP_RACK = hp("slab"), hp("first rack")
HTXT = {k: text for k, when, text in HOLDS}
MK = {T["key"]: T["mk"] for T in _DB.types}                  # each part type's mark, as the cutting list gives it


def fm(word):
    """The mark of a fixings-list line, found by its description (F1a, F1w, F5s, F8 have no part type of their own)."""
    return next(r[0] for r in _S["FIX"] if word in r[1])


def n(*keys):
    return sum(_CNT.get(k, 0) for k in keys)


def fx(mark):
    return [r for r in _S["FIX"] if r[0] == mark][0][2]


def cut(mark):
    """Cut length of a cutting-list line."""
    return [r for r in _S["CUT"] if r[0] == mark][0][2]


def ins(mark):
    return [r for r in _S["INSUL"] if r[0] == mark][0][2].replace("m2", "m²")


def sp(v, f="g"):
    """mm number with a space as the thousands separator and a real minus sign: 1 250, −1 238, 11 267.5."""
    return format(v, "," + f).replace(",", " ").replace("-", "−")


_NB = re.compile(r"(?<=\d) (?=\d{3}(?!\d))")
_NB_SKIP = re.compile(r"(<svg\b.*?</svg>|<style\b.*?</style>|<[^>]*>)", re.S)


def nb(s):
    """Keep numbers like 12 000 or 1 250 on one line: a no-break space as the thousands separator.
    Text only: tags, their attributes and any SVG keep their plain spaces (viewBox and path numbers)."""
    if not isinstance(s, str):
        return s
    return "".join(p if p.startswith("<") else _NB.sub("\u00a0", p) for p in _NB_SKIP.split(s))


def w(k):
    """Small counts as words, as a person would write them."""
    return {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
            11: "eleven", 12: "twelve"}.get(k, str(k))


def pm(vals):
    return ", ".join("±" + sp(v) for v in vals)


def key(p):
    return _DB.types[p["t"]]["key"]


def labelled(k, prefix):
    """How many parts of type k have a label starting with prefix."""
    return sum(1 for p in _DB.parts if key(p) == k and p["l"].startswith(prefix))


def xx(s):
    """Cutting-list text as printed: 75 x 75 -> 75 × 75, 30 OD x 3 -> 30 OD × 3, +- -> ±, 230 C -> 230 °C."""
    s = re.sub(r"(\b(?:angle|flat|wide)|[\dD)]) x (?=\d)", r"\1 × ", str(s)).replace("+-", "±")      # also 'angle x 6 m'
    s = re.sub(r"(?<![\d.])\d{4,}(?![\d.])(?= ×)|(?<=× )\d{4,}(?![\d.])", lambda m: sp(int(m.group(0))), s)   # 1250 × 3000 -> 1 250 × 3 000
    return re.sub(r"(?<=\d) C(?=\+|\b)", " °C", s)


def runs(vals, step=600):
    """A hole or pack list with its even run shortened: 120, 645, 1 280 to 11 480 every 600, 11 885."""
    vals = [round(v, 1) for v in vals]
    out, i = [], 0
    while i < len(vals):
        j = i
        while j + 1 < len(vals) and abs(vals[j + 1] - vals[j] - step) < .01:
            j += 1
        if j - i >= 3:
            out.append(f"{sp(vals[i])} to {sp(vals[j])} every {step}")
            i = j + 1
        else:
            out.append(sp(vals[i]))
            i += 1
    return ", ".join(out)


def grab(pattern, text, what, group=1):
    """A number or phrase the model keeps only in its text. None, with a warning, if the wording has changed."""
    m = re.search(pattern, text)
    if not m:
        print(f"WARNING: {what} not found in the model text: that line is left out")
        return None
    return m.group(group)


FIXD = {r[0]: xx(r[1]) for r in _S["FIX"]}                   # fixing descriptions, as on the cutting list
CUTR = {r[0]: r for r in _S["CUT"]}
sec = lambda m: xx(CUTR[m][1])                               # section of a cutting-list line: 75 × 75 × 6 angle
INS_D = {r[0]: xx(r[1]).replace("m3", "m³") for r in _S["INSUL"]}
INS_N = {r[0]: xx(r[3]) for r in _S["INSUL"]}                # the insulation notes: lanes, layers, rasping
SHD = {r[0]: xx(r[1]) for r in _S["SHEET"]}
TNOTE = {t["key"]: t["note"] for t in _DB.types}             # the model's own notes, for numbers it keeps only there
TPH = {t["key"]: t["ph"] for t in _DB.types}


def _sheet_list():
    """The plan set's sheet titles and scales, and the sheet each drawing is on, read from make_pdf.py's sheet list."""
    try:
        src = open(os.path.join(here, "make_pdf.py")).read()
        blk = src[src.index("\nsheets = [") + 1:]
        blk = blk[:blk.index("\n]\n")]
        titles, of, scales = [], {}, {}
        for i, chunk in enumerate(re.split(r'\n    \("', blk)[1:]):
            m = re.match(r'([^"]*)", "([^"]*)"', chunk)
            titles.append(f"{i + 1:02d} {m.group(1)}")
            scales[f"{i + 1:02d}"] = m.group(2)
            for k in re.findall(r'dwg\("(\w+)"\)', chunk):
                of.setdefault(k, f"{i + 1:02d}")
        if len(titles) < 8 or not of:
            raise ValueError
        return titles, of, scales
    except (OSError, ValueError, AttributeError):
        print("WARNING: the sheet list was not read from make_pdf.py: the last known list is used")
        last = [("Notes, levels and sheet list", "-"), ("Base frame: purlins, brackets, packs", "1:40"), ("Strips between the purlins", "1:40, 1:50"),
                ("Top purlins, crossing cleats and setting-out", "1:40"), ("Floor pans and rails", "1:40"), ("Section A-A, wall base and rear end", "1:20, 1:5, 1:6"),
                ("Rail detail", "1:3"), ("Fabricated parts and fixing details", "1:6, 1:2"), ("Door threshold", "1:6, 1:8"),
                ("Connection schedule: every joint, ply by ply", "-"), ("Connection schedule (2 of 2)", "-"), ("Cutting list: steel", "-"),
                ("Sheet, insulation, fixings and stock order", "-")]
        return ([f"{i + 1:02d} {t}" for i, (t, s) in enumerate(last)],
                {"frame": "02", "sheet": "03", "nest": "03", "purlins": "04", "pans": "05", "section": "06", "wall": "06", "rear": "06",
                 "vrail": "07", "fab": "08", "slide": "08", "door": "09", "thresh": "09"},
                {f"{i + 1:02d}": s for i, (t, s) in enumerate(last)})


SHEETS, SHEET_OF, SHEET_SCALE = _sheet_list()
SHEETS_SC = [t + (f" · {SHEET_SCALE[t[:2]]}" if SHEET_SCALE.get(t[:2], "-") != "-" else "") for t in SHEETS]   # the sign-off list: title and scale
SH_CONN = next(t[:2] for t in SHEETS if "Connection schedule" in t)
SH_CUT = next(t[:2] for t in SHEETS if "Cutting list" in t)
SH_STOCK = next(t[:2] for t in SHEETS if "stock order" in t)


def shs(*ks):
    """Plan sheet numbers for a phase page, from the sheet list."""
    m = {**SHEET_OF, "conn": SH_CONN, "notes": SHEETS[0][:2]}
    return ", ".join(sorted({m[k] for k in ks if k in m}))


# ------------------------------------------------------------------ numbers taken from the model
HOT = ALPHA * (T_RUN - T_SET)                                # steel growth per mm, coldest bolting to running temperature
NCP = len(CPX)
CN = lambda k: f"C{k + 1}"
LN = lambda i: f"L{i + 1}"
AND = lambda xs: ", ".join(xs[:-1]) + " and " + xs[-1] if len(xs) > 1 else "".join(xs)
HANDS = [AND([LN(i) for i, l in enumerate(LONG) if l[4] != "edge" and l[1] == d]) for d in (-1, 1)]   # the lines each cleat hand goes under
FIXC = " and ".join(CN(k) for k in FIXED_CPS)                # C1 and C2: the fixed point
SLIDE_K = [k for k in CLEATED_CPS if k not in FIXED_CPS]
SLIDEC = f"{CN(SLIDE_K[0])} to {CN(SLIDE_K[-1])}"            # C3 to C20: sliding cleats
LASTC = CN(NCP - 1)                                          # C21: turned round, no cleats
ROLE = {r: [i for i, l in enumerate(LONG) if l[4] == r] for r in ("edge", "wall", "rail")}
LNAMES = {r: (f"{LN(v[0])} to {LN(v[-1])}" if len(v) > 2 else " and ".join(LN(i) for i in v)) for r, v in ROLE.items()}
RAILY = sorted(LONG[i][0] for i in ROLE["rail"])
WALLY = max(abs(LONG[i][0]) for i in ROLE["wall"])
WEB_Y = sorted({abs(l[0]) for l in LONG if l[4] != "edge"})   # top purlin web lines with a pack under every crossing
FIX_UNDER = {k: [LN(i) for i, l in enumerate(LONG) if l[4] != "edge" and l[2] < CPX[k] < l[3]] for k in FIXED_CPS}
LEN_M = f"{(X1 - X0) / 1000:g} m"


def xbolt(k):
    """Top purlin bolt x at cross purlin k, at 10 to 25 °C: g behind the web at a fixed cleat, the cold position at a sliding one."""
    return CPX[k] - CP_DIR[k] * (CL["g"] if k in FIXED_CPS else CL_SLIDE["cold"])


GROW = round(parts.GROW_END)                                  # rear end of the top purlins and the rear closer, when hot
GROW20 = round(parts.GROW_C20)                                # at the last sliding cleat (C20)
TRAVEL = CL_SLIDE["c1"] - CL_SLIDE["cold"]                    # slot travel left from the cold position
HEEL = CL_SLIDE["cold"] - CL_SLIDE["c0"]                      # cold bolt from the heel end of its slot
OVENGROW = round(HOT * WALL["rear"][0])                       # the oven's own panels, front wall to rear wall, when hot
PANGROW = round(HOT * (PANX1 - PANX0))
BOLT_T = grab(r"At (\d+ to \d+) °C", TNOTE["cslot"], "the bolting temperature range") or f"{T_SET}"
LEG_A_UP, LEG_B_UP, LEG_A_TOP = Z_HA - CL["z0"], Z_HB - CL["z0"], CL["a_top"] - CL["z0"]
LEG_B_PROUD = round(CL["z0"] + CL["H"] - Z_ST)                # cleat top above the strips: slab layer 1 is notched round it
WA, WB, WT = 2 * M16["w_r"], 2 * M16["hw_r"], M16["w_t"]      # 34 OD and 50 OD washers, 3 thick
BOLT = f"M16 × {BOLT_L}"
SLV = f"{SLEEVE_X['od']:g} × {(SLEEVE_X['od'] - SLEEVE_X['id']) / 2:g} CHS, {SLEEVE_X['L']:g} long"
SLV_PROUD = SLEEVE_X["L"] - CL["t"]
FEELER = grab(r"a ([\d.]+) feeler", TNOTE["slv"], "the sliding crossing feeler gauge") or ""
ZINC = grab(r"within (\d+) of the slot", _CONN["slide"]["check"], "how far from the slot zinc runs are filed off")
HEM_CLEAR = grab(r"within (\d+) of a hem", HTXT[HP_SLAB], "how clear of the slab the flashing hems are kept") if HP_SLAB else None
PLUG = grab(r"a ([\d.]+) plug must pass the whole slot", _CONN["slide"]["check"], "the slot plug gauge")
SLIDE_HOW = grab(r"(Drop the sleeve into the slot[^.]*)\.", _CONN["slide"]["access"], "how a sliding bolt goes in")
SKIRT = grab(r"\((PTFE[^;)]*)", HTXT[HP_RDM], "the door skirt cloth")
BUFFER = grab(r"\((a steel spring, or a rubber [^)]*)\)", HTXT[HP_ENG], "what the end stop buffer is made of")
F8_WHERE = next(r[3] for r in _S["FIX"] if r[0] == fm("silicone"))   # where silicone may go, and where never
_GALV = next((a for a, q in _S["ORDER"] if a.startswith("Finish:")), "")
GALV_STD = None                                                # nothing is galvanised
GALV_LIST = _GALV.split(": ", 1)[1] if ": " in _GALV else None  # the marks the galvaniser gets, as the stock order lists them
_rm = sorted({re.sub(r"[a-z]$", "", r[0]) for r in _S["CUT"] if r[1].startswith(f"C{PD} ")}, key=lambda m: int(m[1:]))
ROLLED_MK = ", ".join(_rm[:-1]) + f" and {_rm[-1]}"            # the purlins and noggins, rolled from the coil: no galvanising
ROLLED = f"C{PD} × {PB} × {PL} × {PT:g}"
GIRTH = PD + 2 * PB + 2 * PL
AF = round(2 * M16["head_r"] * math.cos(math.pi / 6))        # M16 nut and head, across flats
COIL_USE = re.search(r"\((.*)\)", _S["ORDER"][0][0]).group(1)  # what the coil covers, as the stock order says
PAN_NEST = ", or ".join(f"{q} sheets of {' × '.join(sp(int(v)) for v in k.split(' x '))}" for k, q in _S["pan_nest"].items())
KGM = GIRTH * PT * 7.85e-3                                    # kg per metre of the rolled section
EB = EDGE_CL                                                  # edge bracket
EB_UP = [z - EB["z0"] for z in EB["zh"]]                      # its holes, up from its bottom end

# punched holes, all from the model's set-out
CPY = sorted({cross_hole_y(l[0], l[1]) for l in LONG if l[4] in ("rail", "wall")} | {s * (BEP_W - EB["g"]) for s in (-1, 1)})
CP_HOLES = [round(CP_HALF + y) for y in CPY]                  # from either end of a cross purlin (the pattern is symmetric)
BEP_HOLES = [round(CPX[k] - CP_DIR[k] * EB["g"] - X0) for k in range(NCP)]


def tp_holes(i):
    """Punched holes of top purlin i, from its front end: one pair at each cross purlin with a cleat under it."""
    xa, xe = LONG[i][2], LONG[i][3]
    return [round(xbolt(k) - xa) for k in CLEATED_CPS if xa < CPX[k] < xe]


RAIL_HOLES, WALL_HOLES = tp_holes(ROLE["rail"][0]), tp_holes(ROLE["wall"][0])
for _m, _h in (("A1", CP_HOLES), ("A14", BEP_HOLES), ("A4", RAIL_HOLES), ("A5", WALL_HOLES)):
    if ", ".join(str(v) for v in _h) not in CUTR[_m][4]:
        print("WARNING: punched holes of", _m, "differ from the cutting list:", _h)

# packs: under the cross purlins centred where the two webs cross, under the base edge purlins flush with the edge
_SH = [p for p in _DB.parts if key(p) == "shim"]
_SHE = [p for p in _SH if not p["l"].startswith("Pack under C")]
PACK_CP, PACK_BEP = len(_SH) - len(_SHE), len(_SHE)
PACK_EDGE_X = sorted({round((p["b"][0][0] + p["b"][0][1]) / 2, 1) for p in _SHE})
if PACK_EDGE_X != sorted(round(x + d * PT / 2, 1) for x, d in zip(CPX, CP_DIR)):
    print("WARNING: the base edge purlin packs are no longer centred on the cross purlin web lines")
PACK_SIDE = round(_SH[0]["b"][0][1] - _SH[0]["b"][0][0])
PLATES = ", ".join(str(p) for p in PACK_PLATES[:-1]) + f" and {PACK_PLATES[-1]}"
MAXPL, PACK_LO, PACK_HI = PACK_MAX_PLATES, PACK_MIN, PACK_MAX
_SIZES = {sum(c) for k in range(1, MAXPL + 1) for c in itertools.combinations_with_replacement(PACK_PLATES, k)}
if any(min(abs(s - v) for v in _SIZES) > .5 for s in range(PACK_LO, PACK_HI + 1)):   # within half a mm is near enough
    print(f"WARNING: {MAXPL} plates of {PLATES} do not make every pack from {PACK_LO} to {PACK_HI}")
GRIND = SHIM - PACK_LO                                        # a spot higher than this above the datum is ground down
DEEP = PACK_HI - SHIM                                         # a spot lower than this below the datum: stop and ask
DATUM = (f"Pick a <b>datum spot</b> for a {SHIM} pack. A spot up to {GRIND} higher takes a thinner pack (down to {PACK_LO}); "
         f"anything higher, mark it to grind down to {GRIND} higher (a {PACK_LO} pack). A spot up to {DEEP} lower takes a thicker pack (up to {PACK_HI}); any lower, stop and ask.")
if f"up to {GRIND:g} higher" not in _CONN["cross"]["check"] or f"up to {DEEP:g} lower" not in _CONN["cross"]["check"]:
    print("WARNING: the packing datum rule in the model's cross purlin check has changed")
HEM_DOWN = FLASH["down"] - Z_P                                # side flashing hem below the base frame
EDGE_GR = SHIM - HEM_DOWN - int(HEM_CLEAR) if HEM_CLEAR else None   # a flashing-line spot higher than this above the datum is ground
DIAG = round(math.hypot(X1 - X0, 2 * BEP_W))                  # frame square: outer corners of the base edge purlins
DIAG_OUT = round(math.hypot(X1 - X0, 2 * EDGE))               # the frame outline on the slab
PACK_SPARE = grab(r"plus (\d+) ?%", HTXT[HP_ORDER], "the spare pack plates")
_TOL = re.search(r"tolerance ([−-])(\d+)/\+(\d+) \(([^)]*)\)", HTXT[HP_ORDER])
SLAB_LO, SLAB_HI, SLAB_STD = (int(_TOL.group(2)), int(_TOL.group(3)), _TOL.group(4)) if _TOL else (None, None, None)
if not _TOL:
    print("WARNING: the slab thickness tolerance is not in the ordering hold point: the delivery check is left out")

# strips
SROWS = parts.strip_rows()
STRIP_W = [round(b - a) for a, b, j in SROWS]
_ST = [p for p in _DB.parts if key(p) == "strip"]
JOINTS = sorted({round(min(b[0] for b in p["b"])) for p in _ST} - {round(STRIP_X0)})
JOINT_C = [CN(k) for k in STRIP_JOINT_CPS]
STRIP_CUTS = ", ".join(f"{r[3]} of " + " × ".join(sp(int(v)) for v in r[2].split(" x ")) for r in _S["SHEET"] if r[0] == "S1")
SS_MAX = int(re.search(r"at most (\d+) apart", TNOTE["ss"]).group(1))
_SSC = re.search(r"\((\d+) on (C\d+)\)", TNOTE["ss"])          # closer on C2: the strips hold C2 back as the floor heats up
SS_C2P, SS_C2 = (int(_SSC.group(1)), _SSC.group(2)) if _SSC else (None, None)
_SS = [p["c"][0] for p in _DB.parts if key(p) == "ss"]
_SSN = Counter(p["l"] for p in _DB.parts if key(p) == "ss")
SS_ROW = Counter(_SSN.values()).most_common(1)[0][0]
SS_JOINT = max(_SSN.values())
SS_C2N = _SSN.get(f"Strip screw on {SS_C2}", 0)
SS_X0 = min(c[1] for c in _SS)                                # the front row, on the bit of the C2 flange under the strips
JOFF = round(min(abs(c[1] - j) for c in _SS for j in JOINTS))
_SSY = sorted({round(c[2], 1) for c in _SS})
SS_IN = round(min(min(abs(y - a), abs(y - b)) for y in _SSY for a, b, j in SROWS if a < y < b and sum(a < v < b for v in _SSY) > 1))
NARROW = min(STRIP_W)
if "no clamps" not in TNOTE["lp"]:
    print("WARNING: the rail purlin note no longer says the purlins go on with no bolts and no clamps")
_FX =[(p["l"], p["c"][0]) for p in _DB.parts if key(p) == "fxs"]
FXS_X = sorted({round(abs(c[1] - CPX[int(re.search(r"to C(\d+)", l).group(1)) - 1])) for l, c in _FX})
FXS_Y = sorted({round(abs(c[2] - LONG[int(re.search(r"^L(\d+)", l).group(1)) - 1][0])) for l, c in _FX})
FXS_PER = n("fxs") // max(1, len({re.search(r"^L\d+ screwed down to C\d+", l).group(0) for l, c in _FX}))

# insulation: two layers right up to the pans
WOOL_ROOM = Z_P - Z_ST                                        # strips to the purlin tops
WOOL_PROUD = SLAB["T"] + SLAB2["T"] - WOOL_ROOM               # layer 2 starts this far proud and is rasped flush
RASP = grab(r"\((\d+ to \d+) below is fine", TNOTE["wool2"], "how far below the purlin tops the wool may finish")
STAGGER = grab(r"staggered (\d+)", TNOTE["wool2"], "the slab joint stagger")
NO120 = grab(rf"(No {SLAB2['T']} slabs\?[^.]*)\.", TNOTE["wool2"], "what to do without thicker slabs")
NOTCH = grab(r"notch layer 1 (about [\d ×]+) round each cleat", _CONN["insul"]["check"], "the size of the notch round a cleat")

# noggins
NOGS = Counter((p["meta"]["L"], p["meta"]["cope"]) for p in _DB.parts if key(p) == "nog")
NOGL = ", ".join(f"{q} × {sp(L)} " + ("square", "coped one end", "coped both")[c] for (L, c), q in sorted(NOGS.items(), key=lambda kv: (-kv[0][0], kv[0][1])))
NOG_ROOM = round(NOG[3][0] - (XT + T_STD + NOG_CLEAT["t"]))  # x = −200 cleat face to the x = 0 noggin web
NOG_SHORT = round(next((g["fb"] - g["fa"]) - (g["yb"] - g["ya"]) for g in parts.nog_pieces()))   # cut short of web to web
BTB = len({p["l"] for p in _DB.parts if key(p) == "ns3"})
BTB_SCR = n("ns3") // BTB
for _p in (p for p in _DB.parts if key(p) == "ns3"):           # back-to-back screws: the head (first cylinder) in the wider bay
    _li = int(re.search(r"on L(\d+)", _p["l"]).group(1)) - 1
    if (_p["c"][0][2] > WEBS[_li]) != (WEBS[_li + 1] - WEBS[_li] > WEBS[_li] - WEBS[_li - 1]):
        print("WARNING: a back-to-back screw is not driven from the wider bay:", _p["l"])
        break
BTB_FROM = _CONN["nog-btb"]["access"].rstrip(".").lower()     # from the wider bay
BTB_HOLD = grab(r"(hold both cleats [^,]*\([^)]*\))", _CONN["nog-btb"]["check"], "how the back-to-back cleats are held") or "hold both cleats tight to the web"
STF_SCR = labelled("ns", "Stiffener screw") // n("stf")
# bearing stiffeners at the front end: inside C1 under each rail purlin web (phase 2), inside each rail purlin's end over C1 (phase 3)
BEAR_END = CPX[0] - X0                                        # the rail purlins run this far past C1's web
_BSL = [p["c"][0] for p in _DB.parts if key(p) == "bsls"]      # screw heads, outside the rail purlin web
_BSC = [p["c"][0] for p in _DB.parts if key(p) == "bscs"]      # screw heads, behind C1
BSLS_X = sorted({round(c[1] - X0) for c in _BSL})              # from the rail purlin's front end
BSLS_Z = sorted({round(c[3] - Z_S) for c in _BSL})             # up from the rail purlin's underside
BSCS_Z = sorted({round(c[3]) for c in _BSC})                   # up from C1's underside
BS_PER, BSC_PER = n("bsls") // n("bsl"), n("bscs") // n("bsc")
SNIPE_A18 = xx(re.search(r"sniped (\d+ x \d+)", CUTR[MK["bsc"]][4]).group(1)) if "sniped" in CUTR[MK["bsc"]][4] else ""
NPS_X = [p["c"][0][1] for p in _DB.parts if key(p) == "nps"][0]
SNIPE = xx(re.search(r"sniped (\d+ x \d+)", CUTR[MK["stf"]][4]).group(1)) if "sniped" in CUTR[MK["stf"]][4] else ""
if cut(MK["stf"]) != cut(MK["bsc"]) or SNIPE != SNIPE_A18:            # phase 2 cuts all the stiffeners in one go
    print("WARNING: the door-post and bearing stiffeners are no longer cut alike:", cut(MK["stf"]), cut(MK["bsc"]), SNIPE, SNIPE_A18)
STIFF_N = n("bsc") + n("bsl") + n("stf")
_NG = lambda name: next(r for r in NOG if r[4] == name)

# rails and pans
PAN_XO = []                                                  # the outer runs: lapped pieces
_a = PANX0
while True:
    _b = min(_a + PAN_L, PANX1)
    PAN_XO.append((_a, _b))
    if _b >= PANX1:
        break
    _a = _b - PAN_LAP
_vb = sorted(p["c"][0][1] for p in _DB.parts if key(p) in ("rn", "rns"))
XF = sorted(p["c"][0][1] for p in _DB.parts if key(p) == "frb")
V_BOLTS = [[x for x in _vb if a < x < b] for a, b in V_SEGS]
COLD = sorted(p["c"][0][1] for p in _DB.parts if key(p) == "rnc")
_shm = lambda pre: [r[0] for r in _S["SHEET"] if str(r[2]).startswith(pre)]
PM_OUT = [r[0] for r in _S["SHEET"] if r[0].startswith(("S5", "S6"))]                    # the outer runs: S5, S5a, S6
PM_LAP = [m for m in PM_OUT if "(lap)" in next(r[2] for r in _S["SHEET"] if r[0] == m)]   # notched for the lap: S5, S5a
PAN_W = [round(b - a) for a, b in PANS]                      # flat widths, run 1 to run 5
TONGUE = [PAN_NOTCH["y"] - PANS[-1][0], PAN_NOTCH["y"] - abs(PANS[0][1])]   # S5a tongues, left and right looking in
BLANK = [w_ + PAN_UP - parts.BEND_DED for w_ in (PAN_W[-1], PAN_W[0])]           # outer pan blank before folding
LAP_NOTCH = round(BLANK[0] - (PAN_W[-1] - PAN_LAP_TRIM))  # outer lap notch across the blank (50 along)
S5A_ALONG, S5A_ACROSS = PAN_NOTCH["x"] - PANX0, round(BLANK[0] - TONGUE[0])
ON_FLANGE = XT + PB - PANX0                                 # pans onto the front closer's top flange
APEX = Z_V - Z_PLT
STOP_TOP = STOP["z1"]
STOP_CLEAR = int(re.search(r"at least (\d+) above the wheel axle", TNOTE["stop"]).group(1))
RROOT = STOP_TOP - STOP_CLEAR - Z_V                         # biggest groove-root radius the stop suits
if "buffer" not in HTXT[HP_ENG]:
    print("WARNING: the engineer's hold point no longer mentions the end stop buffer")
STOP_KN = grab(r"no more than about ([\d.]+) kN", HTXT[HP_ENG], "the end stop design force")
F5_KIT = re.sub(r"\s*\+\s*M10 steel rivnut.*$", "", FIXD["F5"]).replace(" + ", ", ")   # bolt, washer, spacer
F5_BOLT = re.search(r"M10 × \d+", FIXD["F5"]).group(0)
F5_WASH = re.search(r"(\d+) OD × \d+ washer", FIXD["F5"]).group(1)
F5_NM = grab(r"about (\d+) Nm", _CONN["baseplate"]["check"] + " " + " ".join(FIXD.values()) + " " + " ".join(r[3] for r in _S["FIX"]), "the rail bolt torque")
CHQ_SIZES = xx([r for r in _S["SHEET"] if r[0] == "S9"][0][2])
_PAST = [c for c in parts.CONNS if c.get("past") is not None]
MINPAST = min(c["past"] for c in _PAST)
MINNAME = [c for c in _PAST if c["past"] == MINPAST][0]["name"]
RACKGROW = round(HOT * abs(VR[1] - VR[0]), 1)
_riv = re.search(r"Rivnuts set at the end of phase (\d+)", _CONN["baseplate"]["access"])
RIVNUT_PH = int(_riv.group(1)) if _riv else TPH["lp"]       # the rivnuts go in once the rail purlins are down, before the strips
TC = TCOVER                                                 # threshold covers
TC_TRACK = min(b[0] for p in _DB.parts if key(p) == "trkf" for b in p["b"])   # front track, outside face
TC_CLEAR = TC_TRACK - TC["x1"]
CHQ_TOP = max(b[5] for p in _DB.parts if key(p) == "chq" for b in p["b"])        # apron infill top
TC_SIZE = f"{TC['x1'] - TC['x0']:g} × {TC['y1'] - TC['y0']:g}"
TC_HOLES = grab(r"(\d+) holes", next(r[2] for r in _S["SHEET"] if r[0] == MK["tcv"]), "the threshold cover screw holes")
TCS_WP = labelled("tcs", "Threshold cover screw, wall purlin") // n("tcv")   # into the wall purlin's top flange
TCS_CL = n("tcs") // n("tcv") - TCS_WP                                       # into the front closer's top flange
CC, CCL = CORNER, CORNER["ledge"]                           # apron corner covers and their ledges
CC_SIZE = f"{CC['x1'] - CC['x0']:g} × {CC['y1'] - CC['y0']:g}"
CCL_L = CCL["y1"] - CCL["y0"]
CC_STEP = Z_P - Z_C                                         # the covers lie this far below the apron plates 
CC_PER = (len(CC["sy"]), len(CC["sy"]), len(CC["sx_bep"]))  # screws per cover: into C1, into the ledge, into the base edge purlin
if sum(CC_PER) != n("cpcs") // n("cpc"):
    print("WARNING: the corner cover screws no longer add up:", CC_PER, n("cpcs") // n("cpc"))
CC_BEP_Y = sorted({round(abs(p["c"][0][2])) for p in _DB.parts if key(p) == "cpcs" and "bep" in p["through"]})
_CPC = [(p["c"][0], p["through"]) for p in _DB.parts if key(p) == "cpcs"]
_c1 = sorted((CPX[0], CPX[0] + CP_DIR[0] * PB))                # C1's top flange, x
CC_Y = sorted({round(abs(c[2])) for c, t in _CPC if "bep" not in t})
CC_X_C1 = sorted({round(c[1]) for c, t in _CPC if "bep" not in t and _c1[0] <= c[1] <= _c1[1]})         # screws into C1
CC_X_LDG = sorted({round(c[1]) for c, t in _CPC if "bep" not in t and XT - CCL["leg"] <= c[1] <= XT})    # screws into the ledge
CC_X_BEP = sorted({round(c[1]) for c, t in _CPC if "bep" in t})                                          # screws into the base edge purlin
if (len(CC_X_C1) * len(CC_Y), len(CC_X_LDG) * len(CC_Y), len(CC_X_BEP) * len(CC_BEP_Y)) != CC_PER:
    print("WARNING: the corner cover screws are not two rows into C1 and the ledge and one into the base edge purlin")
CCL_UP = CCL["z_screw"] - Z_S                               # ledge screws, up from the front closer's underside
CCL_N = n("cpls") // n("cpl")
_ord = lambda word: next(((xx(a.strip()), q) for a, q in _S["ORDER"] if word in a), (None, None))
GLUE, GLUE_Q = _ord("adhesive")
LOCK, LOCK_Q = _ord("threadlocker")
LABELS, LABELS_Q = _ord("HOT SURFACE")
LABELS_AT = grab(r"\(([^)]*)\)", LABELS or "", "where the HOT SURFACE labels go")

# wall base, tracks and flashing
TRK_PAST = TRACK["side_x1"] - WALL["rear"][1]               # side tracks past the rear wall
TRK_Y = (parts.TRK_O0 + parts.TRK_O1) / 2                     # side track screw line
FLS_L = " / ".join(sp(L) for L in sorted({round(p["b"][0][1] - p["b"][0][0]) for p in _DB.parts if key(p) == "fls"}))
FLA = [p["b"][0] for p in _DB.parts if key(p) == "fla"][0]
FLA_DOWN = round(Z_C - min(b[4] for p in _DB.parts if key(p) == "fla" for b in p["b"]))
FLR_LOW = min(b[4] for p in _DB.parts if key(p) == "flr" for b in p["b"])
FLR_DOWN, FLR_ABOVE = round(Z_P - FLR_LOW), round(FLR_LOW)    # rear flashing: down from the floor top, and above the frame bottom
FLR_L = 2 * EDGE + 2 * FLASH["ret"]
_zs = lambda prefix: sorted({round(p["c"][0][3]) for p in _DB.parts if key(p) == "tsl" and p["l"].startswith(prefix)})
FLS_Z, FLA_Z = _zs("Side flashing"), _zs("Apron flashing")
TSF_SIDE, TSFA_PER = labelled("tsf", "Side track"), n("tsfa") // n("trkf")   # side track screws; front track base screws, per track
TSFA_X = sorted({round(p["c"][0][1]) for p in _DB.parts if key(p) == "tsfa"})
TRKF_L = round(next(abs(b[3] - b[2]) for p in _DB.parts if key(p) == "trkf" for b in p["b"]))
TRKF_Y = next(sorted((abs(b[2]), abs(b[3]))) for p in _DB.parts if key(p) == "trkf" for b in p["b"])     # |y| from, to
TNAME = {t["key"]: t["n"] for t in _DB.types}
WALL_F_UP = round(Z_WALL_F - Z_WALL, 1)                     # the front wall stands this much higher than the side walls
TSL_FRONT, TSL_REAR = labelled("tsl", "Front track leg"), labelled("tsl", "Rear track leg")
TSL_FLS, TSL_FLR, TSL_FLA = labelled("tsl", "Side flashing"), labelled("tsl", "Rear flashing"), labelled("tsl", "Apron flashing")
TSF_MAX = re.search(r"at most (\d+) apart", TNOTE["tsf"]).group(1)          # side track screws
TSF_JOINT = re.search(r"(\d+) each side of the butt joint", TNOTE["tsf"]).group(1)
FACE_SCR = TSL_FRONT // (2 * n("trkf"))
FLS_FOLD = grab(r"(At x = [^.]*folded round[^.]*)\.", TNOTE["fls"], "the side flashing's folded front end")
FLA_FOLD = grab(r"(At x = [^.]*folded round[^.]*)\.", TNOTE["fla"], "the apron flashing's folded front end")
MICE = grab(r"Mice: (.*)$", _CONN["wall"]["check"], "the mice option")
OUT_NOTCH = (TRACK["side_x1"] + 25 - WALL["rear"][1], 5 * -(-(parts.TRK_O1 - parts.TRK_O0) // 5), TRACK["leg"] + 5)
REAR_MOVE = grab(r"move up to about ([\d ]+ to [\d ]+) relative", _CONN["rear-wall"]["check"], "how far the oven and the floor move at the rear wall")

X_NF = _NG("under front wall")[0]                            # the noggin row under the front wall
_EPS = [p["c"][0] for p in _DB.parts if key(p) == "eps"]     # edge purlin screws: head cylinders
EPS_Y, EPS_Z = round(abs(_EPS[0][2])), _EPS[0][3]
EPS_STEP = parts.EPS_X[1] - parts.EPS_X[0]
CRAWL_PH = next((ph for ph, t in SITE if "crawl board" in t), None)

# ------------------------------------------------------------------ the 3D views (stages_h.json)
OVER = ((4300, 0, 200), 220, 27, 14500)                       # one camera for every stage overview and the cover
_x4, _w4 = CPX[3], LONG[ROLE["rail"][1]][0]                   # C4, at rail purlin L4
_xs4 = xbolt(3)
_xr = V_BOLTS[1][1]                                           # a slotted V rail bolt
_xf = XF[6]                                                   # a slotted flat rail bolt
_xj = CPX[STRIP_JOINT_CPS[0]] + CP_DIR[STRIP_JOINT_CPS[0]] * PB / 2       # strip joint on the C6 flange centre
_xn = CPX[STRIP_JOINT_CPS[0]] - 60
_fxc = [c for l, c in _FX if l.startswith(f"{LN(ROLE['rail'][1])} screwed down to {CN(1)} ")]   # the two screws at C2 on the −200 rail purlin
_fx = (sum(c[1] for c in _fxc) / len(_fxc), sum(c[2] for c in _fxc) / len(_fxc))
CLOSE = [  # id, stage, target, az, el, d, caption, extra
    ("p1b", 1, (_x4 + 40, -BEP_W + 40, 110), 55, 18, 560, f"{CN(3)} at the right-hand edge, looking in: the edge bracket, {w(len(EB_UP))} {BOLT.split(' ×')[0]} through each purlin.", dict(tint=.25)),
    ("p1c", 1, (-300, -1500, 0), 215, 32, 1900, "Cross purlins hidden: the packs (red), centred where the web lines cross, and under the base edge purlin on the same web lines.", dict(tint=.15, hideT=["cp"], hi="shim")),
    ("p2b", 2, (_x4 + 40, _w4 + 20, Z_C - 30), 45, 30, 650, f"{CN(3)} at the y = {sp(_w4)} rail line: leg A bolted to the cross purlin, leg B up.", {}),
    ("p2c", 2, (CPX[0] - 20, RAILY[2] + 15, 105), 205, 16, 620, f"{CN(0)} from the front at the y = {sp(RAILY[2])} rail line: a bearing stiffener ({MK['bsc']}, red) standing inside it, under the rail purlin web line.", dict(hi="bsc")),
    ("p3b", 3, (CPX[1] + 30, _w4 + 40, Z_S + 30), 40, 26, 460, f"{CN(1)} at the y = {sp(_w4)} rail line: the rail purlin straight on the cross purlin, its web against leg B. No bolt and no clamp yet.", {}),
    ("p3c", 3, (parts.EPS_X[5], -EPS_Y, EPS_Z), 240, 45, 520, "The edge purlin from outside, its top half cut away: a screw (red) down through its bottom flange into the base edge purlin.", dict(cz=330, hi="eps", tint=.3)),
    ("p3d", 3, (CPX[0] - 15, RAILY[2] + 30, Z_S + 10), 140, 20, 720, f"The front end of a rail purlin over {CN(0)}: its bearing stiffener ({MK['bsl']}, red) right over {CN(0)}'s web, and the one inside {CN(0)} under it.", dict(cy=RAILY[2] + 90, hi="bsl", tint=0)),
    ("p4b", 4, (_xj, -560, Z_ST), 120, 25, 450, f"Cut along the floor at {CN(STRIP_JOINT_CPS[0])}: two strips butt on the flange, a screw row each side.", dict(cy=-560, hi="ss")),
    ("p4c", 4, (_xn, -2030, Z_ST + 20), 200, 20, 800, f"Cut across the edge in front of {CN(STRIP_JOINT_CPS[0])}: the {sp(STRIP_W[0])} strip, one screw per cross purlin.", dict(cx=_xn, hi="ss")),
    ("p4d", 4, (_fx[0], _fx[1], Z_S + 10), -110, 58, 430, f"Fixed crossing at {CN(1)}, the top purlin cut off above its bolt: the bolt through leg B and the two screws (red) down through both flanges.", dict(cz=Z_S + 80, hi="fxs")),
    ("p4e", 4, (_xs4, _w4 - 10, Z_HB), 170, 12, 420, f"Sliding crossing at {CN(3)}, cut through the bolt: the sleeve (red) in the slot, standing on the purlin web.", dict(cx=_xs4, hi="slv")),
    ("p5b", 5, (40, -1235, Z_S + 110), 215, 45, 620, f"Top flanges cut away: the x = {sp(X_NF)} noggin coped past the lips of {LN(ROLE['rail'][0])}, and its cleat.", dict(cz=Z_P - 30, hi="ncl")),
    ("p5c", 5, (XT, -1500, Z_S + 110), 215, 30, 1700, f"Right front corner, looking in: the front closer (x = {sp(XT)}) and the noggin under the front wall.", {}),
    ("p6b", 6, (2500, -600, Z_ST + 80), 200, 22, 1300, f"Cut across the floor: soft roll inside each C; slab {SLAB['T']} then {SLAB2['T']} on the strips, flush with the purlin tops.", dict(cx=2500)),
    ("p7b", 7, (_xr, -225, Z_P + 16), -165, 18, 420, "The V rail, cut through a slotted bolt: rivnut, packer strips, sleeve (red), base bar, washer. The pans lie on the purlin flange both sides.", dict(cx=_xr, hi="rns")),
    ("p7c", 7, (_xf, -1200, Z_P + 6), -200, 14, 330, "The flat rail, cut through a bolt: folded channel, flat bar, bolt head flush.", dict(cx=_xf)),
    ("p7e", 7, (XR_X[0], -215, Z_P + 20), -215, 38, 620, "A cross rail for the transfer car, through the gap in the V rail. The car's own filler, not shown, stands in the gap.", dict(hi="xr", tint=.2)),
    ("p7d", 7, ((TC["x0"] + TC["x1"]) / 2, -(TC["y0"] + TC["y1"]) / 2, Z_P), 215, 45, 1300, f"Beside the doors: the threshold cover ({MK['tcv']}, red), chequer plate, 3 above the apron plates, on the front closer and the wall purlin, over the wool.", dict(hi="tcv")),
    ("p8b", 8, (-400, 0, Z_P + 4), -145, 38, 1650, "The apron: the V rail and the flat rail carried out in front of the doors, with 3 mm plates between and beside them.", dict(tint=.5)),
    ("p8c", 8, (4, -200, Z_V - 27), -205, 40, 620, "Door line: the square gap between the apron rail and the oven's rail.", {}),
    ("p8d", 8, ((CC["x0"] + CC["x1"]) / 2, (CC["y0"] + CC["y1"]) / 2, Z_C), 210, 40, 1700, f"Beside the apron: the corner cover ({MK['cpc']}, red), a step down at cross purlin level, on {CN(0)}, the base edge purlin and its ledge.", dict(hi="cpc")),
    ("p9b", 9, (3000, 2030, 300), 205, 18, 1150, "Cut across the left-hand edge, outer insulation hidden: the side flashing (red) over the open sides of the edge purlin and the base edge purlin; the wall panel in its track on the wall purlin.", dict(cx=3000, hideT=["outer"], hi="fls")),
    ("p9c", 9, (30, 1640, Z_P + 11), 18, 30, 900, "Inside the front corner: the notched pan, the front and side tracks.", dict(tint=.05)),
    ("p9d", 9, (25, TRACK_F["sy"][0], Z_P + 10), 80, 14, 520, f"Cut along the front wall at a base screw: the {TRACK_F['t']:g} track ({MK['trkf']}) on the x = 0 noggin, a wafer screw (red) into the noggin flange, the panel on its gasket.", dict(cy=TRACK_F["sy"][0], hi="tsfa", tint=.05)),
    ("dcs", 7, (STOP["x"] + 30, -1200, Z_P + 30), -215, 25, 720, f"End stop at x = {sp(STOP['x'])}, standing behind the rail, bolted to the purlin web.", dict(tint=0)),
]
CAPTION = {v[0]: v[6] for v in CLOSE}


def views():
    out = []
    for k in range(1, len(parts.PHASES) + 1):
        p_, t_ = parts.cam(*OVER[0], *OVER[1:])
        out.append(dict(id=f"p{k}", name=f"Stage {k}: {parts.PHASES[k - 1]}", stage=k, p=p_, t=t_, tint=.6))
    for id_, st, tgt, az, el, d, cap, kw in CLOSE:
        p_, t_ = parts.cam(*tgt, az, el, d)
        out.append(dict(id=id_, name=cap, stage=st, close=True, p=p_, t=t_, **{"tint": .4, **kw}))
    p_, t_ = parts.cam(*OVER[0], *OVER[1:])
    out.append(dict(id="cover", name="The floor, built", stage=8, p=p_, t=t_, tint=0))
    return out


if len(sys.argv) > 2 and sys.argv[1] == "--views":
    json.dump(views(), open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
    print("views", len(views()), "->", sys.argv[2])
    sys.exit(0)

STAGE = sys.argv[1]
_CLASH = parts.clashes(_DB)


def render(d, cls="", style_attr=""):
    """One drawing from plans.json as inline SVG: the same markup as plans.render (plans.py is not imported here,
    because importing it rebuilds the whole drawing set)."""
    x0, y0, w_, h_ = d["vb"]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {w_:.0f} {h_:.0f}" class="pl {cls}" '
            f'{style_attr} role="img" aria-label="{d["title"]}"><title>{d["title"]}</title>{d["body"]}</svg>')


def img(name, w=1500):
    im = Image.open(os.path.join(STAGE, name + ".png")).convert("RGB")
    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=84)
    return f'<img src="data:image/jpeg;base64,{base64.b64encode(b.getvalue()).decode()}" alt="">'


def dwg(key, maxw_mm, maxh_mm=None):
    d = D.get(key)
    if not d:
        print(f"WARNING: drawing '{key}' is not in plans.json: placeholder used")
        hh = maxh_mm or maxw_mm * .45
        return (f'<div class="dwg nodwg" style="width:{maxw_mm:.1f}mm;height:{hh:.1f}mm">'
                f'<span>See plan sheet {SHEET_OF.get(key, "")}</span></div>')
    w = min(maxw_mm, d["wmm"] * 1.6)
    h = w * d["hmm"] / d["wmm"]
    if maxh_mm and h > maxh_mm:
        h = maxh_mm; w = h * d["wmm"] / d["hmm"]
    return f'<div class="dwg">{render(d, style_attr=f"""style="width:{w:.1f}mm;height:{h:.1f}mm" """)}</div>'


def ul(items, cls="dots"):
    return f'<ul class="{cls}">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def ol(items, start=1):
    return f'<ol class="steps" start="{start}">' + "".join(f"<li>{i}</li>" for i in items) + "</ol>"


def need(rows):
    return '<table class="need"><thead><tr><th>Mark</th><th>Item</th><th>Qty</th></tr></thead><tbody>' + \
        "".join(f"<tr><td>{m}</td><td>{html.escape(t)}</td><td>{q}</td></tr>" for m, t, q in rows) + "</tbody></table>"


def checks(items):
    return '<div class="box check"><h4>Check before you move on</h4><ul class="tick">' + "".join(f"<li>{i}</li>" for i in items) + "</ul></div>"


def watch(items):
    return '<div class="box warn"><h4>Watch out</h4>' + ul(items) + "</div>"


def hold(text, title="Hold point", cls=""):
    return f'<div class="box hold{cls}"><h4>{title}</h4><p>{text}</p></div>'


# ------------------------------------------------------------------ layout: estimated heights, so no page overflows
CPM = 0.60            # characters per mm of line at 8.3 pt (Chromium sets at most 0.63 in these columns: kept below that)
LH = 3.93             # line height at 8.3 pt, mm
BUDGET = 166          # mm a column may fill: the page body is 169.6
W_RIGHT, W_COL2, W_COL3 = 147, 133, 86.3                     # phase page right column; two- and three-column pages
W_DCL, W_DCR = 146.7, 120.3                                  # the design check page (1.22fr and 1fr)
HOLD_INLINE = 60      # hold boxes up to this tall go at the top of the phase page; taller, on a page of their own


def _plain(s):
    return html.unescape(re.sub(r"<[^>]+>", "", str(s)))


def nlines(s, wmm, pt=8.3, k=1.0):
    """Lines a text takes in a column wmm wide at pt (k under 1 for bold or capitals)."""
    t = _plain(s).strip()
    return max(1, math.ceil(len(t) / (CPM * k * wmm * 8.3 / pt))) if t else 0


def U(html_, h, kwn=False, tag=None):
    """A block that never splits; h(w) is its height in a column w wide. kwn: keep with the next block."""
    return dict(t="raw", html=html_, h=h, kwn=kwn, tag=tag)


def H3(title, tag=None):
    t = nb(title)
    return U(f"<h3>{t}</h3>", lambda w: 8.7 + (nlines(t, w, 10) - 1) * 4.75, kwn=True, tag=tag)


def LIST(items, cls="steps", start=1, cont=None):
    """A list that may split between columns: one unit per item. cont: the heading for its continuation in a new column."""
    g, out = object(), []
    ind, mb = (5, 1.0) if cls == "steps" else (4.5, 1.1)
    for i, it in enumerate(items):
        it = nb(it)
        out.append(dict(t="li", g=g, cls=cls, num=start + i, first=i == 0, cont=cont, html=it,
                        h=lambda w, it=it: nlines(it, w - ind) * LH + mb))
    return out


def TABLE(head, rows, cls="need wrap", pt=8.0, cont=None, nowrap=(False, True), bold=True):
    """A table that may split between columns, its head repeated: one unit per row of cell html."""
    g, ncol = object(), len(head)
    lh = pt * 1.34 * 25.4 / 72
    pad = 1.66 if pt >= 8 else 1.25
    rows = [[nb(str(c)) for c in r] for r in rows]
    thead = "<thead><tr>" + "".join(f"<th>{h_}</th>" for h_ in head) + "</tr></thead>"
    longest = [max(len(_plain(r[i])) for r in rows) for i in range(ncol)]

    def widths(wd):
        fixed = [longest[i] * 1.65 * pt / 8.3 + 3 if nowrap[i] else None for i in range(ncol)]
        free = wd - sum(f for f in fixed if f) - 3 * sum(1 for f in fixed if f is None)
        tot = sum(longest[i] for i in range(ncol) if fixed[i] is None) or 1
        return [fixed[i] or max(18, free * longest[i] / tot) for i in range(ncol)]

    def rh(wd, r):
        ws = widths(wd)
        return max(1 if nowrap[i] else nlines(r[i], ws[i], pt, .9 if (i == 0 and bold) else 1) for i in range(ncol)) * lh + pad

    return [dict(t="tr", g=g, cls=cls, head=thead, first=j == 0, cont=cont, html="<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>",
                 open=lh + 1.7, h=lambda wd, r=r: rh(wd, r)) for j, r in enumerate(rows)]


def BREAK():
    return dict(t="break")


def _cost(u, wd, col):
    h = u["h"](wd)
    if u["t"] in ("li", "tr") and (not col or col[-1].get("g") is not u["g"]):
        h += u.get("open", 0)
        if not col and not u["first"] and u.get("cont"):
            h += 8.7
    return h


EST = {}                                                     # estimated height of each column (MANUAL_DEBUG=1 prints it in the page)
DEBUG = os.environ.get("MANUAL_DEBUG") == "1"


def eh(col):
    return f' data-eh="{EST.get(id(col), 0):.1f}"' if DEBUG else ""


def pack(units, widths, budget=BUDGET):
    """Fill columns in order, widths[i] wide (the last width repeats); return the units of each column."""
    cols, col, used, k = [], [], 0.0, 0
    width = lambda: widths[min(len(cols), len(widths) - 1)]
    while k < len(units):
        u = units[k]
        if u["t"] == "break":
            if col:
                EST[id(col)] = used; cols.append(col); col, used = [], 0.0
            k += 1
            continue
        h = _cost(u, width(), col)
        need_ = h
        if u.get("kwn") and k + 1 < len(units) and units[k + 1]["t"] != "break":
            need_ += _cost(units[k + 1], width(), col + [u])
        if col and used + need_ > budget:
            EST[id(col)] = used; cols.append(col); col, used = [], 0.0
            h = _cost(u, width(), col)
        if not col and h > budget and budget >= BUDGET:
            print(f"WARNING: a block is taller than a column ({h:.0f} mm): {_plain(u['html'])[:70]}")
        if u["t"] in ("li", "tr") and not col and not u["first"] and u.get("cont"):
            col.append(U(f"<h3>{u['cont']}</h3>", lambda w_: 8.7))
        u["_w"] = width()
        col.append(u); used += h
        k += 1
    if col:
        EST[id(col)] = used; cols.append(col)
    return cols


def balanced(units, widths, budget=BUDGET):
    """Pack into at least as many columns as there are widths (blocks allowing), as evenly as the blocks allow."""
    ncol = max(min(len(widths), len(units)), len(pack(units, widths, budget)))
    tot = sum(u["h"](widths[0]) for u in units if u["t"] != "break")
    for b in range(int(tot / ncol), int(budget) + 1, 2):
        cols = pack(units, widths, b)
        if len(cols) <= ncol:
            return cols
    return pack(units, widths, budget)


def _dbg(u, html_, w_=None):
    """MANUAL_DEBUG=1: the block's estimated height on its first tag."""
    if not DEBUG or "_w" not in u:
        return html_
    return re.sub(r"^<(\w+)", lambda m: f'<{m.group(1)} data-ue="{u["h"](u["_w"]):.2f}" data-ut="{u["t"]}"', html_, count=1)


def render_col(units):
    out, i = [], 0
    while i < len(units):
        u = units[i]
        if u["t"] == "raw":
            out.append(_dbg(u, u["html"])); i += 1
            continue
        j = i
        while j < len(units) and units[j]["t"] == u["t"] and units[j].get("g") is u["g"]:
            j += 1
        grp = units[i:j]
        if u["t"] == "li":
            tag = "ol" if u["cls"] == "steps" else "ul"
            st = f' start="{u["num"]}"' if tag == "ol" else ""
            out.append(f'<{tag} class="{u["cls"]}"{st}>' + "".join(_dbg(x, f"<li>{x['html']}</li>") for x in grp) + f"</{tag}>")
        else:
            out.append(f'<table class="{u["cls"]}">{u["head"]}<tbody>' + "".join(_dbg(x, x["html"]) for x in grp) + "</tbody></table>")
        i = j
    return "".join(out)


def grid(cls, cols, ncol):
    return f'<div class="{cls}">' + "".join(f"<div{eh(c)}>{render_col(c)}</div>" for c in cols) + "<div></div>" * (ncol - len(cols)) + "</div>"


def _tags(cols):
    for c in cols:
        for u in c:
            if u.get("tag"):
                PAGE_OF[u["tag"]] = len(pages) + 1


def flow(units, specs, title, kicker, tag=None, cont=None):
    """Lay units out over as many pages as they need. specs: (grid class, column widths) for page 1, 2 …; the last repeats."""
    widths = [wd for i in range(40) for wd in specs[min(i, len(specs) - 1)][1]]
    cols, i, pno = pack(units, widths), 0, 0
    first, fresh = len(pages) + 1, True
    while i < len(cols):
        cls, ws = specs[min(pno, len(specs) - 1)]
        pc = cols[i:i + len(ws)]
        secs = [u["section"] for c in pc for u in c if u.get("section")]
        if secs and pc[0] and pc[0][0].get("section"):      # a SECTION at the top of the page names the page
            (title, kicker), cont, fresh, secs = secs[0], None, True, secs[1:]
        _tags(pc)
        page(title if fresh else (cont or f"{title}, continued"), grid(cls, pc, len(ws)), kicker, tag=tag if pno == 0 else None)
        if secs:                                            # one further down names the pages after it
            (title, kicker), cont = secs[-1], None
        i += len(ws); pno += 1; fresh = False
    return first, len(pages)


def h_items(items, wd, ind, mb):
    return sum(nlines(i, wd - ind) * LH + mb for i in items)


def check_unit(items):
    items = [nb(x) for x in items]
    return U(checks(items), lambda wd: 2.5 + .7 + 4 + 5.1 + h_items(items, wd - 6.7, 5, .8))


def watch_unit(items):
    items = [nb(x) for x in items]
    return U(watch(items), lambda wd: 2.5 + .7 + 4 + 5.1 + h_items(items, wd - 6.7, 4.5, 1.1))


def need_unit(rows):
    rows = [(m, nb(t), nb(str(q))) for m, t, q in rows]

    def h(wd):
        mw = max(len(str(m)) for m, t, q in rows) * 1.95 + 3
        qw = max(len(q) for m, t, q in rows) * 1.8 + 3
        return 5.0 + sum(nlines(t, wd - mw - qw - 3, 8.0) * 3.78 + 1.66 for m, t, q in rows)
    return U(need(rows), h)


# ------------------------------------------------------------------ hold points: where each one falls
def hold_places(when):
    """Where a hold point is shown in full, from its 'when' text: a phase number, or 'order' (the materials page)."""
    t, at = when.lower(), []
    if ("roll" in t and "roll test" not in t) or "punch" in t:
        at.append(1)
    at += [int(m) for m in re.findall(r"(?:before|in) phase (\d+)", t)]
    if "heat-up" in t or "loading racks" in t:                          # the hand-over: before the first heat-up and before loading racks
        at.append(len(parts.PHASES))
    if "order" in t:
        at.append("order")
    return at or ["start"]


HOLD_AT = {k: hold_places(when) for k, when, text in HOLDS}
HOLD_TXT = {k: (when, text) for k, when, text in HOLDS}
for _k, _at in HOLD_AT.items():
    if _at == ["start"]:
        print(f"WARNING: hold point {_k} ({HOLD_TXT[_k][0]}) falls in no phase: it is printed in full only in the design check")

pages = []
PAGE_OF = {}


def page(title, body, kicker="", text=False, tag=None):
    if tag:
        PAGE_OF[tag] = len(pages) + 1
    pages.append((title, kicker, nb(body) if text else body))


def pg(tag):
    """Page number of a tagged page, filled in once every page is laid out."""
    return f"⟦{tag}⟧"


def hp_pages(k):
    return " and ".join(pg(f"hp{k}p{a}" if isinstance(a, int) else a) for a in HOLD_AT[k])


def hold_unit(k, ref=False, tag=None, small=False, text=None, cont=False):
    """A hold point box. ref: the design check's copy, a size smaller (the full size one is on the page given).
    small: the same smaller size, for a hold point page whose longest box is too tall for a column at full size.
    text, cont: one part of a long hold point, and whether it is the continuation."""
    when, full = HOLD_TXT[k]
    text = full if text is None else text
    title = (f"Hold point {k}, continued" if cont else f"Hold point {k} · {when}") + (f" · page {hp_pages(k)}" if ref and not cont else "")
    if ref or small:
        return U(nb(hold(text, title, " ref")), lambda wd: .7 + 4 + 2 + nlines(title, wd - 6.7, 8.0, .72) * 3.78 + 1
                 + nlines(text, wd - 6.7, 7.6) * LH * 7.6 / 8.3, tag=tag)
    return U(nb(hold(text, title)), lambda wd: .7 + 4 + 2 + nlines(title, wd - 6.7, 8.6, .72) * 4.07 + 1 + nlines(text, wd - 6.7) * LH, tag=tag)


def hold_units(k, ref=False, tag=None, small=False):
    """A hold point as boxes: one, or two for a long one (the engineer's), split at the numbered item nearest its middle,
    so no box is taller than a column."""
    when, text = HOLD_TXT[k]
    bits = [text]
    if len(_plain(text)) > 2400:
        cuts = [m.start() for m in re.finditer(r" \(\d+\) ", text)]
        if cuts:
            c = min(cuts, key=lambda i: abs(i - len(text) / 2))
            bits = [text[:c], text[c + 1:]]
    return [hold_unit(k, ref, tag if i == 0 else None, small, text=t, cont=i > 0) for i, t in enumerate(bits)]


def SECTION(title, kicker, head, tag=None):
    """A new section that starts part way through a flow: a heading in the column; the pages after it take its title."""
    u = U(f'<h3 class="sec">{nb(head)}</h3>', lambda wd: 10.5 + (nlines(head, wd, 12.5) - 1) * 5.9, kwn=True, tag=tag)
    u["section"] = (title, kicker)
    return u


# ------------------------------------------------------------------ cover
page("Oven floor platform", nb(f"""
<div class="cover">
  <div class="cover-text">
    <div class="eyebrow">Construction manual · floor only · rev {REV}</div>
    <h1>Oven floor platform</h1>
    <p class="lede">Step-by-step build of the insulated floor for the RDM box oven, run at {T_RUN}&nbsp;°C. It goes with the {len(SHEETS)}-sheet A3 plan set (rev {REV}), the cutting list and the 3D model. Every mark in this manual ({MK['cp']}, {MK['strip']}, {MK['ecb']} …) is a line on the cutting list, and every quantity is counted from the 3D model of the floor.</p>
    <p class="lede"><b>New in rev {REV}:</b> the V rail and the flat rail are now on the <b>right-hand side, looking in through the oven door</b>, in line with the booth's oven lane. Revs L and M had them on the left. The frame, the folded brackets and every height are as rev M; the rails, pans, apron plates and end stops change sides. Page {pg("changes")} lists the changes.</p>
    <h3>The build, bottom to top</h3>
    <table class="stack">
      <tr><td>7</td><td>Floor pans {PAN_T}&nbsp;mm, lying on the wool, + the V rail, the flat rail and four cross rails for the transfer car</td><td>pans {Z_PAN:g}<br>flat rail {Z_F:g}<br>V rail about {Z_V:.0f}</td></tr>
      <tr><td>6</td><td>Rockwool {SLAB['T']} + {SLAB2['T']} on the strips, rasped flush with the purlin tops, + soft roll inside the purlins</td><td>{Z_W0:g} – {Z_W1:g}</td></tr>
      <tr><td>5</td><td>Noggins between the top purlins</td><td>{Z_S:g} – {Z_P:g}</td></tr>
      <tr><td>4</td><td>{SHEET_T:g}&nbsp;mm galv strips between the top purlins; then the top purlins bolted down</td><td>{Z_C:g} – {Z_ST:g}</td></tr>
      <tr><td>3</td><td>{len(LONG)} top purlins, straight on the cross purlins, webs against leg B</td><td>{Z_S:g} – {Z_P:g}</td></tr>
      <tr><td>2</td><td>Crossing cleats: {n('xcf')} fixed at {FIXC}, {n('xcs')} sliding</td><td>{CL['z0']:g} – {CL['z0'] + CL['H']:g}</td></tr>
      <tr><td>1</td><td>Base frame: {NCP} cross purlins and {w(len(BEP))} base edge purlins, on steel packs</td><td>0 – {Z_C:g}</td></tr>
    </table>
    <p class="small">Heights in mm above the underside of the cross purlins, which sit on steel packs on the slab ({SHIM}&nbsp;mm at the datum spot, {PACK_LO} to {PACK_HI} elsewhere). Concept design, not checked by an engineer: see the hold points from page {pg("open")}.</p>
  </div>
  <div class="cover-img">{img("cover", 1300)}</div>
</div>"""))

# ------------------------------------------------------------------ design check
if _CLASH:
    clash_li = f"<b>{len(_CLASH)} clash groups are still open</b> in the {sp(len(_DB.parts))}-part model. Don't build from this revision until they are fixed."
    print("WARNING: clashes", {k: len(v) for k, v in _CLASH.items()})
else:
    clash_li = (f"<b>No clashes.</b> The check runs over all {sp(len(_DB.parts))} parts in the 3D model, every bolt, nut, washer, sleeve, screw, weld and pack included, "
                "and checks the oven walls and the outer insulation against the floor top.")
UP = round(Z_PAN - parts.REV_G_PAN)
CHANGES = [
    f"<b>The rails are on the right (rev {REV}).</b> Looking in through the oven door, the V rail is {V_LANE} right of the centreline, on L4, and the flat rail {sp(F_LANE)} right, on L3. The cross rails, end stops, pans, apron plates and the slab cuts round the end stops go with them. The purlins, noggins, cleats and folded brackets have not changed.",
    f"<b>Mind the signs.</b> In these drawings y grows to the left looking in, so the rails are at y = {sp(V_LINE)} and {sp(F_LINE)}. The booth's and the transfer car's packs count y to the right: their +{V_LANE} and +{sp(F_LANE)} are the same two lines.",
    f"<b>The end stop posts</b> ({MK['stop']}) are the other hand from the rev M sheets: heel on the right, seen from the outside of the 150 leg. The A10 bracket file already shows them this way.",
    f"<b>One V rail and one flat rail.</b> The V rail stands at y = {sp(V_LINE)}, the flat rail at y = {sp(F_LINE)}, in line with the booth floor's oven lane. Nothing beside the flat rail stands higher than the pans, so the racks' wheel flanges pass.",
    f"<b>Four cross rails</b> ({MK['xr']}) at x = {', '.join(sp(x) for x in XR_X)} for the transfer car. The V rail has a {2 * V_GAP} gap at each.",
    f"<b>No loose fillers.</b> The transfer car (its pack, rev D) carries hinged fillers that drop into those gaps by themselves. The loose fillers A22, pegs F11, peg holes and hooks of rev L are gone.",
    f"<b>The first flat rail joint</b> is at x = {sp(F_SEGS[0][1])} to {sp(F_SEGS[1][0])}, 20 further in than rev L, so the car's filler slides over solid bar and not along the gap.",
    f"<b>Rail purlin webs are {RAIL_IN} inside the rail lines</b> (y = ±{V_LANE - RAIL_IN} and ±{sp(F_LANE - RAIL_IN)}), so each rail sits on the flat of the purlin's top flange.",
    f"<b>End stops</b> ({MK['stop']}) are bolted to the purlin webs, not welded: 150 × 75 × 10 angle from the booth's spare bar.",
    f"<b>Made in-house:</b> every cleat, bracket and stiffener is folded from your 3 mm strip, and the pans, apron plates and corner covers are your 3 mm sheet. The pan cover strips are gone.",
    f"<b>One section for the whole frame:</b> {ROLLED}, rolled and punched from your {GIRTH} × {PT:g} coil: {NCP} cross purlins ({MK['cp']}), {w(n('bep'))} base edge purlins ({MK['bep']}), {w(n('lp'))} rail purlins ({MK['lp']}), {w(n('wp'))} wall purlins ({MK['wp']}), {w(n('ep'))} edge purlins ({MK['ep']}) and the noggins ({MK['nog']}).",
    f"<b>Bolted, not welded.</b> Every steel joint is an {BOLT} bolt ({MK['ecb']}), galv, grade 4.6 or 8.8, with a normal nut, through the punched {HOLE} holes: {fx(MK['ecb'])} in all, all tight. Nothing is welded to a purlin: the only welds are the stitches holding the V rail to its base bar"
    + f". <b>Nothing is galvanised</b>: you coat the bare parts yourselves (hold point {HP_ORDER}).",
    f"<b>Nothing is fixed to the slab.</b> The floor stays put by its own weight: friction on its {n('shim')} steel packs: {PACK_CP} under the cross purlins, each centred where two webs cross, and {PACK_BEP} under the base edge purlins, packed from a slab survey (hold point {HP_SLAB}). No grout: the packs are the permanent bearing. The engineer checks this (hold point {HP_ENG}).",
    f"<b>Top purlins straight on the cross purlins</b>, with no plate between. A crossing cleat in each corner keeps the purlin in line and holds it down: {n('xcf')} fixed ({MK['xcf']}) at {FIXC}, each with {w(FXS_PER)} screws flange to flange as well, and {n('xcs')} sliding ({MK['xcs']}) at {SLIDEC}, with a {CL_SLIDE['slot_w']} slot and a sleeve ({MK['slv']}), so the bolt is tight and the cleat still slides.",
    f"<b>Strips, then bolts.</b> The top purlins go on against leg B with no bolts or clamps; the strips go in, then the leg B bolts pull the webs onto leg B.",
    f"<b>Bearing stiffeners</b> ({MK['bsl']}): the rail purlins end {BEAR_END} past {CN(0)}'s web, so one stands inside each rail purlin's end over {CN(0)}'s web, and one inside {CN(0)} under it.",
    f"<b>The edges.</b> A full-height edge bracket ({MK['ecl']}) joins each cross purlin to the base edge purlin with {w(n('ecb') // n('ecl'))} bolts. The edge purlins ({MK['ep']}) are turned open side out and sit straight on the base edge purlins, held down by {n('eps')} screws ({MK['eps']}).",
    f"<b>Strips, not a full sheet.</b> {n('strip')} strips ({MK['strip']}) of {SHEET_T:g} from {_S['strip_sheets']} sheets, only in the {w(len(SROWS))} bays between the top purlins, with no holes or notches."
    + (f" On {SS_C2} they are screwed at {SS_C2P}: there they also hold {SS_C2} back as the floor heats up." if SS_C2 else ""),
    f"<b>Insulation up to the pans.</b> Slab {SLAB['T']} ({MK['wool1']}) then {SLAB2['T']} ({MK['wool2']}), rasped flush with the purlin tops: the floor pans lie on the wool.",
    f"<b>The floor is about {UP} higher</b> than on the first drawings RDM saw: pans at {Z_PAN:g}, rail tops about {Z_V:.0f}. RDM need to know (hold point {HP_RDM}).",
    f"<b>The front wall is the oven's fixed point:</b> it stands {WALL_F_UP:g} higher than the side walls, in a {TRACK_F['t']:g} track ({MK['trkf']}) whose legs bear on the panels (hold point {HP_RDM}).",
    f"<b>End stops with a buffer</b> on each stop or on each rack, sized by the engineer (hold point {HP_ENG}). <b>Covers</b> beside the doors: a threshold cover ({MK['tcv']}) over the wool, 3 above the apron plates, and a corner cover ({MK['cpc']}) a step down beside the apron.",
    f"<b>Deeper flashing</b> over the open sides of the purlins, folded round their front ends; the rear one moves with the floor and stays off the slab.",
]


def fixplan(wmm=124):
    """Plan of the frame from the model: where it is fixed, where it slides, and the end stops."""
    s = wmm / (X1 - X0)
    mx, my = 260, 700                                         # margins in plan mm (labels)
    vb = (X0 - mx, -EDGE - my, X1 - X0 + 2 * mx, 2 * EDGE + 2 * my)
    hmm = vb[3] * s
    fs = 2.3 / s                                              # 2.3 mm text
    lw = .22 / s
    o = [f'<rect x="{X0}" y="{-EDGE}" width="{X1 - X0}" height="{2 * EDGE}" fill="#f6f7f8" stroke="#888" stroke-width="{lw}"/>']
    for k, x in enumerate(CPX):                               # cross purlins: web and flange
        xa, xb = sorted((x, x + CP_DIR[k] * PB))
        o.append(f'<rect x="{xa}" y="{-CP_HALF}" width="{xb - xa}" height="{2 * CP_HALF}" fill="#cfd5d9" stroke="none"/>')
    for wy, d_, xa, xe, role, t in LONG:                      # top purlins
        ya, yb = sorted((-wy, -wy - d_ * PB))
        o.append(f'<rect x="{xa}" y="{ya}" width="{xe - xa}" height="{yb - ya}" fill="#9aa3aa" stroke="#555" stroke-width="{lw * .6}"/>')
    for i, (wy, d_, xa, xe, role, t) in enumerate(LONG):      # cleats: fixed red, sliding open
        if role == "edge":
            continue
        for k in CLEATED_CPS:
            if xa < CPX[k] < xe:
                r = 85 if k in FIXED_CPS else 55
                f = "#d2452a" if k in FIXED_CPS else "#fff"
                o.append(f'<circle cx="{xbolt(k)}" cy="{-wy}" r="{r}" fill="{f}" stroke="#111" stroke-width="{lw * .8}"/>')
    for y in VR:                                              # end stops
        o.append(f'<rect x="{STOP["x"]}" y="{-y - 90}" width="{STOP["a"]}" height="180" fill="#d2452a" stroke="#111" stroke-width="{lw * .8}"/>')
    wx0, wx1 = WALL["front"][0], WALL["rear"][1]              # oven walls, dashed
    o.append(f'<rect x="{wx0}" y="{-WALL["side"][1]}" width="{wx1 - wx0}" height="{2 * WALL["side"][1]}" fill="none" stroke="#1f5f86" stroke-width="{lw}" stroke-dasharray="{90} {60}"/>')
    T = lambda x, y, t_, a="middle", c="#111", b="": o.append(f'<text x="{x}" y="{y}" font-size="{fs}" text-anchor="{a}" fill="{c}" {b}>{t_}</text>')
    yb = EDGE + fs * 1.15
    for k in (0, 1, 2, NCP - 2, NCP - 1):
        T(CPX[k] + CP_DIR[k] * PB / 2, yb, CN(k))
    T((CPX[2] + CPX[NCP - 2]) / 2, yb, f"cross purlins every {CPX[3] - CPX[2]}", c="#555")
    yt = -EDGE - fs * .45
    T(X0, yt, f"x = {sp(X0)}", "start", "#555")
    T(0, yt - fs * 1.1, "door line x = 0", "start", "#1f5f86")
    T(STOP["x"] + STOP["a"] / 2, yt, f"end stops x = {sp(STOP['x'])}", "end", "#d2452a", 'font-weight="700"')
    T(X1, yt - fs * 1.1, f"x = {sp(X1)}", "end", "#555")
    ya = -(RAILY[2] + RAILY[3]) / 2 + 80                      # in the bay between the two +y rail purlins
    x_a, x_b = 3200, 7600
    o.append(f'<line x1="{x_a}" y1="{ya}" x2="{x_b}" y2="{ya}" stroke="#d2452a" stroke-width="{lw * 2.2}"/>'
             f'<path d="M{x_b + 260} {ya} L{x_b} {ya - 110} L{x_b} {ya + 110} Z" fill="#d2452a"/>')
    T((x_a + x_b) / 2, ya - fs * .5, f"grows toward the rear: about {GROW20} at {CN(SLIDE_K[-1])}, {GROW} at the rear end", c="#d2452a", b='font-weight="700"')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb[0]} {vb[1]} {vb[2]} {vb[3]}" style="width:{wmm}mm;height:{hmm:.1f}mm" '
            f'role="img" aria-label="Fixed point and end stops"><title>Fixed point and end stops</title>{"".join(o)}</svg>'), hmm


KEY = nb(f'<p class="key"><span class="dot fx"></span> fixed cleat, round hole ({n("xcf")}) &nbsp; <span class="dot sl"></span> sliding cleat, slot and sleeve ({n("xcs")}) &nbsp; '
         f'<span class="bar"></span> end stop ({n("stop")}) &nbsp; <span class="dash"></span> oven walls</p>')
STAY = [
    f"<b>Weight and friction.</b> Nothing is fixed to the slab. The floor, the oven and the racks press the frame onto its {n('shim')} packs, and friction holds it. Pushes and knocks reach the packs through the fixed point.",
    f"<b>The fixed point: {FIXC}.</b> The {n('xcf')} fixed cleats (round holes, bolts tight) and {n('fxs')} flange screws tie the top purlins to the base frame, which stays cold. Both cross purlins are cold, in front of the door line. The apron front noggin is screwed down to {CN(0)} as well.",
    f"<b>Everything behind slides.</b> The top purlins rest on the cross purlins and grow toward the rear when hot: about {GROW20} at {CN(SLIDE_K[-1])}, where the slot gives {TRAVEL}, and {GROW} at the rear end, where {REAR_FREE} is kept clear. {LASTC} has no cleats.",
    f"<b>The end stops</b> are bolted to the rail purlin webs, top {STOP_TOP:.0f}. A buffer goes on each stop face, or on each rack, sized by the engineer from the rack mass and push speed (hold point {HP_ENG})"
    + (f", so a knock reaches the stop as no more than about {STOP_KN} kN" if STOP_KN else "")
    + ". From the stop it goes through its four bolts into the rail purlin web, along the purlin to the fixed point, and through the base frame to the packs.",
]
CHECKED = [
    clash_li,
    f"Every bolt has at least {MINPAST:g} mm of thread past its nut ({MINNAME[0].lower() + MINNAME[1:]}). Sheets {SH_CONN} and {int(SH_CONN) + 1:02d} list every joint ply by ply.",
    f"A sliding cleat gives {TRAVEL} of travel from where its bolt sits at {BOLT_T} °C. The top purlins need about {GROW20} at {CN(SLIDE_K[-1])} at {T_RUN} °C, measured from the {CN(max(FIXED_CPS))} bolts.",
    f"The sleeve is {SLV_PROUD:g} longer than the cleat is thick. The bolt clamps the sleeve on the purlin web; the cleat slides between the web and the {WB} OD washer, even with paint on both. A {FEELER} feeler checks it at every sliding crossing.",
    f"The rear closer and the purlin ends move out about {GROW} when hot: {REAR_FREE} is kept clear behind x = {sp(X1)}.",
    f"The two slab layers, {SLAB['T']} + {SLAB2['T']}, stand about {WOOL_PROUD:.0f} proud of the {sp(round(WOOL_ROOM, 1))} between the strips and the purlin tops, so layer 2 is rasped flush: the pans lie on the wool, and it never lifts them.",
    f"The {WALL['side'][1] - WALL['side'][0]} wall panels stand in a {TRACK['inside']} track on the {PB} wall purlin flange. The side tracks run {TRK_PAST} past the rear wall, so the side panels stay on them whichever way the oven and the floor move.",
]
KNOW = [
    "<b>Heat.</b> The top purlins sit straight on the cross purlins, so some heat runs down their webs into the base frame and the slab under it. The slab will run warm under the frame. That is fine for concrete.",
    f"<b>The oven and the floor move at the rear wall.</b> There they move {('up to about ' + REAR_MOVE + ' ') if REAR_MOVE else ''}relative to each other, either way: the oven ahead while heating (its panels heat first and grow about {OVENGROW}), the floor ahead while cooling. At the front wall they hardly move. That is why only the front wall is fixed to the floor, in its {TRACK_F['t']:g} track.",
    f"<b>The purlins slide on the cross purlins.</b> Every bolt is done up tight, the sliding ones on their sleeves. At the first heat-up the sliding bolts move away from the heel end of their slots: up to about {GROW20} at {CN(SLIDE_K[-1])}.",
]
_plan, _plan_h = fixplan(W_DCR - 1.5)
DCIMG = (f'<div class="dcimgs"><figure>{img("p4d", 900)}<figcaption>Fixed crossing at {CN(1)}: bolt and two screws.</figcaption></figure>'
         f'<figure>{img("dcs", 900)}<figcaption>End stop bolted to the purlin web.</figcaption></figure></div>')
HOLD_INTRO = nb(f"<p>Stop at each one until it is cleared. The engineer's is last; each one is printed again where it falls.</p>")
dc_first, dc_last = flow(
    [H3(f"Changed in revs L, M and {REV}")] + LIST(CHANGES) + [BREAK(),
     H3("How the floor stays put"), U(f'<div class="plan">{_plan}</div>{KEY}', lambda wd: _plan_h + 10.5), U(DCIMG, lambda wd: 42)]
    + LIST(STAY, "dots", cont="How the floor stays put, continued")
    + [H3("Checked and fine")] + LIST(CHECKED, "dots", cont="Checked and fine, continued")
    + [H3("Know this")] + LIST(KNOW, "dots", cont="Know this, continued")
    + [H3("Still open: the hold points", tag="open"), U(HOLD_INTRO, lambda wd: nlines(HOLD_INTRO, wd) * LH + 2)]
    + [u for k, when, text in HOLDS for u in hold_units(k, ref=True)],
    [("cols2w", [W_DCL, W_DCR]), ("cols2", [W_COL2, W_COL2])], "Design check", "What changed, how it stays put, what is still open", tag="changes")
if PAGE_OF.get("open", 0) > dc_first + 2:
    print("WARNING: the design check runs long before the hold points start")

# ------------------------------------------------------------------ before you start
POS = [
    f"<b>x</b>: along the oven, from the <b>door line</b> (the outside face of the front wall panel). Positive goes into the oven. The frame runs from x = {sp(X0)} to {sp(X1)}.",
    f"<b>y</b>: across, from the oven <b>centreline</b>. The platform runs from y = {sp(-EDGE)} to +{sp(EDGE)}. Looking in through the door, <b>minus y is on the right</b>: that is the rail side.",
    f"<b>Heights</b>: from the underside of the cross purlins, which sit on steel packs ({SHIM} mm at the datum spot, {PACK_LO} to {PACK_HI} elsewhere).",
    f"<b>C1 … C{NCP}</b> are the cross purlins from the front. <b>L1 … L{len(LONG)}</b> are the top purlins from the right to the left, looking in (from y −): {LNAMES['edge']} edge, {LNAMES['wall']} wall, {LNAMES['rail']} rail purlins.",
]
TOL = [("Frame level (cross purlin tops)", f"±{LEVEL_TOL} over {LEN_M}"),
       ("Frame square (diagonals)", f"within {SQUARE_TOL} of each other"),
       (f"Each cross purlin back on its mark, one tape from x = {sp(X0)}", "±2"),
       ("Cleat leg B faces on their string line", "±1, plumb"),
       ("Top purlin web on its line", f"±2 over {LEN_M}"),
       ("Rail purlin tops, at every crossing", f"±{RAIL_LEVEL_TOL:g} of the level line"),
       (f"Sliding cleat bolt, at {BOLT_T}&nbsp;°C", f"about {HEEL} from the heel end of its slot"),
       ("Rockwool top", f"{RASP + ' below the purlin tops, ' if RASP else ''}never proud"),
       ("Rail straightness", "±1 in any 3 m"),
       ("Rail gauge (pair)", f"{sp(abs(VR[1] - VR[0]))} ±2"),
       ("Flat rail top below the V rail apex", f"{Z_V - Z_F:.0f} ±1"),
       (f"V rail bolt sleeve in its slot, at {BOLT_T}&nbsp;°C", "±1 of centre")]
SAFETY = [
    "<b>Weld before coating.</b> The V rails are welded to their base bars bare, then coated. Nothing else is welded.",
    "<b>Never weld to a purlin</b>, a cleat or a bolt.",
    f"<b>Welds, the full list:</b> {n('weld')} stitches, 50 long, holding the V rail ({MK['vr']}, {MK['vrc']}) to its base bars. No other weld in the floor. The transfer car's pack welds its key bars to cross rails 1 and 4: clean and touch up the coating there after.",
    "<b>Rockwool</b>: gloves, P2 mask, long sleeves and eye protection when cutting and rasping.",
    (f"<b>Crawl boards from phase {CRAWL_PH} on.</b> The {SHEET_T:g} strips, the wool and a single purlin flange won't take a person: see page {pg(f'ph{CRAWL_PH}w')}." if CRAWL_PH else
     f"<b>{SHEET_T:g} strips</b>: don't stand on them between the cross purlins."),
    "<b>Cut, coped and punched edges</b> are sharp. Deburr them.",
]
LIFT = [f"The {ROLLED} weighs about {KGM:.2f} kg/m: a {sp(X1 - X0)} purlin about {round(KGM * (X1 - X0) / 1000)} kg (three people, carried on edge so it doesn't twist), a cross purlin about {round(KGM * 2 * CP_HALF / 1000)} kg."]
SURVEY = [
    f"Clean the slab. Mark the <b>door line</b> (x = 0), the oven <b>centreline</b> (y = 0) and the frame outline: {sp(X1 - X0)} long from {-X0} in front of the door line, {sp(2 * EDGE)} wide out to out. Its diagonals are about <b>{sp(DIAG_OUT)}</b>, equal within {SQUARE_TOL}. (The steel is squared later on the base edge purlins' web backs, about {sp(DIAG)}: hold point {HP_SQUARE}, page {hp_pages(HP_SQUARE)}.)",
    f"Chalk the <b>web lines</b>: the backs of the cross purlin webs (x = {runs(CPX[:-1])} and {sp(CPX[-1])}) and the top purlin webs (y = {pm(WEB_Y)}). The {PACK_CP} cross purlin packs go <b>centred where they cross</b>. The {PACK_BEP} base edge purlin packs go centred on the same cross purlin web lines, flush with the platform edge. All {PACK_SIDE} × {PACK_SIDE}.",
    f"<b>Survey it</b> as hold point {HP_SLAB} sets out (page {hp_pages(HP_SLAB)}): cores, a plan of the joints and cracks with the pack spots on it, and a level at every pack spot and along the flashing lines. "
    f"Write the levels down (sheet {SHEET_OF.get('frame', '')} has a table for the packs). {DATUM}"
    + (f" Along the flashing lines, mark to grind any spot more than {EDGE_GR:g} above the datum: it would come within {HEM_CLEAR} of a hem." if EDGE_GR is not None else ""),
    f"Work out each pack: at most {MAXPL} plates of {PLATES}, thickest on top (any size from {PACK_LO} to {PACK_HI}), and write its size on the table. Order the plates by thickness{', plus ' + PACK_SPARE + ' %' if PACK_SPARE else ''} (hold point {HP_ORDER}).",
]
HPROWS = [[f"<b>{k}</b> {when[0].upper() + when[1:]}", f"page {hp_pages(k)}"] for k, when, text in HOLDS]
TOOLS = [[xx(t), xx(q)] for t, q in _S["TOOLS"]]
ALSO = [
    f"Your roll-former and punch, for every {ROLLED} part",
    "The cleats, brackets and stiffeners are folded and holed in-house from your 3 mm strip, to the files in brackets-dxf. The end stops are cut from the booth's spare 150 × 75 × 10 angle",
    "Angle grinder with a diamond cup wheel (slab high spots), cutting and flap discs; cut-off saw for the rail angle and the ledges",
    "Chalk line, straightedge and a square",
    "Impact driver with a short nutsetter, for the self-drillers",
    f"For the rivnuts: a {FIX_HOLE} transfer punch and two centring slugs (shop made); M10 sockets, 6 and 4 hex keys for the countersunk rail bolts, an M6 countersunk rivnut tool head and a 20 countersink",
    *([f"A {PLUG} plug (a short turned bar), to check every cleat slot before it is fitted"] if PLUG else []),
    "Welder, for the V rail stitches only, before coating",
    "Long insulation knife and a rasp board; sealant gun",
]
HPNOTE = nb(f'<p class="small">Each one is printed in full on the page given, and all {w(len(HOLDS))} together from page {pg("open")}.</p>')
def qty(q):
    """A quantity as printed: 1830 -> 1 830; text stays as it is."""
    if isinstance(q, (int, float)) or re.fullmatch(r"\d{4,}", str(q)):
        v = float(q)
        return sp(int(v), "d") if v.is_integer() else sp(v)
    return q


ORDER = [[html.escape(re.sub(r"\bm2\b", "m²", xx(a.strip()))), qty(q)] for a, q in _S["ORDER"]]
FIXT = [[m, html.escape(FIXD[m]), qty(q)] for m, d, q, where in _S["FIX"]]
MODEL = [
    f"Every quantity here is counted from the 3D model. The cutting list (sheet {SH_CUT}) gives every piece of steel with its length and holes; sheet {SH_STOCK} gives the strips, pans, flashing, insulation and fixings.",
    f"Coil: {round(_S['coil_m'])} m of {ROLLED} covers the {COIL_USE}.",
    f"Strips: {_S['strip_sheets']} sheets of {sp(STRIP_SHEET[0])} × {sp(STRIP_SHEET[1])} give all {n('strip')} strips. Pans: {PAN_NEST}.",
    f"Rockwool: {_S['slabs1']} slabs of {SLAB['T']} for layer 1 and {_S['slabs2']} of {SLAB2['T']} for layer 2, {_S['slabs']} in all, cut lane by lane.",
    f"Pack plates are ordered from your slab survey (page {pg('start')}), not from this list.",
]
FINISH = ([f"<b>Hot-dip galvanised</b> to {GALV_STD}: every part on the galvanising line of the stock list, after it is cut, holed and welded (hold point {HP_ORDER}). Deburr everything before it goes."]
          if GALV_STD and GALV_LIST else []) + [
    f"<b>Not galvanised.</b> Nothing goes to a galvaniser: you coat the bare steel parts yourselves (spray or similar); a coating on parts inside the hot box must be rated 200 °C or more. Deburr everything first.",
    f"The purlins and noggins ({ROLLED_MK}) are rolled from your coil and need nothing.",
    f"The stiffeners ({MK['stf']}, {MK['bsc']}) are cut to the clear height measured in phase 1.",
]   # the slot plug after galvanising is in "Also have" and phase 2
# Before you start, then what to order: one flow, so the order starts in the first free column
flow([H3("How positions are given")] + LIST(POS, "dots")
     + [H3("Tolerances")] + TABLE(["Item", "Within"], TOL, "need wrap free", nowrap=(False, False), cont="Tolerances, continued")
     + [H3("Safety")] + LIST(SAFETY, "dots", cont="Safety, continued")
     + [H3("Lifting")] + LIST(LIFT, "dots")
     + [H3("Slab survey, before anything else")] + LIST(SURVEY, cont="Slab survey, continued")
     + [H3("Hold points")] + TABLE(["Hold point", "Page"], HPROWS, "need wrap", nowrap=(False, True), cont="Hold points, continued")
     + [U(HPNOTE, lambda wd: 2 + 3.6 * nlines(HPNOTE.replace("⟦open⟧", "10"), wd, 7.5))]
     + [H3("Tools")] + TABLE(["Tool", "Qty, use"], TOOLS, "need wrap free", nowrap=(False, False), cont="Tools, continued")
     + [H3("Also have")] + LIST(ALSO, "dots", cont="Also have, continued")
     + [SECTION("Before you start: what to order", "Materials", "What to order", tag="order")]
     + [H3("Stock to order")] + TABLE(["Stock", "Qty"], ORDER, "need wrap small", pt=7.3, cont="Stock to order, continued")
     + [H3("Finish")] + LIST(FINISH, "dots", cont="Finish, continued")
     + [H3("Fixings")] + TABLE(["Mark", "Fixing", "Qty"], FIXT, "need small", pt=7.3, nowrap=(True, False, True), cont="Fixings, continued")
     + [u for k in sorted(HOLD_AT) if "order" in HOLD_AT[k] for u in hold_units(k, tag="order")]
     + [H3("From the model")] + LIST(MODEL, "dots"),
     [("cols3", [W_COL3] * 3)], "Before you start", "Read this first", tag="start")

# ------------------------------------------------------------------ what you need, phase by phase
NEED = []   # (phase, type keys, mark, item, qty): each part type in the phase the model gives it


def nd(keys, mark, item, qty, ph=None):
    NEED.append((ph or TPH[keys[0]], tuple(keys), mark, item, qty))


def washers(keys):
    """34 OD and 50 OD washers on the bolts of these types, counted from the model."""
    c = Counter(round(cy[4]) for p in _DB.parts if key(p) in keys for cy in p["c"] if cy[7] == "wash")
    return c.get(M16["w_r"], 0), c.get(M16["hw_r"], 0)


F1A, F1W, F5S, F8M = fm("flat washer"), fm("oversize washer"), fm("Sleeve 16 OD"), fm("silicone")   # fixings with no part type
scr = lambda k: FIXD[MK[k]].replace(" self-drilling screw", "")   # a screw type's fixings-list line, short
nd(("cp",), MK["cp"], f"Cross purlin, {ROLLED}, {sp(cut(MK['cp']))}, punched", n("cp"))
nd(("bep",), MK["bep"], f"Base edge purlin, {ROLLED}, {sp(cut(MK['bep']))}, punched", n("bep"))
nd(("ecl",), MK["ecl"], f"Edge bracket, {sec(MK['ecl'])}, {EB['L']:g} long", n("ecl"))
nd(("ecb",), MK["ecb"], f"{BOLT} bolt, galv, normal nut", n("ecb"))
nd((), F1A, f"Washer {WA} OD × {WT}", washers({"ecb"})[0], ph=TPH["ecb"])
nd(("shim",), MK["shim"], f"Steel pack {PACK_SIDE} × {PACK_SIDE} (plates {PLATES})", n("shim"))
if GLUE:
    nd((), "—", GLUE, GLUE_Q, ph=TPH["shim"])
nd(("xcf",), MK["xcf"], f"Fixed crossing cleat, {sec(MK['xcf'])}, {CL['H']} long", n("xcf"))
nd(("xcs", "cslot"), MK["xcs"], f"Sliding crossing cleat, {sec(MK['xcs'])}, {CL['H']} long", n("xcs"))
nd(("cb",), MK["cb"], f"{BOLT} bolt, galv, normal nut (leg A)", n("cb"))
nd((), F1A, f"Washer {WA} OD × {WT}", washers({"cb"})[0], ph=TPH["cb"])
nd(("bsc",), MK["bsc"], f"Bearing stiffener in {CN(0)}, {sec(MK['bsc'])}, about {cut(MK['bsc'])}", n("bsc"))
nd(("bscs",), MK["bscs"], scr("bscs") + f" (stiffeners in {CN(0)})", n("bscs"))
nd(("lp",), MK["lp"], f"Rail purlin, {ROLLED}, {sp(cut(MK['lp']))}, punched", n("lp"))
nd(("wp",), MK["wp"], f"Wall purlin, {ROLLED}, {sp(cut(MK['wp']))}, punched", n("wp"))
nd(("ep",), MK["ep"], f"Edge purlin, {ROLLED}, {sp(cut(MK['ep']))}, no holes", n("ep"))
nd(("eps",), MK["eps"], scr("eps") + " (edge purlins)", n("eps"))
nd(("bsl",), MK["bsl"], f"Bearing stiffener in a rail purlin, {sec(MK['bsl'])}, about {cut(MK['bsl'])}", n("bsl"))
nd(("bsls",), MK["bsls"], scr("bsls") + " (stiffeners in the rail purlins)", n("bsls"))
nd((), MK["rn"], "M10 steel rivnut, knurled, open end (V rail and flat rail)", n("rn", "rns", "rnc", "frb", "frbc"), ph=RIVNUT_PH)
nd((), MK["xrs"], "M6 steel rivnut, countersunk head (cross rails)", n("xrs"), ph=TPH["nog"])
nd(("strip",), MK["strip"], f"{SHEET_T:g} galv strip, cut from {sp(STRIP_SHEET[0])} × {sp(STRIP_SHEET[1])} sheets ({_S['strip_sheets']})", n("strip"))
nd(("ss",), MK["ss"], scr("ss"), n("ss"))
_wa, _wb = washers({"pb", "pbw"})
nd(("pb", "pbw"), MK["pb"], f"{BOLT} bolt, galv, normal nut (leg B)", n("pb", "pbw"))
nd((), F1A, f"Washer {WA} OD × {WT}", _wa, ph=TPH["pb"])
nd((), F1W, f"Washer {WB} OD × {WT}, sliding bolts", _wb, ph=TPH["pb"])
nd(("slv",), MK["slv"], f"Sleeve {SLV}", n("slv"))
nd(("fxs",), MK["fxs"], scr("fxs") + " (fixed crossings)", n("fxs"))
nd(("nog",), MK["nog"], f"Noggin, {ROLLED}, no holes, cut on site", n("nog"))
nd(("ncl",), MK["ncl"], f"Noggin cleat, {sec(MK['ncl'])}, {NOG_CLEAT['L']} long", n("ncl"))
nd(("stf",), MK["stf"], f"Door-post stiffener, {sec(MK['stf'])}, about {cut(MK['stf'])}", n("stf"))
nd(("ns",), MK["ns"], scr("ns") + " (cleats, stiffeners)", n("ns"))
nd(("ns3",), MK["ns3"], scr("ns3") + " (back to back)", n("ns3"))
nd(("nso",), MK["nso"], scr("nso") + ", from outside", n("nso"))
nd(("nps",), MK["nps"], f"The same: apron front noggin to {CN(0)}", n("nps"))
for _k in ("soft", "wool1", "wool2"):
    nd((_k,), MK[_k], INS_D[MK[_k]], ins(MK[_k]))
_L = lambda k: ", ".join(sorted({sp(round(b[1] - b[0])) for p in _DB.parts if key(p) == k for b in p["b"][:1]}, key=lambda v: -int(re.sub(r"\D", "", v))))
nd(("bp",), MK["bp"], f"V rail base bar, {BASE_W} × {BASE_T} flat ({_L('bp')})", n("bp"))
nd(("run",), MK["run"], f"V rail packers, two {RUNNER['w']} × 2.5 strips a bar", 2 * n("run"))
nd(("vr", "weld"), MK["vr"], f"V rail, {VLEG} × {VLEG} × {VT} angle ({_L('bp')})", n("vr"))
nd(("fr",), MK["fr"], f"Flat rail, {FRW} × {FRT} flat ({_L('fr')})", n("fr"))
nd(("fch",), MK["fch"], f"Flat rail channel, {FPK['w']} × {FPK['h']}, folded from {FPK['t']} strip", n("fch"))
nd(("frb",), MK["frb"], f"M10 × 50 countersunk socket screw (rivnuts set in phase {RIVNUT_PH})", n("frb"))
nd(("xr",), MK["xr"], f"Cross rail, {XR['w']} × {XR['t']} flat, {sp(XR['y1'] - XR['y0'])}", n("xr"))
nd(("xrs",), MK["xrs"], "M6 × 16 countersunk socket screw", n("xrs"))
nd(("stop",), MK["stop"], f"End stop, {STOP['a']} × {STOP['b']} × {STOP['t']} angle, {STOP['z1'] - STOP['z0']} long", n("stop"))
nd(("stb",), MK["stb"], f"{BOLT} bolt, normal nut (end stops)", n("stb"))
nd((), F1A, f"Washer {WA} OD × {WT} (end stops)", 2 * n("stb"), ph=TPH["stb"])
nd(("rn", "rns", "pslot"), MK["rn"], f"{F5_KIT} (rivnuts set in phase {RIVNUT_PH})", n("rn", "rns"))
nd((), F5S, f"Sleeve {SLEEVE['od']} OD × {SLEEVE['id']} ID × {SLEEVE['L']:g} long (slots)", fx(F5S), ph=TPH["rns"])
if LOCK:
    nd((), "—", LOCK, LOCK_Q, ph=TPH["rns"])
nd(("pan",), MK["pan"], f"{PAN_T} mm floor pans", n("pan"))
nd(("pann",), MK["pann"], "The same, notched at the front wall", n("pann"))
nd(("tcv",), MK["tcv"], f"Threshold cover, {SHD[MK['tcv']]} {TC_SIZE}", n("tcv"))
nd(("tcs",), MK["tcs"], scr("tcs") + " (threshold covers)", n("tcs"))
nd(("bpc", "runc", "vrc"), f"{MK['bpc']}/{MK['vrc']}/{MK['runc']}", f"Apron V rail, base bar and packers, {cut(MK['bpc'])}", n("vrc"))
nd(("frc", "fchc"), f"{MK['frc']}/{MK['fchc']}", f"Apron flat rail and channel, {cut(MK['frc'])}", n("frc"))
nd(("frbc",), MK["frbc"], f"M10 × 50 countersunk socket screw (apron)", n("frbc"))
nd(("rnc",), MK["rnc"], f"{F5_KIT} (apron; rivnuts set in phase {RIVNUT_PH})", n("rnc"))
nd(("chq",), MK["chq"], "Apron plate, " + SHD[MK["chq"]], n("chq"))
nd(("cs",), MK["cs"], scr("cs") + " (apron plates)", n("cs"))
nd(("cpl",), MK["cpl"], f"Corner cover ledge, {sec(MK['cpl'])}, {CCL_L:g} long", n("cpl"))
nd(("cpls",), MK["cpls"], scr("cpls") + " (ledges)", n("cpls"))
nd(("cpc",), MK["cpc"], f"Corner cover, {SHD[MK['cpc']]} {CC_SIZE}", n("cpc"))
nd(("cpcs",), MK["cpcs"], scr("cpcs") + " (corner covers)", n("cpcs"))
nd(("trk",), MK["trk"], f"Wall base track (side and rear), {TRACK['t']:g} galv U, {TRACK['inside']} inside, {TRACK['leg']} legs", f"{n('trk')} pieces")
nd(("trkf",), MK["trkf"], f"{TNAME['trkf']}, {TRKF_L} long", n("trkf"))
nd(("gsk",), MK["gsk"], INS_D[MK["gsk"]], ins(MK["gsk"]))
nd(("fls",), MK["fls"], f"Side flashing, {FLASH['t']:g} galv, {FLS_L} long", n("fls"))
nd(("fla",), MK["fla"], f"Apron flashing, {FLASH['t']:g} galv, {round(FLA[1] - FLA[0])} long", n("fla"))
nd(("flr",), MK["flr"], f"Rear flashing, {FLASH['t']:g} galv, about {sp(FLR_L)}", n("flr"))
nd(("tsf",), MK["tsf"], scr("tsf") + " (side tracks to the floor)", n("tsf"))
nd(("tsfa",), MK["tsfa"], scr("tsfa") + " (front tracks to the floor)", n("tsfa"))
nd(("tsl",), MK["tsl"], scr("tsl") + " (track legs, flashing)", n("tsl"))
nd((), F8M, FIXD[F8M], fx(F8M), ph=TPH["trk"])
if LABELS:
    nd((), "—", LABELS, LABELS_Q, ph=TPH["trk"])
_have = {k for ph, keys, m, t, q in NEED for k in keys}
for T in _DB.types:                                           # a marked part the lists above don't know yet still gets its line
    if T["mk"] and T["key"] not in _have:
        print(f"NOTE: {T['key']} ({T['mk']}) has no line of its own: listed in phase {T['ph']} as the model names it")
        nd((T["key"],), T["mk"], T["n"], T["count"])
    elif T["mk"] and T["ph"] not in {ph for ph, keys, m, t, q in NEED if T["key"] in keys}:
        print(f"WARNING: {T['key']} is a phase {T['ph']} part but is listed in another phase")

# ------------------------------------------------------------------ phases
PH = []
LAYER = {1: "Layer 1", 2: "Layer 2", 3: "Layer 3", 4: "Layer 4", 5: "Layer 5", 6: "Layer 6", 7: "Layer 7", 8: "Apron", 9: "Oven on top"}


def capt_h(cap):
    return 1.2 + 3.4 * math.ceil(len(cap) / 104) if cap else 0


def figs(items):
    """Left column: 3D views (by id) and plan drawings ((key, caption)), stacked to fill the column."""
    k = len(items)
    h = (158 - (k - 1) * 3) / k
    out = ""
    for it in items:
        if isinstance(it, tuple):
            out += f'<figure class="draw" style="height:{h:.1f}mm">{dwg(it[0], 118, h - 9)}<figcaption>{nb(it[1])}</figcaption></figure>'
            continue
        cap = CAPTION.get(it, "")
        with Image.open(os.path.join(STAGE, it + ".png")) as im:
            a = im.width / im.height
        hi = h - capt_h(cap)
        w = min(120, hi * a)
        out += (f'<figure style="height:{min(hi, w / a + .5) + capt_h(cap):.1f}mm"><div style="width:{w:.1f}mm">{img(it, 1200)}</div>'
                + (f"<figcaption>{nb(cap)}</figcaption>" if cap else "") + "</figure>")
    return f'<div class="imgs">{out}<p class="tint">Parts added in this phase are tinted red.</p></div>'


def phase(n_, images, steps, chk, warn=(), sheets="", images2=None):
    """One phase: pictures on the left; its hold points, what you need, the steps, the checks and the watch-outs on the right,
    running on to more pages as they need: beside `images2` on the second page, then in two columns.
    'You need' comes from the model, each part type in its phase; the site rules for the phase go in the Watch out box."""
    title = parts.PHASES[n_ - 1]
    PH.append((n_, title, len(pages) + 1))
    PAGE_OF[f"ph{n_}"] = len(pages) + 1
    kick = f"{LAYER[n_]} · plan sheets {sheets}"
    hb = [u for k in sorted(HOLD_AT) if n_ in HOLD_AT[k] for u in hold_units(k, tag=f"hp{k}p{n_}")]
    for u in hb:                                            # on the phase's first page, unless they get pages of their own
        if u.get("tag"):
            PAGE_OF[u["tag"]] = len(pages) + 1
    if sum(u["h"](W_RIGHT) for u in hb) > HOLD_INLINE:      # long hold points get a page of their own, before the work
        if any(u["h"](W_COL2) > BUDGET for u in hb):
            hb = [u for k in sorted(HOLD_AT) if n_ in HOLD_AT[k] for u in hold_units(k, small=True, tag=f"hp{k}p{n_}")]
        hc = balanced(hb, [W_COL2, W_COL2])
        seen = set()
        for i in range(0, len(hc), 2):
            for u in (u for c in hc[i:i + 2] for u in c):   # the page each hold point starts on
                if u.get("tag") and u["tag"] not in seen:
                    seen.add(u["tag"]); PAGE_OF[u["tag"]] = len(pages) + 1
            page(f"Phase {n_} · {title}: hold points" + (", continued" if i else ""), grid("cols2", hc[i:i + 2], 2), f"{LAYER[n_]} · clear these first")
        hb = []
    rows = [(m, t, q) for ph, keys, m, t, q in NEED if ph == n_]
    site = [t for ph, t in SITE if ph == n_]
    units = (hb + ([H3("You need"), need_unit(rows)] if rows else []) + [H3("Steps")] + LIST(steps, cont="Steps, continued")
             + [check_unit(chk)] + ([watch_unit(site + list(warn))] if site or warn else []))
    widths = [W_RIGHT] + ([W_RIGHT] if images2 else []) + [W_COL2]
    cols = pack(units, widths)
    page(f"Phase {n_} · {title}", f'<div class="phase"><div class="left">{figs(images)}</div><div class="right"{eh(cols[0])}>{render_col(cols[0])}</div></div>', kick)
    rest = cols[1:]
    if rest and images2:
        page(f"Phase {n_} · {title}, continued", f'<div class="phase"><div class="left">{figs(images2)}</div><div class="right"{eh(rest[0])}>{render_col(rest[0])}</div></div>', kick)
        rest = rest[1:]
    while rest:
        page(f"Phase {n_} · {title}, continued", grid("cols2", rest[:2], 2), kick)
        rest = rest[2:]
    for i in range(PAGE_OF[f"ph{n_}"] - 1, len(pages)):                # the page that carries this phase's Watch out box
        if "<h4>Watch out</h4>" in pages[i][2]:
            PAGE_OF[f"ph{n_}w"] = i + 1


# phase 1
phase(1, ["p1", "p1b"],
      [f"<b>Shop: first pieces</b>, once hold point {HP_ROLL} is cleared. Roll and punch one rail purlin ({MK['lp']}) and one base edge purlin ({MK['bep']}), and check them against each other before you roll the rest (hold point {HP_FIRST}). "
       f"Measure the clear height between the flanges inside them and write it down: the stiffeners are cut to it (about {cut(MK['stf'])}).",
       f"<b>Shop: roll and punch the base frame.</b> {NCP} cross purlins to <b>{sp(cut('A1'))}</b>, {w(n('bep'))} base edge purlins to <b>{sp(cut('A14'))}</b>. Punch every hole pair {HOLE} round, {HOLE_IN} in from the top and the bottom of the web ({HOLE_CC} apart). Cross purlins, all {NCP} the same and the same from either end: {', '.join(sp(v) for v in CP_HOLES)}. Base edge purlins, from the front end: {runs(BEP_HOLES)}. Paint FRONT on their front ends.",
       f"<b>Shop: edge brackets.</b> {n('ecl')} {MK['ecl']}, folded from your {EB['t']} strip to {EB['a']} × {EB['a']}, {EB['L']:g} long, each leg holed {HOLE}, {EB['g']} from the heel, {EB_UP[0]:g} and {EB_UP[1]:g} up from the bottom end. Check the first few against sheet {SHEET_OF.get('fab', '')}.",
       f"<b>Set out</b> from your slab survey (hold point {HP_SLAB}): door line, centreline and frame outline. Chalk the <b>backs</b> of the cross purlin webs, all with one tape from x = {sp(X0)}: x = {runs(CPX[:-1])} for {CN(0)} to {CN(NCP - 2)}, and {sp(CPX[-1])} for {LASTC}. Chalk the top purlin web lines too, y = {pm(WEB_Y)}.",
       f"<b>Packs.</b> Grind the spots your survey marked (check with the level): pack spots down to {GRIND} above the datum" + (f", flashing-line spots to {EDGE_GR:g} above it" if EDGE_GR is not None else "") + ". "
       f"Build each pack on its spot, the size on your survey table: at most {MAXPL} plates, thickest on top, a dab of construction adhesive under it. "
       f"Under the cross purlins, centred on the cross of the two web lines, half of it showing past the cross purlin web. Under the base edge purlins at every cross purlin, centred on the cross purlin's web line, flush with the platform edge.",
       f"Lay the <b>base edge purlins</b> on their packs, FRONT to the front, open side out, web backs at y = ±{sp(BEP_W)}, flange tips on the platform edge, x = {sp(X0)} to {sp(X1)}.",
       f"Set each <b>cross purlin</b> between them on its packs, back on its mark, punched holes level with the base edge purlin's. {CN(0)} to {CN(NCP - 2)} open toward the door. {LASTC} is turned round, its flanges flush with the rear end. Each end stops {BEP_W - CP_HALF} short of the base edge purlin web.",
       f"<b>Edge brackets</b>, one at each end of every cross purlin, in the corner behind its web ({LASTC}: in front), heel in the corner, {EB['z0']} clear top and bottom. {w(n('ecb') // n('ecl')).capitalize()} {BOLT} through the punched holes, a {WA} OD washer under every head and nut. At the cross purlin the nut goes inside the C; at the base edge purlin, on its open side, outside the platform. Snug, not tight yet.",
       f"<b>Square and level.</b> Measure the diagonals between the web backs of the base edge purlins at their ends (y = ±{sp(BEP_W)}): equal within {SQUARE_TOL}, about {sp(DIAG)} each. Pull it square with a ratchet strap corner to corner. Level the cross purlin tops on the packs, ±{LEVEL_TOL} over the {LEN_M}.",
       f"Now do every bracket bolt up tight and paint-mark it. Check the diagonals again. Nothing is fixed to the slab: the floor stays put by its weight on the packs."],
      [f"All {n('shim')} packs on their spots, {PACK_LO} to {PACK_HI} thick, {MAXPL} plates or fewer, thickest on top, glued, each the size on the survey table.",
       f"Cross purlin tops level ±{LEVEL_TOL} over the full {LEN_M}, and level across.",
       f"{sp(2 * EDGE)} out to out at both ends and the middle ±3; diagonals within {SQUARE_TOL} of each other.",
       f"Each cross purlin back within ±2 of its mark, measured from x = {sp(X0)} with one tape. {LASTC} flush with the rear end.",
       f"All {n('ecb')} bracket bolts tight and paint-marked, a washer under every head and nut."],
      ["No grout: the steel packs are the permanent bearing. Nothing is drilled into the slab.",
       f"Punch nothing but the first pieces before hold points {HP_ROLL} and {HP_ENG} are cleared: the punched holes fix the rail and wall purlin lines for good.",
       f"Never force a cross purlin in: it is {BEP_W - CP_HALF} short of the base edge purlin web at each end."],
      sheets=shs("frame", "fab"), images2=["p1c", ("frame", f"Base frame: sheet {SHEET_OF.get('frame', '')}.")])

# phase 2
phase(2, ["p2", "p2b", "p2c"],
      [f"<b>Shop: cleats</b> (sheet {SHEET_OF.get('fab', '')}), folded from your {CL['t']} strip and holed, {CL['H']} long: {n('xcf')} fixed ({MK['xcf']}), {n('xcs')} sliding ({MK['xcs']}). They are <b>handed</b>: half of each are the mirror image of the rest ({n('xcf') // 2} + {n('xcf') // 2} {MK['xcf']}, {n('xcs') // 2} + {n('xcs') // 2} {MK['xcs']}), so sort them into two piles before you start. Check on every cleat that <b>leg A</b> (a {CL['a']} leg) is cut away above {LEG_A_TOP:g} and holed {HOLE}, {CL['g']} from the heel, {LEG_A_UP:g} up.",
       f"<b>Leg B</b>: on {MK['xcf']} a round {HOLE} hole, {CL['g']} from the heel, <b>{LEG_B_UP:g} up</b>. On {MK['xcs']} (the {CL_SLIDE['b']} leg) a <b>{CL_SLIDE['slot_w']} slot</b> along the leg, {LEG_B_UP:g} up, its centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel. Deburr every hole and slot.",
       f"<b>Shop: stiffeners.</b> {n('bsc') + n('bsl')} bearing stiffeners ({MK['bsc']}, marked C1 or RP) and {n('stf')} door-post stiffeners ({MK['stf']}), folded from your 3 strip, {cut(MK['bsc'])} long, with 4.5 pilot holes for the screws. Check them against the clear height you measured in phase 1 and trim any that are long"
       f"{', heels sniped ' + SNIPE_A18 + ' at both ends' if SNIPE_A18 else ''}."
       + (f" After you coat the cleats, clean any runs off leg B within {ZINC} of the slot: a {PLUG} plug must pass the whole slot." if ZINC and PLUG else ""),
       f"<b>Where they go:</b> fixed cleats on {CN(0)} under {FIX_UNDER[0][0]} to {FIX_UNDER[0][-1]} and on {CN(1)} under {FIX_UNDER[1][0]} to {FIX_UNDER[1][-1]}; sliding cleats on {SLIDEC} under {LN(ROLE['wall'][0])} to {LN(ROLE['wall'][-1])}. None on {LASTC} and none under the edge purlins.",
       f"Each cleat goes on the <b>back of the cross purlin web</b>: leg A flat on the web, its cut-away end up (one hand under {HANDS[0]}, the other under {HANDS[1]}), bolted through the upper punched hole ({Z_HA:g} up), at y = {pm(sorted({abs(y) for y in CPY})[:-1])}. Leg B stands up beside the top purlin's web line, on the side away from that purlin's flanges.",
       f"Bolt {BOLT}: head on the cleat, nut inside the C (reach in from the bay in front), a {WA} OD washer under each. Set leg B plumb with a square off the cross purlin's top flange and its face on a string line down the top purlin's web line (y = {', '.join(sp(y) for y in RAILY)} and ±{sp(WALLY)}). Then do it up tight and paint-mark it.",
       f"<b>Bearing stiffeners in {CN(0)}</b>, one under each rail purlin web line (y = {', '.join(sp(y) for y in RAILY)}): turn it upright inside {CN(0)} through its open side, the standing leg in line with the cleat's leg B face, "
       f"the flat leg on {CN(0)}'s web running away from the cleat. Tap it tight between the flanges. {w(BSC_PER).capitalize()} {MK['bscs']} from behind {CN(0)} (the {CN(0)} to {CN(1)} bay) through its web into the flat leg, {' / '.join(str(z) for z in BSCS_Z)} up."],
      [f"{n('xcf')} fixed cleats at {FIXC}, {n('xcs')} sliding at {SLIDEC}; none at {LASTC}.",
       "Every leg A cut below the cross purlin top: the strips pass over it later.",
       "Leg B faces on their string lines ±1, plumb, slots running along the floor.",
       f"All {n('cb')} bolts tight and paint-marked, a washer under every head and nut.",
       f"{n('bsc')} bearing stiffeners tight in {CN(0)} under the rail purlin web lines, {n('bscs')} screws in."]
      + ([f"A {PLUG} plug passes every slot."] if PLUG else []),
      [f"Round holes only at {FIXC}: they are the fixed point. A slotted cleat there, or a round one further back, stops the purlins growing.",
       "Drill or punch no cleat or bracket bolt hole in the purlins on site. Every one is punched. Only the 8 end stop holes are drilled (phase 5)."],
      sheets=shs("fab", "conn"), images2=[("fab", f"Cleats and brackets: sheet {SHEET_OF.get('fab', '')}.")])

# phase 3: the top purlins go down against leg B, not bolted yet; the rivnuts go in at the end, before the strips
RIV_STEPS = [
    f"<b>Rivnuts, now, before the strips and the soft roll.</b> Finish the rails first (V rail welded to its base bar, flat rail drilled and countersunk), so each template is the finished rail. Set each one on its purlin where it goes for good, its rail line {RAIL_IN} in from the web's outer face: V rail on L4, at y = {sp(V_LINE)}, on two packer strips, pieces at x = {', '.join(f'{sp(a)} to {sp(b)}' for a, b in V_SEGS)}; flat rail on L3, at y = {sp(F_LINE)}, on its channel, pieces at x = {', '.join(f'{sp(a)} to {sp(b)}' for a, b in F_SEGS)}; both apron rails from x = {sp(COLD0)}. Clamp them.",
    f"Mark each round hole with a transfer punch and each slot through a centring slug that fills it. Write the line and the end on the rail (say L4 door end), lift it off, pilot, drill {FIX_HOLE} and set the M10 steel rivnuts in the purlin's top flange: {n('rn', 'rns', 'rnc', 'frb', 'frbc')} in all."]
phase(3, ["p3", "p3b", "p3d"],
      [f"<b>Shop: roll and punch the top purlins.</b> {w(n('lp')).capitalize()} rail purlins ({MK['lp']}), {sp(cut(MK['lp']))}, holes from the front end: {runs(RAIL_HOLES)}. {w(n('wp')).capitalize()} wall purlins ({MK['wp']}), {sp(cut(MK['wp']))}: {runs(WALL_HOLES)}. {w(n('ep')).capitalize()} edge purlins ({MK['ep']}), {sp(cut(MK['ep']))}, no holes. Paint FRONT on the front end of every {MK['lp']} and {MK['wp']} as it comes off.",
       f"<b>Bearing stiffeners</b> ({MK['bsl']}), on the bench. Lay each rail purlin on edge as it will lie, FRONT end toward you ({LN(ROLE['rail'][0])} and {LN(ROLE['rail'][1])} open to your right, {LN(ROLE['rail'][2])} and {LN(ROLE['rail'][3])} to your left): the flange on the bench is its underside. Write its line by FRONT, then slide a stiffener into its front end, the standing leg's back face {BEAR_END} from the front end, the flat leg on the web running back toward {CN(1)}. Tap it tight between the flanges. "
       f"{w(BS_PER).capitalize()} {MK['bsls']} from outside through the web into the flat leg, {BSLS_X[0]} from the front end, {' / '.join(str(z) for z in BSLS_Z)} up from the purlin's underside: above where the fixed cleat comes.",
       f"Lay the <b>rail purlins</b> ({LNAMES['rail']}) straight on the cross purlins, each on the line written on it, FRONT to the front, web backs on the rail lines, y = {', '.join(sp(y) for y in RAILY)}, hard against leg B of every cleat. {LN(ROLE['rail'][0])} and {LN(ROLE['rail'][1])} open to −y, {LN(ROLE['rail'][2])} and {LN(ROLE['rail'][3])} to +y. They run x = {sp(X0)} to {sp(X1)}.",
       f"Lay the <b>wall purlins</b> ({LNAMES['wall']}) the same way, web backs at y = ±{sp(WALLY)}, open toward the middle, x = {sp(XT)} to {sp(X1)}. Their first crossing is {CN(1)}.",
       f"<b>No bolts and no clamps yet.</b> Each web sits against leg B of every cleat, its punched holes lined up with the holes and slots in leg B. A bolt head in a bay would stop a strip going in, and a clamp can't grip round a purlin web. The leg B bolts go in after the strips (phase {TPH['pb']}) and pull the webs onto leg B.",
       f"<b>Edge purlins</b> ({LNAMES['edge']}): turned open side out, flange tips flush with the platform edge, straight on the base edge purlin, web over web, x = {sp(XT)} to {sp(X1)}. Screw the bottom flange down to the base edge purlin's top flange: {MK['eps']} at y = ±{sp(EPS_Y)}, every {EPS_STEP} from x = {sp(parts.EPS_X[0])} to {sp(parts.EPS_X[-1])} ({len(parts.EPS_X)} a side), driven from outside through the open side."]
      + (RIV_STEPS if RIVNUT_PH == 3 else []),
      [f"Webs on their lines ±2 over {LEN_M}; rail purlins {sp(LONG[5][0] - LONG[4][0])} apart ±2.",
       f"Every top purlin down on every cross purlin; rail purlin tops within ±{RAIL_LEVEL_TOL:g} of the level line at every crossing.",
       "Every rail and wall purlin web against leg B, its holes lined up; no leg B bolt in yet.",
       f"{n('bsl')} bearing stiffeners in the rail purlin ends, right over {CN(0)}'s web, {n('bsls')} screws in.",
       f"All {n('eps')} edge purlin screws in; edge purlin flange tips flush with the platform edge."]
      + (["Rivnuts marked from the finished rails, clamped level; every rivnut set square and tight."] if RIVNUT_PH == 3 else []),
      ["Weld nothing to the purlins.", "Weld nothing more onto a rail once it has marked its rivnuts: welding can sweep the hole line."],
      sheets=shs("purlins", "fab", "conn"), images2=["p3c", ("purlins", f"Top purlins and noggins: sheet {SHEET_OF.get('purlins', '')}.")])

# phase 4: strips, then the leg B bolts, sleeves and fixed-crossing screws
_bays = " / ".join(str(v) for v in STRIP_W)
phase(4, ["p4", "p4b", "p4c"],
      [f"Cut the strips: {STRIP_CUTS}. No holes and no notches. The bays, from y −, are {_bays} wide.",
       f"Lay them from the middle bay outward, in the {w(len(SROWS))} bays between the top purlins, on the cross purlins, {STRIP_GAP} clear of the purlin lips and of each cleat's leg B. They run from x = {sp(STRIP_X0)} (on the {CN(1)} flange, {STRIP_GAP} clear of where the front closer's lips will be) to {sp(X1)}. End joints on the middle of the {', '.join(JOINT_C[:-1])} and {JOINT_C[-1]} flanges, x = {', '.join(sp(j) for j in JOINTS)}: the short strips go at the front.",
       f"Screw each strip down to every cross purlin flange with {MK['ss']}, on the flange centre line: no more than {SS_MAX} apart across{f' ({SS_C2P} on {SS_C2})' if SS_C2 else ''}, {SS_IN} in from the strip edges, one in the middle of each {NARROW} strip. A row {JOFF} each side of every end joint; at the front, one row at x = {sp(SS_X0)}. That is {SS_ROW} a cross purlin{f', {SS_C2N} on {SS_C2}' if SS_C2 else ''}, {SS_JOINT} at a joint.",
       f"Leave no screw on {LASTC} (the rear closer sits on the strips there) or where a noggin will sit (x = {sp(_NG('under front wall')[0])} and {sp(_NG('under rear wall')[0])}): those noggins press the strip down {SHEET_T:g} between the cross purlins.",
       f"<b>Shop: sleeves.</b> Cut {n('slv')} sleeves ({MK['slv']}), {SLV}, ends square and deburred.",
       f"<b>Fixed crossings, {FIXC}:</b> {BOLT} through leg B and the purlin's lower punched hole, a {WA} OD washer under the head and the nut, done up tight: it pulls the web onto leg B. Then {w(FXS_PER)} {MK['fxs']} down through both flanges, {' and '.join(str(v) for v in FXS_X)} from the cross purlin web, {' and '.join(str(v) for v in FXS_Y)} from the purlin web: right-angle drill from the open side. {n('fxs')} in all.",
       f"<b>Sliding crossings, {SLIDEC}:</b> a {WB} OD washer under the bolt head, on the cleat side, and a {WA} OD washer under the nut, inside the C. "
       + (f"{SLIDE_HOW}. " if SLIDE_HOW else "The sleeve goes through the slot, standing on the purlin web, and the nut up tight on it. ")
       + f"The bolt pulls the web onto leg B and the sleeve takes the clamp, so the cleat still slides. At {BOLT_T} °C each bolt sits about {HEEL} from the heel end of its slot.",
       f"With the nut tight, a {FEELER} feeler passes between the cleat and the {WB} OD washer at every sliding crossing. Paint-mark every leg B nut, and write down each sliding bolt's centre from the heel of its cleat (hold point {HP_CLOSE})."],
      ["Every strip flat on every cross purlin, clear of the lips and leg B.", f"End joints on the {', '.join(JOINT_C)} flange centres, a screw row each side.",
       f"Screws seated, none stripped, all heads low (wafer): {n('ss')} in all{f', {SS_C2N} of them on {SS_C2}' if SS_C2 else ''}.",
       f"All {n('pb', 'pbw')} leg B bolts tight and paint-marked; {n('fxs')} fixed-crossing screws in.",
       f"Every sliding bolt on its sleeve, a {FEELER} feeler free under its {WB} OD washer, its position written down."],
      [f"Never leave out a sleeve or swap the {WB} OD washer for a small one. Without them the bolt clamps the cleat and the purlin can't grow: about {GROW} at the rear end at {T_RUN} °C."],
      sheets=shs("sheet", "purlins", "fab"), images2=["p4d", "p4e", ("slide", f"Sliding crossing: sheet {SHEET_OF.get('slide', '')}.")])

# phase 5
phase(5, ["p5", "p5b"],
      [f"<b>Noggins:</b> measure web to web for each one and cut it {NOG_SHORT} short ({NOGL}). Rows: x = {sp(_NG('apron front')[0])} and {sp(_NG('apron middle')[0])} (apron, between the rail purlins only), {sp(_NG('front closer')[0])} (front closer, edge to edge), {sp(_NG('under front wall')[0])} (under the front wall), {', '.join(sp(r[0]) for r in NOG if r[4].startswith("under cross rail"))} (three a row between the rail purlins, for the transfer car's cross rails), {sp(_NG('under rear wall')[0])} (under the rear wall), {sp(_NG('rear closer')[0])} (rear closer, edge to edge). Cope each end that meets the open side of a purlin: flanges back {COPE['back']}, web trimmed to {COPE['web']} (sheet {SHEET_OF.get('fab', '')}).",
       f"<b>Door-post stiffeners</b> ({MK['stf']}, cut in phase {TPH['bsc']}), on the bench, before the x = {sp(X_NF)} noggins go in. Slide {len(STIFF['y'])} into each x = {sp(X_NF)} noggin from its coped end, at |y| {', '.join(sp(y) for y in STIFF['y'])}. Tap them tight between the flanges and fix each with {STF_SCR} {MK['ns']}.",
       f"<b>Cleats</b>: one at each end of every noggin (none at the edge purlins on the rear closer). One screw line per leg, {NOG_CLEAT['gauge']} from the heel: noggin leg at {NOG_CLEAT['zn'][0]} and {NOG_CLEAT['zn'][1]} up the cleat, purlin leg at {NOG_CLEAT['zp'][0]} and {NOG_CLEAT['zp'][1]}, so crossing screws never meet. Noggin tops flush with the purlins; the rear closer sits on the strips, {SHEET_T:g} higher.",
       f"<b>Row order:</b> fit and screw the x = {sp(XT)} row completely before the x = {sp(X_NF)} row. Its noggin-leg screws in the rail bays face the door with only {NOG_ROOM} to the x = {sp(X_NF)} web.",
       f"<b>Back to back:</b> where a purlin web has a noggin on each face in the same row ({BTB} places), {BTB_HOLD} and drive {BTB_SCR} {MK['ns3']} through cleat, web and cleat, from one side only: {BTB_FROM}.",
       f"<b>Outside faces</b>: the apron front (x = {sp(X0)}), the front closer beside the apron (|y| over {sp(VR[-1])}) and the rear closer. Mark each cleat on the outside face and drive {MK['nso']} wafer screws from outside, through the web into the cleat, so no points stick out and the flashing lies flat.",
       f"<b>Apron front noggin</b> (x = {sp(X0)}): {n('nps')} {MK['nps']} through its bottom flange into the {CN(0)} top flange, at x = {sp(NPS_X)}. This is the only noggin row screwed down.",
       f"<b>Rear closer</b> (x = {sp(X1)}): don't screw it to {LASTC} or the strips. It rides on the strips and moves with the purlins. Keep {REAR_FREE} clear behind it.",
       f"<b>End stops, before the wool:</b> stand one {MK['stop']} on end behind each rail, its {STOP['a']} leg flat on the web's outer face, front face at x = {sp(STOP['x'])}, top at {STOP_TOP:.0f}, the {STOP['b']} leg over the purlin and square across the wheel path. {w(n('stb') // n('stop')).capitalize()} {BOLT} bolts each, two washers, nuts inside the C, tight."],
      [f"All {n('nog')} noggins in, tops flush ±1 (the rear closer {SHEET_T:g} higher).", f"{n('stf')} stiffeners tight in the x = {sp(X_NF)} noggins.",
       f"Every cleat screwed, {n('ns') + n('ns3') + n('nso') + n('nps')} screws in all; back-to-back screws from one side only.",
       f"Rear closer free: no screw into {LASTC} or the strips, no cleat at the edge purlins, {REAR_FREE} clear behind it."],
      ["Back-to-back cleats: screws from one side only. Screws from both sides meet in the web.",
       f"F3c needs a #5 point (hold point {HP_ORDER}): it drills the {_CONN['nog-cope']['grip']:g} stack of cleat and web.",
       f"Never screw the rear closer down or cleat it to the edge purlins. It moves out up to about {GROW} when hot."],
      sheets=shs("purlins", "fab", "conn"), images2=["p5c", ("purlins", f"Top purlins and noggins: sheet {SHEET_OF.get('purlins', '')}.")])

# phase 6: wool right up to the pans
_deliv = ([f"<b>On delivery</b>, measure a few slabs of each thickness under a flat board. Ordered to −{SLAB_LO}/+{SLAB_HI} ({SLAB_STD}) or tighter, the {SLAB['T']} slabs measure {SLAB['T'] - SLAB_LO} to {SLAB['T'] + SLAB_HI} and the {SLAB2['T']} slabs {SLAB2['T'] - SLAB_LO} to {SLAB2['T'] + SLAB_HI}: send back anything outside that."]
          if SLAB_LO is not None else [])
phase(6, ["p6", "p6b", ("section", f"Section: sheet {SHEET_OF.get('section', '')}.")],
      _deliv + [
       f"<b>Soft roll first.</b> Cut it {PD} wide, fold it double and push it inside every top purlin and noggin, past the lips, along the full length. Cut round the nuts of the cleat bolts and the door-post stiffeners. Only inside the insulated box (x = {sp(XT)} to {sp(X1)}), not on the apron.",
       f"<b>Layer 1</b>, slab {SLAB['T']} ({MK['wool1']}), on the strips. {INS_N[MK['wool1']].split('. ')[0]}. Cut it square to fit between purlins: tight to the web on the closed side, tight to the lips on the open side. Notch it round each crossing cleat{f' ({NOTCH})' if NOTCH else ''}: leg B and its bolt stand about {LEG_B_PROUD} above the strips.",
       f"<b>Layer 2</b>, slab {SLAB2['T']} ({MK['wool2']}), on layer 1, the same lanes{f', joints staggered {STAGGER}' if STAGGER else ''}. Fill the bays between the wall and edge purlins (L1 to L2, L7 to L8) too: the outer wall insulation stands on them.",
       f"<b>Rasp it flush.</b> Layer 2 starts about {WOOL_PROUD:.0f} proud of the purlin tops. Run a rasp board along the purlins until it is flush{f': {RASP} below is fine, never proud' if RASP else ', never proud'}. The floor pans lie on it.{(' ' + NO120 + '.') if NO120 else ''}",
       f"Cut both layers round the two end stop posts ({MK['stop']}) at x = {sp(STOP['x'])}: they are already bolted up.",
       f"Leave the apron (x = {sp(X0)} to {sp(XT)}) empty."],
      (["Every slab measured on delivery and within tolerance."] if SLAB_LO is not None else [])
      + ["No gaps or voids visible; every cleat notched round.",
         f"Wool top {RASP + ' below the purlin tops' if RASP else 'flush with the purlin tops'} all over, never proud: a straightedge across each pair of purlins.",
         "Purlin and noggin insides fully packed."],
      ["A proud slab lifts the pans and jams them under the V rail's base bar. Rasp it down; never pack a slab up.",
       "Keep the rockwool dry. Cover it if the building is open to weather."],
      sheets=shs("section"))

# phase 7
phase(7, ["p7", "p7b"],
      [f"<b>Shop, V rail</b>, finished before the rivnuts are set in phase {RIVNUT_PH}: drill the {BASE_W} × {BASE_T} base bars {BASE_BOLT_Y - BASE_Y0} in from the web-side edge, 50 from each end, no more than 500 apart. In each hot bar the middle hole is round {FIX_HOLE}, the rest are {HOT_SLOT[1]} × {HOT_SLOT[0]} slots. Stand the {VLEG} × {VLEG} × {VT} angle on the bar, apex up, its centre {-BASE_Y0} from the web-side edge, and stitch weld it: {TNOTE['weld'][0].lower() + TNOTE['weld'][1:]} Check the bar is straight. Apex about {APEX:.1f} above the bar: measure the first one. The bolts are at x = {'; '.join(', '.join(sp(round(x)) for x in v) for v in V_BOLTS)}.",
       f"<b>Shop, packers:</b> two {RUNNER['w']} × 2.5 strips a bar off your coil, {RIV_CLR} holes at the same centres, {BASE_BOLT_Y - RUNNER['y0']} in from the web-side edge.",
       f"<b>Shop, flat rail:</b> {FRW} × {FRT} flat with five holes {F_BOLT_DX} apart, {FRW / 2 + F_BOLT_Y:g} in from the web-side edge: the middle one round 11, the rest {F_SLOT[1]} × {F_SLOT[0]} slots, countersunk 20 (on the slots at three centres 4 apart, so the head can slide). Fold its channel from {FPK['t']} strip, {FPK['w']} wide × {FPK['h']} high, with the same holes, not countersunk, {F_BOLT_Y - FPK['y0']} in from the web-side edge.",
       f"<b>Shop, cross rails:</b> drill the four cross rails to sheet 14: eleven M6 countersunk holes each. Coat all the rails yourselves. Keep the V rail angle offcut: the transfer car's pack makes its four filler tops from it, {CARFIL['L']} long.",
       f"<b>Cross rails</b>: lay each on its row of three noggins, centred on x = {', '.join(sp(x) for x in XR_X)}, y = {sp(XR['y0'])} to {sp(XR['y1'])}. Mark, drill and set the M6 countersunk rivnuts in the noggin flanges, then screw down, heads flush, threadlocker on all. The screw at y = 0 goes tight. Nip up the ten slotted ones, then back them off a quarter turn.",
       f"<b>Pans</b>: lay them loose in the {w(len(PANS))} runs, x = {sp(PANX0)} to {sp(PANX1)}. Runs 2, 3 and 4 ({', '.join(str(v) for v in PAN_W[1:4])} wide) are five pieces each: {', '.join(f'{sp(a)} → {sp(b)}' for a, b in PAN_X)}, stopping {33 - XR['w'] // 2} clear of each cross rail; the rear pieces of runs 2 and 3 are notched round the end stops. Run 1 is on the right, looking in. The two outer runs ({PAN_W[0]} and {PAN_W[-1]} + {PAN_UP} upstand at the wall) are {', '.join(f'{sp(a)} → {sp(b)}' for a, b in PAN_XO)}, lapped {PAN_LAP}, door-end piece on top. The long edges lie on the purlin flanges, with a {PAN_BUTT} gap over L5 and L6.",
       f"On the outer runs, notch the rear corner of each {', '.join(PM_LAP[:-1])} and {PM_LAP[-1]} {PAN_LAP} along by {PAN_LAP_TRIM} in from the upstand face, through upstand, bend and flat ({PAN_LAP} × {LAP_NOTCH} on the flat blank, before folding). Its flat then lies inside the upstand of the piece below.",
       f"The first outer pieces are the notched {MK['pann']}, one left and one right (looking in): no pan at x &lt; {PAN_NOTCH['x']} beyond |y| {sp(PAN_NOTCH['y'])}, so the front wall stands on the noggin. On the flat blanks (about {BLANK[0]:.0f} left and {BLANK[1]:.0f} right) the notch is {S5A_ALONG:g} along by {S5A_ACROSS} across from the upstand edge, R10 inside corner, cut before folding. The tongues left are {TONGUE[0]:g} and {TONGUE[1]:g}.",
       f"<b>V rail down</b>: packers over the rivnut heads, then each bar on the line written on it, {V_GAP} back from each cross rail's centre. Bolt one bar at a time: {F5_WASH} OD washer, {F5_BOLT} bolt, high-temperature threadlocker (hold point {HP_ORDER}). In a slot, the sleeve stands on the rivnut head and the bolt goes up tight, about {F5_NM} Nm; the bar slides under the washer with {parts.SLEEVE_FLOAT:g} to spare. Tap the bar along until every sleeve is within ±1 of its slot centre, then tighten the middle bolt.",
       f"<b>Flat rail down</b>: channel, legs down, then the flat bar, M10 × 50 countersunk with threadlocker, heads flush. Middle bolt tight; nip up the other four, then back them off a quarter turn. 8 gaps between pieces.",
       f"Check the four <b>gaps in the V rail</b>: {2 * V_GAP} wide, the cross rail clean and flat in each, nothing proud. The transfer car's own fillers stand there. Break the rail-head edges at every gap 2&nbsp;×&nbsp;45°. String-line both rails and check they are level.",
       f"<b>Threshold covers</b> ({MK['tcv']}), {SHD[MK['tcv']]}, {TC_SIZE}" + (f", its {TC_HOLES} holes drilled first" if TC_HOLES else "")
       + f". One each side of the doors, in front of the wall, 3 above the apron plates: on the front closer's top flange and the wall purlin's, x = {sp(TC['x0'])} to {sp(TC['x1'])}, |y| {sp(TC['y0'])} to {sp(TC['y1'])}, {TC_CLEAR:g} clear of where the front track goes. "
       f"{TCS_CL + TCS_WP} {MK['tcs']} each: {TCS_CL} into the front closer at x = {sp(TC['sx'])}, |y| {', '.join(sp(y) for y in TC['sy'])}; {TCS_WP} into the wall purlin at |y| {sp(TC['ya'])}, x = {' and '.join(sp(x) for x in TC['sa'])}."],
      ["Every pan slides a little by hand. No bolt goes through a pan.",
       f"A sleeve in every V rail slot, within ±1 of its centre; the middle bolt of every bar tight, about {F5_NM} Nm.",
       "Every countersunk head flush: a straightedge slides over the flat rail and the cross rails.",
       f"Rails straight ±1 in any 3 m; V apex to flat rail centre {sp(F_LANE - V_LANE)} ±2. V rail top measured (about {Z_V:.0f}) and the figure sent to RDM.",
       f"Four gaps in the V rail, {2 * V_GAP} ±1 each, with a clean cross rail in each.",
       f"Both threshold covers flat on the front closer and the wall purlin, {n('tcs')} screws in, back edges at x = {sp(TC['x1'])}, clear of the front track's place."],
      [f"Don't screw or seal the pans down, and nothing between the pans and the walls. They must be free to grow, about {PANGROW} over the full length when hot.",
       "A rack wheel drops up to 11 into an empty gap. No rack goes past the first gap until the transfer car is right across with its fillers down.",
       "No silicone anywhere inside the oven, the end stop buffers included: it craters powder coat."],
      sheets=shs("pans", "vrail", "fab", "thresh"), images2=["p7c", "p7e", "p7d", ("vrail", f"Rail detail: sheet {SHEET_OF.get('vrail', '')}.")])

# phase 8
phase(8, ["p8", "p8b", "p8d"],
      [f"<b>Shop, with the oven's rails</b> (before the rivnuts go in, phase {RIVNUT_PH}): make the two apron rails like them, {cut(MK['vrc'])} long, with round holes only: V rail bolts at x = {', '.join(sp(x) for x in COLD)}; flat rail, three holes 230 apart.",
       f"Fit them on the rail purlins in front of the doors, x = {sp(COLD0)} to {sp(COLD1)}, the V rail and the flat rail, each on the line written on it. <b>Before you tighten, set the door joint</b>: the oven's rails start at x = {HOT0} and the apron rails end at {sp(COLD1)}, a <b>{HOT0 - COLD1} gap, square cut</b>, each apron rail in line with the oven's rail and level with it. Then bolt them tight: the apron hardly grows, so nothing slides here.",
       f"Break the rail-head edges at the door joint 2&nbsp;×&nbsp;45°.",
       f"Drop the {n('chq')} apron plates ({MK['chq']}, 3 mm sheet) between and beside the apron rails, x = {sp(CHQ_X[0])} to {sp(CHQ_X[1])}, onto the apron noggins and the front closer: {CHQ_SIZES}. {n('cs') // n('chq')} {MK['cs']} each, into the noggin flanges at x = {sp(CHQ_SCREW_X[0])} and {sp(CHQ_SCREW_X[1])}. {PANX0 - CHQ_X[1]} gap to the pans. Smooth sheet is slippery: put grit in the paint.",
       f"<b>Corner covers</b> ({MK['cpc']}), one each side of the apron, where the frame is open down to the slab. Ledge first: an {MK['cpl']} ({sec(MK['cpl'])}, {CCL_L:g} long) on the outside face of the front closer, |y| {sp(CCL['y0'])} to {sp(CCL['y1'])}, heel down, "
       f"its flat leg square and level with the cross purlin tops. {w(CCL_N).capitalize()} {MK['cpls']} through it into the closer web, {CCL_UP:g} up from the closer's underside, at |y| {', '.join(sp(y) for y in CCL['y_screw'])}.",
       f"Then the cover, two layers of 3 mm sheet {CC_SIZE}, on {CN(0)}'s top flange, the base edge purlin's and the ledge: x = {sp(CC['x0'])} to {sp(CC['x1'])}, |y| {sp(CC['y0'])} to {sp(CC['y1'])}, {CC_STEP:g} below the apron. "
       f"{sum(CC_PER)} {MK['cpcs']} each: into {CN(0)} at x = {sp(CC_X_C1[0])} and into the ledge at x = {sp(CC_X_LDG[0])}, both at |y| {' and '.join(sp(y) for y in CC_Y)}; into the base edge purlin at |y| {sp(CC_BEP_Y[0])}, x = {' and '.join(sp(x) for x in CC_X_BEP)}.",
       f"<b>Roll test</b>, once the booth floor's rails are joined and have their end stops (hold point {HP_RACK}, page {hp_pages(HP_RACK)}): put the transfer car right across, look that its four fillers are down, then push an empty rack the full length and back. Car not built yet? Roll the rack only up to the first gap, x = {sp(XR_X[0] - V_GAP)}, and do the rest when it is. Look for tight spots, check the V wheels sit on the apex all the way and the flat wheels' flanges touch nothing. Then rack out, and roll the empty car back and across again.",
       "<b>Every day, with the car</b> (from its pack, rev D, which is the master copy): " + " ".join(f"<b>{i + 1}</b> {t}" for i, t in enumerate(parts.CAR_ORDER)) + f" <b>{parts.GAP_RULE}</b>"],
      [f"Door gap {HOT0 - COLD1} ±1, square.", "Oven and apron rail tops level across the joint ±1.", f"Apron plates flat on their noggins, tops at {CHQ_TOP:g}.",
       f"Both corner covers down on their ledges, {n('cpcs') + n('cpls')} screws in.", "Rack rolls the full length without binding, over all four of the car's fillers."],
      [f"The corner covers lie {CC_STEP:g} below the apron: a step down beside the rails.",
       f"Until the booth floor's rails are joined, bar off the apron front: no rack on the rails (hold point {HP_RACK})."],
      sheets=shs("pans", "door"), images2=["p8c", ("door", f"Door threshold: sheet {SHEET_OF.get('door', '')}.")])

# phase 9
phase(9, ["p9", "p9b"],
      ["Survey the rail tops and the wall purlin top flanges, and write the levels down.",
       f"<b>Side tracks</b>: x = {sp(WALL['side_x'][0])} to {sp(TRACK['side_x1'])}, {TRK_PAST} past the rear wall, on the wall purlin top flange, |y| {sp(parts.TRK_O0)} to {sp(parts.TRK_O1)}: two {sp(TRACK['joint'])} lengths a side, butted at x = {sp(TRACK['joint'])}. Cut the inner leg away for x &lt; {TRACK['cut0']} and x &gt; {sp(TRACK['cut1'])} so the front and rear panels drop in. Screw to the wall purlin at y = ±{sp(TRK_Y)} with {MK['tsf']} wafers, no more than {TSF_MAX} apart, with one {TSF_JOINT} each side of the joint: {TSF_SIDE // 2} a side.",
       f"<b>Front tracks</b> ({MK['trkf']}, the {TRACK_F['t']:g} U, {TRKF_L} long): |y| {sp(TRKF_Y[0])} to {sp(TRKF_Y[1])} on the x = {sp(X_NF)} noggin, over the stiffeners, behind the threshold covers. "
       f"{w(TSFA_PER).capitalize()} {MK['tsfa']} wafers each into the noggin's top flange at x = {sp(TSFA_X[0])}, |y| {', '.join(sp(y) for y in TRACK_F['sy'])}. This is the oven's fixed point: the other walls drag on their gaskets, and the {TRACK_F['t']:g} legs hold that by bearing on the panels.",
       f"<b>Rear track</b>: |y| up to {sp(parts.TRK_O0)}, loose on the x = {sp(_NG('under rear wall')[0])} noggin. No screws into the floor.",
       f"Lay the gasket in every track, under every panel, to x = {sp(TRACK['side_x1'])} on the sides.",
       f"<b>Walls</b>: the side panels stand loose in their tracks, so the floor and the walls can slide past each other either way. The front panels stand {WALL_F_UP:g} higher, in their {TRACK_F['t']:g} tracks: screw the track legs into the panel skin only to locate them, {FACE_SCR} per face ({TSL_FRONT} {MK['tsl']}). The rear wall slides: screw its track's outside leg to the panel only ({TSL_REAR} {MK['tsl']}).",
       f"<b>Side flashing</b> ({MK['fls']}): {w(n('fls') // 2)} {FLS_L} lengths a side, lapped {FLASH['lap']}: {FLASH['up']} up behind the cladding (loose), {FLASH['top']} across the edge purlin, {FLASH['down']:g} down over the open sides of the edge purlin and the base edge purlin, {FLASH['hem']} hem, ending {HEM_DOWN:g} below the base frame. Screw it to the edge purlin's top and bottom lips and the base edge purlin's bottom lip, {' / '.join(str(z) for z in reversed(FLS_Z))} up: {TSL_FLS // 2} a side." + (f" {FLS_FOLD}." if FLS_FOLD else ""),
       f"<b>Apron flashing</b> ({MK['fla']}), x = {sp(FLA[0])} to {sp(FLA[1])}: {FLASH['top']} over the base edge purlin's top flange, {FLA_DOWN} down over its open side, {FLASH['hem']} hem. Screw it to the top and bottom lips, {' / '.join(str(z) for z in reversed(FLA_Z))} up ({TSL_FLA // 2} a side); it butts the side flashing at x = {sp(FLA[1])}." + (f" {FLA_FOLD}." if FLA_FOLD else ""),
       f"<b>Rear flashing</b> ({MK['flr']}): {FLASH['up']} up, {FLR_DOWN} down over the rear closer and {LASTC}, {FLASH['hem']} hem, with {FLASH['ret']} returns. It stops {FLR_ABOVE} above the bottom of the base frame, so it stays off the slab, and stands off {parts.FL_OFF:g} over the wafer heads. Screw it to the rear closer only ({TSL_FLR}); its lower part hangs free, and the returns lap loose outside the side flashing: it moves with the closer.",
       f"<b>Silicone</b> ({F8M}): {F8_WHERE[0].lower() + F8_WHERE[1:]}.",
       f"The outer insulation (yours, later) stands on the floor between the wall and edge purlins. Keep its rear cladding at least {REAR_FREE} clear behind the floor's rear end (x = {sp(X1)}). At both rear corners notch it round the side-track end, about {OUT_NOTCH[0]:g} along × {OUT_NOTCH[1]:g} across × {OUT_NOTCH[2]:g} high."
       + (f" <b>HOT SURFACE labels</b> ({LABELS_Q}): {LABELS_AT}." if LABELS_AT else ""),
       *([f"<b>Mice (your choice).</b> {MICE[0].upper() + MICE[1:]}"] if MICE else []),
       f"<b>First heat-up</b>, once hold point {HP_HEAT} is cleared: bring it up in steps ({round(T_RUN / 3)}, {round(2 * T_RUN / 3)}, then {T_RUN} °C, an hour at each). Check the door gap is still about {HOT0 - COLD1}, the transfer car still goes across and back with its fillers dropping in, no rail bolt has come loose, the sliding bolts have moved away from the heel end of their slots, the rear closer is free and a rack rolls while hot: the first rack only once hold point {HP_RACK} is cleared."],
      ["Levels recorded.", f"Side tracks screwed to the wall purlins; front tracks ({MK['trkf']}) to the noggin, {TSFA_PER} wafers each; rear track to the panel only.",
       f"Gasket under every panel, to x = {sp(TRACK['side_x1'])} on the sides.",
       f"Flashing screwed to the purlin lips and the rear closer only; returns loose. The side hem ends {HEM_DOWN:g} below the base frame ({SHIM - HEM_DOWN:g} above the slab on a {SHIM} pack), the rear flashing {FLR_ABOVE} above it"
       + (f": every hem at least {HEM_CLEAR} clear of the slab, bumps ground (hold point {HP_SLAB})." if HEM_CLEAR else "."),
       "Side and apron flashing folded round the purlin ends at the front.",
      ] + (["HOT SURFACE labels on."] if LABELS else []) + ["First heat-up checks done."],
      [f"Never screw the side panels or the rear track to the floor: at the rear wall the oven (its panels grow about {OVENGROW}) and the floor move past each other, either way. At the front wall they hardly move.",
       "No silicone inside the oven: it craters powder coat." + (f" The door skirts are {SKIRT} (hold point {HP_RDM})." if SKIRT else "")
       + f" The end stop buffers are a spring or a rubber that is not silicone (hold point {HP_ENG})."],
      sheets=shs("notes", "wall"), images2=["p9c", "p9d", ("wall", f"Wall base: sheet {SHEET_OF.get('wall', '')}.")])

# ------------------------------------------------------------------ sign-off
rows = []
for k, t, pno in PH:
    rows.append(f"<tr><td>{k}</td><td>{t}</td><td></td><td></td><td></td></tr>")
_r = lambda a, b: f"page {a}" if a == b else f"pages {a} to {b}"
CONTENTS = ([f"Design check and hold points: {_r(dc_first, dc_last)}", f"Before you start: {_r(PAGE_OF['start'], PAGE_OF['ph1'] - 1)}"]
            + [f"Phase {k}: {t}: page {pno}" for k, t, pno in PH] + [f"Sign-off sheet: page {len(pages) + 1}"])
page("Sign-off sheet", nb(f"""
<table class="sign"><thead><tr><th>Phase</th><th>Work</th><th>Checked by</th><th>Date</th><th>Notes / levels</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<div class="cols2" style="margin-top:6mm">
<div><h3>Plan set (rev {REV})</h3>{ul(SHEETS_SC)}</div>
<div><h3>Contents of this manual</h3>{ul(CONTENTS)}</div>
</div>"""), "Keep with the job")

# every mark the text names must be a mark the model has (the drawings' own labels are checked by plans.py)
_VALID = {re.sub(r"-\d+$", "", r[0]) for r in _S["SHEET"]} | {T["mk"] for T in _DB.types if T["mk"]} | {r[0] for k in ("CUT", "SHEET", "FIX", "INSUL") for r in _S[k]}
_BADMK = [(m.group(1), m.string[max(0, m.start() - 50):m.end() + 20]) for t_, k_, b_ in pages
          for m in re.finditer(r"(?<![\w-])([ASFN]\d{1,2}[a-z]?)(?![\w])", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<svg.*?</svg>", " ", f"{t_} {b_}", flags=re.S))))
          if m.group(1) not in _VALID]
for _m, _ctx in _BADMK:
    print(f"WARNING: the text names {_m}, which the model does not have: …{_ctx}…")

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
.cols2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:9mm}.cols3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8mm}
.cols2w{display:grid;grid-template-columns:minmax(0,1.22fr) minmax(0,1fr);gap:8mm}
table.need.wrap td:first-child{white-space:normal}table.need.free td:last-child{white-space:normal}
table.need.small td,table.need.small th{font-size:7.3pt;padding:.5mm 1.2mm}
.phase{display:grid;grid-template-columns:121mm 1fr;gap:7mm;height:100%}
.imgs{display:flex;flex-direction:column;gap:2.5mm}
.imgs figure{margin:0;overflow:hidden}.imgs img{width:100%;height:auto;display:block;border:.25mm solid #bbb}
.imgs figure.draw{border:.25mm solid #bbb;padding:1.5mm;background:#fff}.imgs figcaption{font-size:7pt;color:#555;margin-top:1mm}
.tint{font-size:7pt;color:#777;margin:0}
.dwg svg{display:block}
.nodwg{display:flex;align-items:center;justify-content:center;border:.3mm dashed #999;color:#777;font-size:8pt;background:#fafafa}
.plan svg{display:block}
.key{font-size:7pt;color:#444;margin:1mm 0 2mm}.key span{display:inline-block;vertical-align:middle;margin-right:1mm}
.dot{width:2.4mm;height:2.4mm;border-radius:50%;border:.25mm solid #111}.dot.fx{background:#d2452a}.dot.sl{background:#fff}
.bar{width:1.4mm;height:3mm;background:#d2452a;border:.2mm solid #111}.dash{width:6mm;border-top:.35mm dashed #1f5f86}
.dcimgs{display:grid;grid-template-columns:1fr 1fr;gap:3mm;margin-bottom:2mm}.dcimgs figure{margin:0}
.dcimgs img{width:100%;height:31mm;object-fit:cover;display:block;border:.25mm solid #bbb}.dcimgs figcaption{font-size:7pt;color:#555;margin-top:.8mm}
ol.steps{margin:0;padding-left:5mm}ol.steps li{margin-bottom:1mm}
ul.dots{margin:0;padding-left:4.5mm}ul.dots li{margin-bottom:1.1mm}
ul.tick{margin:0;padding:0;list-style:none}ul.tick li{padding-left:5mm;position:relative;margin-bottom:.8mm}
ul.tick li::before{content:"";position:absolute;left:0;top:.6mm;width:2.6mm;height:2.6mm;border:.3mm solid #111}
table{border-collapse:collapse;width:100%}
table.need td,table.need th{border-bottom:.2mm solid #ccc;padding:.7mm 1.5mm;text-align:left;vertical-align:top;font-size:8pt}
table.need th{font-size:7pt;color:#555;text-transform:uppercase;letter-spacing:.05em;border-bottom:.3mm solid #111}
table.need td:first-child{font-weight:700;white-space:nowrap}table.need td:last-child{white-space:nowrap}
.box{border:.35mm solid #111;padding:2mm 3mm;margin-top:2.5mm}.box p{margin:0}
.hold.ref h4{font-size:8pt}.hold.ref p{font-size:7.6pt}
h3.sec{font-size:12.5pt;margin:0 0 2mm;padding-bottom:1mm;border-bottom:.35mm solid #111}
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
    body = re.sub(r"⟦(\w+)⟧", lambda m: str(PAGE_OF[m.group(1)]), body)     # page numbers from pg()
    hd = "" if i == 0 else f'<div class="hd"><h2>{title}</h2><span class="k">{kicker}</span></div>'
    out.append(f'<div class="pg">{hd}<div class="bd">{body}</div><div class="ft"><span>Oven floor platform · construction manual · rev {REV} · {DATE} · concept design, not checked by an engineer</span><span>{i+1} / {N}</span></div></div>')
out.append("</body></html>")
open(os.path.join(here, "manual.html"), "w").write("".join(out))
print("pages", N)
