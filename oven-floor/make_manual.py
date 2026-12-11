"""Phase-by-phase construction manual (A4 landscape HTML, printed to PDF with Chromium).
Usage: python3 make_manual.py <dir with the 3D renders listed in stages_h.json: p1.png ... p9.png, the close-ups, cover.png>
       python3 make_manual.py --views <stages_h.json>    writes that view list from the model (render it with shot4.js)
"""
import base64, html, io, itertools, json, math, os, re, sys
from collections import Counter
from PIL import Image
import parts
from geom import *

here = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(here, "plans.json")))
D = P.get("drawings") or {}
DATE = "11 Dec 2026"
_DB = parts.build()
_S = parts.schedules(_DB)
_CNT = {T["key"]: T["count"] for T in _DB.types}
_CONN = {c["id"]: c for c in parts.CONNS}
HOLDS = parts.holds(_DB)                                      # (number, when, text): never reworded here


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


def nb(s):
    """Keep numbers like 12 000 or 1 250 on one line: a no-break space as the thousands separator (text only, never SVG)."""
    return _NB.sub(" ", s) if isinstance(s, str) else s


def w(k):
    """Small counts as words, as a person would write them."""
    return {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}.get(k, str(k))


def pm(vals):
    return ", ".join("±" + sp(v) for v in vals)


def key(p):
    return _DB.types[p["t"]]["key"]


def labelled(k, prefix):
    """How many parts of type k have a label starting with prefix."""
    return sum(1 for p in _DB.parts if key(p) == k and p["l"].startswith(prefix))


def xx(s):
    """Cutting-list text as printed: 75 x 75 -> 75 × 75, +- -> ±."""
    return re.sub(r"(?<=\d) x (?=\d)", " × ", str(s)).replace("+-", "±")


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


FIXD = {r[0]: xx(r[1]).replace(" C+", " °C+") for r in _S["FIX"]}   # fixing descriptions, as on the cutting list
CUTR = {r[0]: r for r in _S["CUT"]}
sec = lambda m: xx(CUTR[m][1])                               # section of a cutting-list line: 75 × 75 × 6 angle
INS_D = {r[0]: xx(r[1]).replace("m3", "m³").replace(" C or", " °C or") for r in _S["INSUL"]}
SHD = {r[0]: xx(r[1]) for r in _S["SHEET"]}
SHEETS = ['01 Notes, levels and sheet list', '02 Base frame: cross purlins, base edge purlins, edge brackets and packs',
          '03 Strips between the purlins', '04 Top purlins, crossing cleats and setting-out', '05 Floor pans and rails',
          '06 Section A-A and wall base detail', '07 Rail detail', '08 Fabricated parts and fixing details', '09 Door threshold',
          '10 Connection schedule: every joint, ply by ply', '11 Connection schedule (2 of 2)', '12 Cutting list: steel',
          '13 Sheet, insulation, fixings and stock order']
SHEET_OF = {"frame": "02", "sheet": "03", "purlins": "04", "pans": "05", "section": "06", "wall": "06", "vrail": "07", "fab": "08", "door": "09"}
SH_CONN = next(t[:2] for t in SHEETS if "Connection schedule" in t)
SH_CUT = next(t[:2] for t in SHEETS if "Cutting list" in t)
SH_STOCK = next(t[:2] for t in SHEETS if "stock order" in t)


def shs(*ks):
    """Plan sheet numbers for a phase page, from the sheet list."""
    m = {**SHEET_OF, "conn": SH_CONN, "notes": SHEETS[0][:2]}
    return ", ".join(sorted({m[k] for k in ks}))

# ------------------------------------------------------------------ numbers taken from the model
TNOTE = {t["key"]: t["note"] for t in _DB.types}               # the model's own notes, for numbers it keeps only there
HOT = 12e-6 * (180 - 20)                                     # steel growth per mm, 20 to 180 °C
NCP = len(CPX)
CN = lambda k: f"C{k + 1}"
LN = lambda i: f"L{i + 1}"
FIXC = " and ".join(CN(k) for k in FIXED_CPS)                # C1 and C2: the fixed point
SLIDE_K = [k for k in CLEATED_CPS if k not in FIXED_CPS]
SLIDEC = f"{CN(SLIDE_K[0])} to {CN(SLIDE_K[-1])}"            # C3 to C20: sliding cleats
LASTC = CN(NCP - 1)                                          # C21: turned round, no cleats
ROLE = {r: [i for i, l in enumerate(LONG) if l[4] == r] for r in ("edge", "wall", "rail")}
LNAMES = {r: (f"{LN(v[0])} to {LN(v[-1])}" if len(v) > 2 else " and ".join(LN(i) for i in v)) for r, v in ROLE.items()}
RAILY = sorted(LONG[i][0] for i in ROLE["rail"])
WALLY = max(abs(LONG[i][0]) for i in ROLE["wall"])
EDGEY = max(abs(LONG[i][0]) for i in ROLE["edge"])
FIX_UNDER = {k: [LN(i) for i, l in enumerate(LONG) if l[4] != "edge" and l[2] < CPX[k] < l[3]] for k in FIXED_CPS}


def xbolt(k):
    """Top purlin bolt x at cross purlin k, at 10 to 25 °C: g behind the web at a fixed cleat, the cold position at a sliding one."""
    return CPX[k] - CP_DIR[k] * (CL["g"] if k in FIXED_CPS else CL_SLIDE["cold"])


X_FIX = xbolt(max(FIXED_CPS))                                 # the C2 bolts: the purlins grow toward the rear from here
GROW = round(HOT * (X1 - X_FIX))                              # rear end of the top purlins and the rear closer, at 180 °C
GROW20 = round(HOT * (xbolt(SLIDE_K[-1]) - X_FIX))            # at the last sliding cleat (C20)
TRAVEL = CL_SLIDE["c1"] - CL_SLIDE["cold"]                    # slot travel left from the cold position
HEEL = CL_SLIDE["cold"] - CL_SLIDE["c0"]                      # cold bolt from the heel end of its slot
OVENGROW = round(HOT * WALL["rear"][0])                       # the oven's own panels, front wall to rear wall, when hot
PANGROW = round(HOT * (PANX1 - PANX0))
LEG_A_UP, LEG_B_UP, LEG_A_TOP = Z_HA - CL["z0"], Z_HB - CL["z0"], CL["a_top"] - CL["z0"]
LEG_B_PROUD = round(CL["z0"] + CL["H"] - Z_ST)                # cleat top above the strips: slab layer 1 is notched round it
WA, WB, WT = 2 * M16["w_r"], 2 * M16["hw_r"], M16["w_t"]      # 34 OD and 50 OD washers, 3 thick
BOLT = f"M16 × {BOLT_L}"
SLV = f"{SLEEVE_X['od']:g} × {(SLEEVE_X['od'] - SLEEVE_X['id']) / 2:g} CHS, {SLEEVE_X['L']:g} long"
SLV_PROUD = SLEEVE_X["L"] - CL["t"]
ROLLED = f"C{PD} × {PB} × {PL} × {PT:g}"
GIRTH = PD + 2 * PB + 2 * PL
NLAY = round((Z_W1 - Z_W0) / SLAB["T"])                     # slab layers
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

# packs
_SH = [p["b"][0] for p in _DB.parts if key(p) == "shim"]
PACK_X = sorted({round((b[0] + b[1]) / 2, 1) for b in _SH})   # on the cross purlin flange centres
PACK_Y = sorted({round((b[2] + b[3]) / 2, 1) for b in _SH})
PACK_IN = sorted({abs(y) for y in PACK_Y})[:-1]               # under the top purlin flanges
PACK_EDGE = max(abs(y) for y in PACK_Y)                       # under the base edge purlin, flush with the edge
PACK_CP = labelled("shim", "Pack under C")
PACK_BEP = n("shim") - PACK_CP
PACK_SIDE = round(_SH[0][1] - _SH[0][0])
PLATES = ", ".join(str(p) for p in PACK_PLATES[:-1]) + f" and {PACK_PLATES[-1]}"
_PN = re.search(r"PACK_PLATES\s*=.*#\s*at most (\d+) plates a pack: every size from (\d+)", open(os.path.join(here, "geom.py")).read())
MAXPL, PACK_LO = (int(_PN.group(1)), int(_PN.group(2))) if _PN else (3, 2)   # geom keeps these in its PACK_PLATES note
if not _PN:
    print("WARNING: geom.py PACK_PLATES note not found: 3 plates a pack, packs from 2 assumed")
_SIZES = {sum(c) for k in range(1, MAXPL + 1) for c in itertools.combinations_with_replacement(PACK_PLATES, k)}
PACK_HI = next(s for s in range(PACK_LO, 100) if s not in _SIZES) - 1      # every size from PACK_LO up to here
GRIND = SHIM - PACK_LO                                        # a spot higher than this above the datum is ground down
HEM_DOWN = FLASH["down"] - Z_P                                # flashing hem below the base frame
DIAG = round(math.hypot(X1 - X0, 2 * EDGE))

# strips
SROWS = parts.strip_rows()
STRIP_W = [round(b - a) for a, b, j in SROWS]
_ST = [p for p in _DB.parts if key(p) == "strip"]
JOINTS = sorted({round(min(b[0] for b in p["b"])) for p in _ST} - {round(STRIP_X0)})
JOINT_C = [CN(k) for k in STRIP_JOINT_CPS]
STRIP_CUTS = ", ".join(f"{r[3]} of " + " × ".join(sp(int(v)) for v in r[2].split(" x ")) for r in _S["SHEET"] if r[0] == "S1")
SS_MAX = int(re.search(r"at most (\d+) apart", _DB.types[_DB.tix["ss"]]["note"]).group(1))
_SS = [p["c"][0] for p in _DB.parts if key(p) == "ss"]
_SSN = Counter(p["l"] for p in _DB.parts if key(p) == "ss")
SS_ROW, SS_JOINT = min(_SSN.values()), max(_SSN.values())
SS_X0 = min(c[1] for c in _SS)                                # the front row, on the bit of the C2 flange under the strips
JOFF = round(min(abs(c[1] - j) for c in _SS for j in JOINTS))
_SSY = sorted({round(c[2], 1) for c in _SS})
SS_IN = round(min(min(abs(y - a), abs(y - b)) for y in _SSY for a, b, j in SROWS if a < y < b and sum(a < v < b for v in _SSY) > 1))
SS_BAY = [sum(a < y < b for y in _SSY) for a, b, j in SROWS]
SS_GAP = max(v - u for a, b, j in SROWS for u, v in zip([y for y in _SSY if a < y < b], [y for y in _SSY if a < y < b][1:]))
NARROW = min(STRIP_W)

# noggins
NOGS = Counter((p["meta"]["L"], p["meta"]["cope"]) for p in _DB.parts if key(p) == "nog")
NOGL = ", ".join(f"{q} × {sp(L)} " + ("square", "coped one end", "coped both")[c] for (L, c), q in sorted(NOGS.items(), key=lambda kv: (-kv[0][0], kv[0][1])))
NOG_ROOM = round(NOG[3][0] - (XT + T_STD + NOG_CLEAT["t"]))  # x = −200 cleat face to the x = 0 noggin web
L23 = round(next(g["yb"] - g["ya"] for g in parts.nog_pieces() if g["j"] == 1))   # the noggin between L2 and L3
NOG_SHORT = round(next((g["fb"] - g["fa"]) - (g["yb"] - g["ya"]) for g in parts.nog_pieces()))   # cut short of web to web
BTB = len({p["l"] for p in _DB.parts if key(p) == "ns3"})
BTB_SCR = n("ns3") // BTB
STF_SCR = labelled("ns", "Stiffener screw") // n("stf")
NPS_X = [p["c"][0][1] for p in _DB.parts if key(p) == "nps"][0]
SNIPE = xx(re.search(r"sniped (\d+ x \d+)", CUTR["A12"][4]).group(1)) if "sniped" in CUTR["A12"][4] else ""
NOGROW = {r[4]: r[0] for r in NOG}
_NG = lambda name: next(r for r in NOG if r[4] == name)

# rails and pans (unchanged in principle from the rail layer of the model)
HOT_A, HOT_B, COLD = parts.plate_bolts(HOT0, HOT_SPLICE[0]), parts.plate_bolts(HOT_SPLICE[1], HOT1), parts.plate_bolts(COLD0, COLD1)
PAN_X = []
_a = PANX0
while True:
    _b = min(_a + PAN_L, PANX1)
    PAN_X.append((_a, _b))
    if _b >= PANX1:
        break
    _a = _b - PAN_LAP
TONGUE = PAN_NOTCH["y"] - (VR[-1] + PAN_GAP_B)              # S5a tongue: notch edge to the pan's bolt-side edge
TUCK, TUCK_B = BASE_W / 2 - PAN_GAP, BASE_W / 2 - PAN_GAP_B  # pan edge under the base plate: web side, bolt side
PAN_W = {r: round(b - a) for r, (a, b) in zip(("outer", "inner", "mid"), PANS)}   # flat widths: outer run, S3/S4, S7/S8
BLANK = PAN_W["outer"] + PAN_UP - parts.BEND_DED            # outer pan blank before folding
LAP_NOTCH = round(BLANK - (PAN_W["outer"] - PAN_LAP_TRIM))  # outer lap notch across the blank (50 along)
S5A_ALONG, S5A_ACROSS = PAN_NOTCH["x"] - PANX0, round(BLANK - TONGUE)
ON_FLANGE = XT + PB - PANX0                                 # pans onto the front closer's top flange
APEX = Z_V - Z_PLT
STOP_TOP = Z_PLT + STOP["leg"]
STOP_FILLET = re.search(r"(\d+) fillet", TNOTE["stop"]).group(1)
STOP_CLEAR = int(re.search(r"at least (\d+) above the wheel axle", TNOTE["stop"]).group(1))
STOP_BIGLEG = int(re.search(r"Bigger wheels: (\d+) ×", TNOTE["stop"]).group(1))
RROOT = STOP_TOP - STOP_CLEAR - Z_V                         # biggest groove-root radius the stop suits
STOP_BIG = Z_PLT + STOP_BIGLEG                              # the bigger stop, long leg up
SPACER_OD = int(re.search(r"(\d+) OD [x×] \d+ spacer", FIXD["F5"]).group(1))
F5_KIT = re.sub(r"\s*\+\s*M10 steel rivnut.*$", "", FIXD["F5"]).replace(" + ", ", ")   # bolt, washer, spacer
SPACER_CLEAR = PAN_GAP_B - BASE_BOLT_Y - SPACER_OD / 2      # bolt-side pan edge to the spacer
CHQ_SIZES = xx([r for r in _S["SHEET"] if r[0] == "S9"][0][2])
_PAST = [c for c in parts.CONNS if c.get("past") is not None]
MINPAST = min(c["past"] for c in _PAST)
MINNAME = [c for c in _PAST if c["past"] == MINPAST][0]["name"]
_KN = re.search(r"at least (\d+) kN", " ".join(t for k, wh, t in HOLDS))
STOP_KN = _KN.group(1) if _KN else "10"
_PS = re.search(r"plus (\d+) ?%", " ".join(t for k, wh, t in HOLDS))
PACK_SPARE = _PS.group(1) if _PS else "15"                    # spare pack plates, as hold point 4 says

# wall base, tracks and flashing
TRK_PAST = TRACK["side_x1"] - WALL["rear"][1]               # side tracks past the rear wall
TRK_Y = (parts.TRK_O0 + parts.TRK_O1) / 2                     # side track screw line
FLS_L = " / ".join(sp(L) for L in sorted({round(p["b"][0][1] - p["b"][0][0]) for p in _DB.parts if key(p) == "fls"}))
FLA = [p["b"][0] for p in _DB.parts if key(p) == "fla"][0]
FLA_DOWN = round(Z_C - min(b[4] for p in _DB.parts if key(p) == "fla" for b in p["b"]))
FLR_DOWN = round(Z_P - min(b[4] for p in _DB.parts if key(p) == "flr" for b in p["b"]))
FLR_L = 2 * EDGE + 2 * FLASH["ret"]
TSF_SIDE, TSF_FRONT = labelled("tsf", "Side track"), labelled("tsf", "Front track")
TSL_FRONT, TSL_REAR = labelled("tsl", "Front track leg"), labelled("tsl", "Rear track leg")
TSL_FLS, TSL_FLR, TSL_FLA = labelled("tsl", "Side flashing"), labelled("tsl", "Rear flashing"), labelled("tsl", "Apron flashing")
TSF_MAX = re.search(r"at most (\d+) apart", TNOTE["tsf"]).group(1)          # side track screws
TSF_JOINT = re.search(r"(\d+) each side of the butt joint", TNOTE["tsf"]).group(1)
FACE_SCR = TSL_FRONT // (2 * labelled("trk", "Front wall track"))
OUT_NOTCH = (TRACK["side_x1"] + 25 - WALL["rear"][1], 5 * -(-(parts.TRK_O1 - parts.TRK_O0) // 5), TRACK["leg"] + 5)

X_NF = _NG("under front wall")[0]                            # the noggin row under the front wall
_EPS = [p["c"][0] for p in _DB.parts if key(p) == "eps"]     # edge purlin screws: head cylinders
EPS_Y, EPS_Z = round(abs(_EPS[0][2])), _EPS[0][3]
EPS_STEP = parts.EPS_X[1] - parts.EPS_X[0]
RIVNUT_PH = next(T["ph"] for T in _DB.types if T["key"] == "lp")   # set in the rail purlins' top flanges, once they are down
if RIVNUT_PH not in (3, 4):
    print(f"WARNING: the rail purlins go down in phase {RIVNUT_PH}; the manual only places the rivnut step in phase 3 or 4")

# ------------------------------------------------------------------ the 3D views (stages_h.json)
OVER = ((4300, 0, 200), 140, 27, 14500)                       # one camera for every stage overview and the cover
_x4, _w4 = CPX[3], LONG[ROLE["rail"][1]][0]                   # C4, at the y = −200 rail line
_xs4 = xbolt(3)
_xr = HOT_A[1]                                                # a slotted base-plate bolt
_xm = (HOT_A[0] + HOT_A[1]) / 2                               # between two base-plate bolts
_xj = CPX[STRIP_JOINT_CPS[0]] + CP_DIR[STRIP_JOINT_CPS[0]] * PB / 2       # strip joint on the C6 flange centre
_xn = CPX[STRIP_JOINT_CPS[0]] - 60
CLOSE = [  # id, stage, target, az, el, d, caption, extra
    ("p1b", 1, (_x4 + 40, -BEP_W + 40, 110), 55, 18, 560, f"{CN(3)} at the left edge: the edge bracket, {w(len(EB_UP))} {BOLT.split(' ×')[0]} through each purlin.", dict(tint=.25)),
    ("p1c", 1, (-300, -1500, 0), 215, 32, 1900, "Cross purlins hidden: the packs (red) along each cross purlin line and under the base edge purlin.", dict(tint=.15, hideT=["cp"], hi="shim")),
    ("p2b", 2, (_x4 + 40, _w4 + 20, Z_C - 30), 45, 30, 650, f"{CN(3)} at the y = {sp(_w4)} rail line: leg A bolted to the cross purlin, leg B up.", {}),
    ("p3b", 3, (CPX[1] + 30, _w4 + 40, Z_S + 30), 40, 26, 460, f"Fixed crossing at {CN(1)}: the rail purlin on the cross purlin, bolted tight.", {}),
    ("p3c", 3, (_xs4, _w4 - 10, Z_HB), 170, 12, 420, f"Sliding crossing at {CN(3)}, cut through the bolt: the sleeve (red) in the slot.", dict(cx=_xs4, hi="slv")),
    ("p3d", 3, (parts.EPS_X[5], -EPS_Y, EPS_Z), 240, 45, 520, "The edge purlin from outside, its top half cut away: a screw (red) down through its bottom flange into the base edge purlin.", dict(cz=330, hi="eps", tint=.3)),
    ("p4b", 4, (_xj, -560, Z_ST), 120, 25, 450, f"Cut along the floor at {CN(STRIP_JOINT_CPS[0])}: two strips butt on the flange, a screw row each side.", dict(cy=-560, hi="ss")),
    ("p4c", 4, (_xn, -2030, Z_ST + 20), 200, 20, 800, f"Cut across the edge in front of {CN(STRIP_JOINT_CPS[0])}: the {sp(STRIP_W[0])} strip, one screw per cross purlin.", dict(cx=_xn, hi="ss")),
    ("p5b", 5, (40, -1235, Z_S + 110), 215, 45, 620, f"Top flanges cut away: the x = {sp(X_NF)} noggin coped past the lips of {LN(ROLE['rail'][0])}, and its cleat.", dict(cz=Z_P - 30, hi="ncl")),
    ("p5c", 5, (XT, -1500, Z_S + 110), 215, 30, 1700, f"Left front corner: the front closer (x = {sp(XT)}) and the noggin under the front wall.", {}),
    ("p6b", 6, (2500, -600, Z_ST + 80), 200, 22, 1300, f"Cut across the floor: soft roll inside each C, {w(NLAY)} layers of slab on the strips.", dict(cx=2500)),
    ("p7b", 7, (_xr, 1250, Z_P + 16), 165, 18, 420, "Cut through a slotted base-plate bolt: rivnut, spacer, sleeve (red), washer.", dict(cx=_xr, hi="rns")),
    ("p7c", 7, (_xm, 1200, Z_P + 6), 200, 14, 330, "The rail, cut: V rail, base plate and runner over the purlin web, pans tucked under.", dict(cx=_xm)),
    ("p8b", 8, (-400, 0, Z_P + 4), 145, 38, 1650, "The apron: cold rails, and chequer plate between the base plates.", dict(tint=.5)),
    ("p8c", 8, (4, 200, Z_V - 27), 205, 40, 620, "Door line: the square gap between the cold and the hot rail.", {}),
    ("p9b", 9, (3000, 2030, 300), 205, 18, 1150, "Cut across the right edge, outer insulation hidden: the side flashing (red) over the open sides of the edge purlin and the base edge purlin; the wall panel in its track on the wall purlin.", dict(cx=3000, hideT=["outer"], hi="fls")),
    ("p9c", 9, (30, 1640, Z_P + 11), 18, 30, 900, "Inside the front corner: the notched pan, the front and side tracks.", dict(tint=.05)),
    ("dcs", 7, (STOP["x"] + 30, 1200, Z_P + 91), 210, 30, 620, f"End stop at x = {sp(STOP['x'])}, welded across the rear base plate.", dict(tint=0)),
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


def hold(text, title="Hold point"):
    return f'<div class="box hold"><h4>{title}</h4><p>{text}</p></div>'


# ------------------------------------------------------------------ hold points: where each one falls
def hold_places(when):
    """Where a hold point is shown in full, from its 'when' text: a phase number, or 'order' (the materials page)."""
    t, at = when.lower(), []
    if "roll" in t or "punch" in t:
        at.append(1)
    at += [int(m) for m in re.findall(r"before phase (\d+)", t)]
    if "heat-up" in t or "loading racks" in t:
        at.append(len(parts.PHASES))
    if "order" in t:
        at.append("order")
    return at or ["start"]


HOLD_AT = {k: hold_places(when) for k, when, text in HOLDS}
HOLD_TXT = {k: (when, text) for k, when, text in HOLDS}


def hold_box(k):
    when, text = HOLD_TXT[k]
    return hold(text, f"Hold point {k} · {when}")


pages = []
PAGE_OF = {}


def page(title, body, kicker="", text=True, tag=None):
    if tag:
        PAGE_OF[tag] = len(pages) + 1
    pages.append((title, kicker, nb(body) if text else body))


def pg(tag):
    """Page number of a tagged page, filled in once every page is laid out."""
    return f"⟦{tag}⟧"


def hp_pages(k):
    return " and ".join(pg(f"ph{a}" if isinstance(a, int) else a) for a in HOLD_AT[k])


# ------------------------------------------------------------------ cover
page("Oven floor platform", f"""
<div class="cover">
  <div class="cover-text">
    <div class="eyebrow">Construction manual · floor only · rev {REV}</div>
    <h1>Oven floor platform</h1>
    <p class="lede">Step-by-step build of the insulated floor for the RDM box oven, run at 180&nbsp;°C. It goes with the {len(SHEETS)}-sheet A3 plan set (rev {REV}), the cutting list and the 3D model. Every mark in this manual (A1, S1, F1 …) is a line on the cutting list, and every quantity is counted from the 3D model of the floor.</p>
    <p class="lede"><b>New in rev {REV}:</b> the whole frame is {ROLLED} rolled and punched from your {GIRTH} × {PT:g} coil and bolted together with {BOLT}. Nothing is welded to a purlin and nothing is fixed to the slab. Page {pg("changes")} lists the changes.</p>
    <h3>The build, bottom to top</h3>
    <table class="stack">
      <tr><td>7</td><td>Floor pans {PAN_T}&nbsp;mm + {w(len(VR))} V rails on base plates and runners</td><td>pans {Z_PAN:g}<br>plates {Z_PLT:g}<br>rails about {Z_V:.0f}</td></tr>
      <tr><td>6</td><td>Rockwool {NLAY} × {SLAB['T']} on the strips + soft roll inside the purlins</td><td>{Z_W0:g} – {Z_W1:g}</td></tr>
      <tr><td>5</td><td>Noggins between the top purlins</td><td>{Z_S:g} – {Z_P:g}</td></tr>
      <tr><td>4</td><td>{SHEET_T:g}&nbsp;mm galv strips between the top purlins</td><td>{Z_C:g} – {Z_ST:g}</td></tr>
      <tr><td>3</td><td>{len(LONG)} top purlins, straight on the cross purlins</td><td>{Z_S:g} – {Z_P:g}</td></tr>
      <tr><td>2</td><td>Crossing cleats: {n('xcf')} fixed at {FIXC}, {n('xcs')} sliding</td><td>{CL['z0']:g} – {CL['z0'] + CL['H']:g}</td></tr>
      <tr><td>1</td><td>Base frame: {NCP} cross purlins and {w(len(BEP))} base edge purlins, on steel packs</td><td>0 – {Z_C:g}</td></tr>
    </table>
    <p class="small">Heights in mm above the underside of the cross purlins, which sit on steel packs on the slab ({SHIM}&nbsp;mm at the highest spot). Concept design, not checked by an engineer: see the hold points on page {pg("open")}.</p>
  </div>
  <div class="cover-img">{img("cover", 1300)}</div>
</div>""")

# ------------------------------------------------------------------ design check
if _CLASH:
    clash_li = f"<li><b>{len(_CLASH)} clash groups are still open</b> in the {sp(len(_DB.parts))}-part model. Don't build from this revision until they are fixed.</li>"
    print("WARNING: clashes", {k: len(v) for k, v in _CLASH.items()})
else:
    clash_li = (f"<li><b>No clashes.</b> The check runs over all {sp(len(_DB.parts))} parts in the 3D model, every bolt, nut, washer, sleeve, screw, weld and pack included, "
                "and checks the oven walls and the outer insulation against the floor top.</li>")
UP = round(Z_PAN - parts.REV_G_PAN)
CHANGES = [
    f"<b>One section for the whole frame.</b> Every purlin is {ROLLED}, rolled from your {GIRTH} × {PT:g} coil and punched on the roll-former: {NCP} cross purlins (A1), {w(n('bep'))} base edge purlins (A14), {w(n('lp'))} rail purlins (A4), {w(n('wp'))} wall purlins (A5), {w(n('ep'))} edge purlins (A16) and the noggins (A6). About {round(_S['coil_m'])} m, {sp(round(_S['coil_m'] * KGM, -1))} kg of coil.",
    f"<b>Bolted, not welded.</b> Every steel joint is an {BOLT} bolt (F1), galv, grade 4.6 or 8.8, with a normal nut, through the punched {HOLE} holes: {fx('F1')} in all, all done up tight. Nothing is welded to a purlin. The only welding is shop work on the rail base plates.",
    f"<b>Nothing is fixed to the slab.</b> The floor stays put by its own weight: friction on its {n('shim')} steel packs. No grout: the packs are the permanent bearing. The engineer checks this (hold point 5).",
    f"<b>Top purlins straight on the cross purlins</b>, with no plate between. A crossing cleat in each corner keeps the purlin in line and holds it down: {n('xcf')} fixed (A2) at {FIXC}, {n('xcs')} sliding (A3) at {SLIDEC}. A sliding cleat has a {CL_SLIDE['slot_w']} slot and a sleeve (F1t), so its bolt is tight and the cleat still slides.",
    f"<b>The edges.</b> A full-height edge bracket (A15) joins each cross purlin to the base edge purlin with {w(n('ecb') // n('ecl'))} bolts. The edge purlins (A16) are turned open side out, sit straight on the base edge purlins and have no holes: {n('eps')} screws (F3c) hold them down.",
    f"<b>Strips, not a full sheet.</b> The {SHEET_T:g} strips (S1) go only in the {w(len(SROWS))} bays between the top purlins, laid after the purlins, with no holes or notches: {n('strip')} strips from {_S['strip_sheets']} sheets.",
    f"<b>The floor is about {UP} higher</b> than on the last drawings: pans at {Z_PAN:g}, rail tops about {Z_V:.0f}. RDM need to know (hold point 2).",
    f"<b>Insulation.</b> Two layers of {SLAB['T']} slab on the strips leave about {Z_P - Z_W1:.0f} of still air under the pans. Layer 1 is notched round each crossing cleat.",
    f"<b>Deeper flashing.</b> The side and rear flashing now run {FLASH['down']:g} down, over the open sides of the edge purlin and the base edge purlin, to {HEM_DOWN:g} below the base frame. A short apron flashing (S10a) covers the base edge purlin in front of the box.",
    "<b>Hold point 1 moved.</b> It now comes before anything is rolled and punched: the punched holes fix the rail and wall lines.",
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
        o.append(f'<rect x="{STOP["x"]}" y="{-y - STOP["L"] / 2}" width="{STOP["leg"]}" height="{STOP["L"]}" fill="#d2452a" stroke="#111" stroke-width="{lw * .8}"/>')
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
    T(STOP["x"] + STOP["leg"] / 2, yt, f"end stops x = {sp(STOP['x'])}", "end", "#d2452a", 'font-weight="700"')
    T(X1, yt - fs * 1.1, f"x = {sp(X1)}", "end", "#555")
    ya = -(RAILY[2] + RAILY[3]) / 2 + 80                      # in the bay between the two +y rail purlins
    x_a, x_b = 3200, 7600
    o.append(f'<line x1="{x_a}" y1="{ya}" x2="{x_b}" y2="{ya}" stroke="#d2452a" stroke-width="{lw * 2.2}"/>'
             f'<path d="M{x_b + 260} {ya} L{x_b} {ya - 110} L{x_b} {ya + 110} Z" fill="#d2452a"/>')
    T((x_a + x_b) / 2, ya - fs * .5, f"grows toward the rear: about {GROW20} at {CN(SLIDE_K[-1])}, {GROW} at the rear end", c="#d2452a", b='font-weight="700"')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb[0]} {vb[1]} {vb[2]} {vb[3]}" style="width:{wmm}mm;height:{hmm:.1f}mm" '
            f'role="img" aria-label="Fixed point and end stops"><title>Fixed point and end stops</title>{"".join(o)}</svg>')


KEY = (f'<p class="key"><span class="dot fx"></span> fixed cleat, round hole ({n("xcf")}) &nbsp; <span class="dot sl"></span> sliding cleat, slot and sleeve ({n("xcs")}) &nbsp; '
       f'<span class="bar"></span> end stop ({n("stop")}) &nbsp; <span class="dash"></span> oven walls</p>')
STAY = [
    f"<b>Weight and friction.</b> Nothing is fixed to the slab. The floor, the oven and the racks press the frame onto its {n('shim')} packs, and friction holds it. Pushes and knocks reach the packs through the fixed point.",
    f"<b>The fixed point: {FIXC}.</b> The {n('xcf')} fixed cleats (round holes, bolts tight) tie the top purlins to the base frame, which stays cold. Both are cold and in front of the door line. The apron front noggin is screwed down to C1 as well.",
    f"<b>Everything behind slides.</b> The top purlins rest on the cross purlins and grow toward the rear when hot: about {GROW20} at {CN(SLIDE_K[-1])}, where the slot gives {TRAVEL}, and {GROW} at the rear end, where {REAR_FREE} is kept clear. {LASTC} has no cleats.",
    f"<b>The end stops</b> are welded across the rear base plates, top {STOP_TOP:.0f}. A rack's knock goes from the stop into the plate, through its bolts into the rail purlin, along it to the fixed cleats, and through the base frame to the packs. The engineer checks at least {STOP_KN} kN per stop at axle height (hold point 5).",
]
page("Design check", f"""
<div class="cols2w">
<div>
<h3>Changed in rev {REV}</h3>
{ol(CHANGES)}
</div>
<div>
<h3>How the floor stays put</h3>
<div class="plan">{fixplan()}</div>
{KEY}
<div class="dcimgs"><figure>{img("p3b", 900)}<figcaption>Fixed crossing at {CN(1)}.</figcaption></figure><figure>{img("dcs", 900)}<figcaption>End stop on a rear base plate.</figcaption></figure></div>
{ul(STAY)}
</div>
</div>""", "What changed, and how it stays put", tag="changes")

page("Design check, continued", f"""
<div class="cols2">
<div>
<h3>Checked and fine</h3>
<ul class="dots">
{clash_li}
<li>Every bolt has at least {MINPAST:g} mm of thread past its nut ({MINNAME[0].lower() + MINNAME[1:]}). Sheets {SH_CONN} and {int(SH_CONN) + 1} list every joint ply by ply.</li>
<li>A sliding cleat gives {TRAVEL} of travel from where its bolt sits at 10 to 25 °C. The top purlins need about {GROW20} at {CN(SLIDE_K[-1])} at 180 °C, measured from the {CN(max(FIXED_CPS))} bolts.</li>
<li>The sleeve is {SLV_PROUD:g} longer than the cleat is thick. The bolt clamps the sleeve on the purlin web; the cleat slides between the web and the {WB} OD washer.</li>
<li>The rear closer and the purlin ends move out about {GROW} when hot: {REAR_FREE} is kept clear behind x = {sp(X1)}.</li>
<li>Two slabs at the top of their tolerance stand {2 * (SLAB['T'] + 3)}, still {Z_P - Z_ST - 2 * (SLAB['T'] + 3):.0f} under the purlin tops: the wool can't lift the pans.</li>
<li>The {WALL["side"][1] - WALL["side"][0]} wall panels stand in a {TRACK["inside"]} track on the {PB} wall purlin flange. The side tracks run {TRK_PAST} past the rear wall, so the side panels stay on them whichever way the oven and the floor move.</li>
</ul>
<h3>Know this</h3>
<ul class="dots">
<li><b>Heat.</b> The top purlins sit straight on the cross purlins, so some heat runs down their webs into the base frame and the slab under it. The slab will run warm under the frame. That is fine for concrete.</li>
<li><b>The oven and the floor move at the rear wall.</b> There they move up to about 10 to 20 relative to each other, either way: the oven ahead while heating (its panels heat first and grow about {OVENGROW}), the floor ahead while cooling. At the front wall they hardly move. That is why only the front wall is screwed down.</li>
<li><b>The purlins slide on the cross purlins.</b> Every bolt is done up tight, the sliding ones on their sleeves. At the first heat-up the sliding bolts move away from the heel end of their slots: up to about {GROW20} at {CN(SLIDE_K[-1])}.</li>
</ul>
</div>
<div>
<h3>Still open: the hold points</h3>
{ul([f"<b>Hold point {k} · {when}:</b> {text}" for k, when, text in HOLDS])}
</div>
</div>""", "Checked, and still open", tag="open")

# ------------------------------------------------------------------ before you start
SURVEY = [
    f"Clean the slab. Mark the <b>door line</b> (x = 0), the oven <b>centreline</b> (y = 0) and the frame outline: {sp(X1 - X0)} long from {-X0} in front of the door line, {sp(2 * EDGE)} wide. Both diagonals should be <b>{sp(DIAG)}</b>, within 5 of each other.",
    f"Mark the <b>{n('shim')} pack spots</b>, {PACK_SIDE} × {PACK_SIDE}, on the cross purlin flange centres, x = {runs(PACK_X)}: at y = {pm(PACK_IN)} under each cross purlin ({PACK_CP}), and at y = ±{sp(PACK_EDGE)} under the base edge purlins, flush with the edge ({PACK_BEP}).",
    f"Take a level at every spot and write it down. Set the frame height so the <b>highest spots get a {SHIM} pack</b>: every pack is then {SHIM} plus how far its spot is below them. Grind down a lone spot more than {GRIND} higher than the rest (diamond cup wheel): the thinnest pack is {PACK_LO}.",
    f"Work out each pack: at most {MAXPL} plates of {PLATES}, thickest on top (any size from {PACK_LO} to {PACK_HI}). Order the plates by thickness, plus {PACK_SPARE} % (hold point 4).",
]
HPROWS = "".join(f"<tr><td><b>{k}</b> {when[0].upper() + when[1:]}</td><td>page {hp_pages(k)}</td></tr>" for k, when, text in HOLDS)
page("Before you start", f"""
<div class="cols3">
<div>
<h3>How positions are given</h3>
<ul class="dots">
<li><b>x</b>: along the oven, from the <b>door line</b> (the outside face of the front wall panel). Positive goes into the oven. The frame runs from x = {sp(X0)} to {sp(X1)}.</li>
<li><b>y</b>: across, from the oven <b>centreline</b>. The platform runs from y = {sp(-EDGE)} to +{sp(EDGE)}.</li>
<li><b>Heights</b>: from the underside of the cross purlins, which sit on steel packs ({SHIM} mm at the highest spot).</li>
<li><b>C1 … C{NCP}</b> are the cross purlins from the front. <b>L1 … L{len(LONG)}</b> are the top purlins from y −: {LNAMES['edge']} edge, {LNAMES['wall']} wall, {LNAMES['rail']} rail purlins.</li>
</ul>
<h3>Tolerances</h3>
<table class="need wrap"><tbody>
<tr><td>Frame level (cross purlin tops)</td><td>±2 over 12 m</td></tr>
<tr><td>Frame square (diagonals)</td><td>within 5 of each other</td></tr>
<tr><td>Each cross purlin back on its mark, one tape from x = {sp(X0)}</td><td>±2</td></tr>
<tr><td>Cleat leg B faces on their string line</td><td>±1, plumb</td></tr>
<tr><td>Top purlin web on its line</td><td>±2 over 12 m</td></tr>
<tr><td>Sliding cleat bolt, at 10 to 25&nbsp;°C</td><td>about {HEEL} from the heel end of its slot</td></tr>
<tr><td>Rockwool top</td><td>never proud of the purlin tops</td></tr>
<tr><td>Rail straightness</td><td>±1 in any 3 m</td></tr>
<tr><td>Rail gauge (pair)</td><td>{sp(VR[1] - VR[0])} ±2</td></tr>
<tr><td>Rail level across a pair</td><td>±1</td></tr>
<tr><td>Base plate sleeve in its slot, at 10 to 25&nbsp;°C</td><td>±1 of centre</td></tr>
</tbody></table>
</div>
<div>
<h3>Tools</h3>
<ul class="dots">
<li>Laser level or dumpy, 30 m tape, chalk line, string lines, straightedge, square</li>
<li>Your roll-former and punch, for every {ROLLED} part</li>
<li>Angle grinder with a diamond cup wheel (slab high spots), cutting and flap discs; cut-off saw for the angle</li>
<li>Drill press or mag drill for the {HOLE} holes in the cleats and brackets; for the {CL_SLIDE['slot_w']} slots, drill {CL_SLIDE['slot_w']} at both ends and cut out between</li>
<li>M16 spanners and sockets ({AF} AF) and a ratchet; a ring spanner to hold the nuts inside the C</li>
<li>Right-angle drill or stubby driver for the edge purlin screws, driven from outside</li>
<li>Impact driver for the self-drillers, with a short nutsetter</li>
<li>For the rivnuts: {FIX_HOLE} transfer punch, two centring slugs (shop made), G-clamps and an M10 steel rivnut tool</li>
<li>M10 sockets and a torque wrench (base plate bolts)</li>
<li>Welder, for the shop work on the base plates only: runners, rails and end stops</li>
<li>Long insulation knife and a rasp board; sealant gun</li>
</ul>
<h3>Safety</h3>
<ul class="dots">
<li><b>Welding or grinding galvanised steel</b> gives off zinc fume. Grind the coating back first, weld with extraction, and touch up afterwards with zinc-rich paint.</li>
<li><b>Never weld to a purlin</b>, a cleat or a bolt.</li>
<li><b>Rockwool</b>: gloves, P2 mask, long sleeves and eye protection when cutting.</li>
<li><b>{SHEET_T:g} strips</b>: don't stand on them between the cross purlins. Walk on the purlin lines or lay boards.</li>
<li><b>Cut, coped and punched edges</b> are sharp. Deburr them.</li>
</ul>
</div>
<div>
<h3>Slab survey, before anything else</h3>
{ol(SURVEY)}
<h3>Hold points</h3>
<table class="need wrap"><tbody>{HPROWS}</tbody></table>
<p class="small">Each one is printed in full on the page given, and all {w(len(HOLDS))} on page {pg("open")}.</p>
<h3>Lifting</h3>
<ul class="dots">
<li>The {ROLLED} weighs about {KGM:.2f} kg/m: a {sp(X1 - X0)} purlin about {round(KGM * (X1 - X0) / 1000)} kg (three people, carried on edge so it doesn't twist), a cross purlin about {round(KGM * 2 * CP_HALF / 1000)} kg.</li>
</ul>
</div>
</div>""", "Read this first", tag="start")

ORDER = "".join(f"<tr><td>{html.escape(re.sub(r'\bm2\b', 'm²', xx(a.strip())))}</td><td>{q}</td></tr>" for a, q in _S["ORDER"])
FIXT = "".join(f"<tr><td>{m}</td><td>{html.escape(FIXD[m])}</td><td>{q}</td></tr>" for m, d, q, where in _S["FIX"])
page("Before you start: what to order", f"""
<div class="cols3o">
<div>
<h3>Stock to order</h3>
<table class="need wrap small"><thead><tr><th>Stock</th><th>Qty</th></tr></thead><tbody>{ORDER}</tbody></table>
</div>
<div>
<h3>Fixings</h3>
<table class="need wrap small"><thead><tr><th>Mark</th><th>Fixing</th><th>Qty</th></tr></thead><tbody>{FIXT}</tbody></table>
</div>
<div>
{"".join(hold_box(k) for k in sorted(HOLD_AT) if "order" in HOLD_AT[k])}
<h3>From the model</h3>
<ul class="dots">
<li>Every quantity here is counted from the 3D model. The cutting list (sheet {SH_CUT}) gives every piece of steel with its length and holes; sheet {SH_STOCK} gives the strips, pans, flashing, insulation and fixings.</li>
<li>Coil: {round(_S['coil_m'])} m of {ROLLED} covers the {COIL_USE}.</li>
<li>Strips: {_S['strip_sheets']} sheets of {STRIP_SHEET[0]} × {sp(STRIP_SHEET[1])} give all {n('strip')} strips. Pans: {PAN_NEST}.</li>
<li>Pack plates are ordered from your slab survey (page {pg("start")}), not from this list.</li>
</ul>
</div>
</div>""", "Materials", tag="order")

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
            out += f'<figure class="draw" style="height:{h:.1f}mm">{dwg(it[0], 118, h - 9)}<figcaption>{it[1]}</figcaption></figure>'
            continue
        cap = CAPTION.get(it, "")
        with Image.open(os.path.join(STAGE, it + ".png")) as im:
            a = im.width / im.height
        hi = h - capt_h(cap)
        w = min(120, hi * a)
        out += (f'<figure style="height:{min(hi, w / a + .5) + capt_h(cap):.1f}mm"><div style="width:{w:.1f}mm">{img(it, 1200)}</div>'
                + (f"<figcaption>{cap}</figcaption>" if cap else "") + "</figure>")
    return f'<div class="imgs">{out}<p class="tint">Parts added in this phase are tinted red.</p></div>'


def phase(n_, images, needs, steps, chk, warn=None, sheets="", split=None, images2=None, more=""):
    """One phase: pictures on the left; its hold points, what you need and the steps on the right.
    `needs` rows are (type keys, mark, item, qty). With `split`, the phase runs onto a second page from step split + 1:
    the rest of the steps, the checks, the watch-outs and `more` go there, beside `images2`, or in two columns."""
    title = parts.PHASES[n_ - 1]
    PH.append((n_, title, len(pages) + 1))
    PAGE_OF[f"ph{n_}"] = len(pages) + 1
    have = {k for keys, m, t, q in needs for k in keys}
    miss = [T["key"] for T in _DB.types if T["ph"] == n_ and T["mk"] and T["key"] not in have]
    if miss:
        print(f"WARNING: phase {n_} needs list leaves out", miss)
    kick = f"{LAYER[n_]} · plan sheets {sheets}"
    rows = [(m, nb(t), q) for keys, m, t, q in needs]
    steps, chk, warn, more = [nb(x) for x in steps], [nb(x) for x in chk], [nb(x) for x in warn or []], nb(more)
    hp = "".join(nb(hold_box(k)) for k in sorted(HOLD_AT) if n_ in HOLD_AT[k])
    first = steps if split is None else steps[:split]
    right = hp + f'<h3>You need</h3>{need(rows)}<h3>Steps</h3>{ol(first)}'
    tail = checks(chk) + (watch(warn) if warn else "") + more
    if split is None:
        right += tail
    page(f"Phase {n_} · {title}", f'<div class="phase"><div class="left">{figs(images)}</div><div class="right">{right}</div></div>', kick, text=False)
    if split is None:
        return
    rest = f'<h3>Steps, continued</h3>{ol(steps[split:], split + 1)}'
    if images2:
        body = f'<div class="phase"><div class="left">{figs(images2)}</div><div class="right">{rest}{tail}</div></div>'
    else:
        body = f'<div class="cols2"><div>{rest}</div><div>{tail}</div></div>'
    page(f"Phase {n_} · {title}, continued", body, kick, text=False)


def washers(keys):
    """34 OD and 50 OD washers on the bolts of these types, counted from the model."""
    c = Counter(round(cy[4]) for p in _DB.parts if key(p) in keys for cy in p["c"] if cy[7] == "wash")
    return c.get(M16["w_r"], 0), c.get(M16["hw_r"], 0)


# the rivnuts go in with the rail purlins, before the soft roll
RIV_NEED = [((), "F5", "M10 steel rivnut, knurled, open end (all base plates)", n("rn", "rns", "rnc"))]
RIV_STEPS = [
       f"<b>Rivnuts, now, before the soft roll goes in.</b> Finish the base plates first (runner, rail and end stop welded: phase 7 and 8 shop work), so the template is the finished plate. Sit each plate on its runner, runner over the web, with {RUNNER['t']} packers (runner offcuts) under its outer edge at both ends and the middle, and clamp it level to the purlin.",
       f"Mark each round hole with a {FIX_HOLE} transfer punch, and each slot through a centring slug that fills it. Lift the plate off, pilot, drill {FIX_HOLE} and set the M10 steel rivnuts in the purlin's top flange: {n('rn', 'rns', 'rnc')} in all."]
RIV_CHK = ["Rivnuts marked from the finished plates, clamped level; every rivnut set square and tight."]
RIV_WARN = ["Weld nothing more onto a base plate once it has marked its rivnuts: welding can sweep the hole line."]

# phase 1
_w1 = washers({"ecb"})[0]
phase(1, ["p1", "p1b"],
      [(("cp",), "A1", f"Cross purlin, {ROLLED}, {sp(cut('A1'))}, punched", n("cp")),
       (("bep",), "A14", f"Base edge purlin, {ROLLED}, {sp(cut('A14'))}, punched", n("bep")),
       (("ecl",), "A15", f"Edge bracket, {sec('A15')}, {EB['L']:g} long", n("ecl")),
       (("ecb",), "F1", f"{BOLT} bolt, galv, normal nut", n("ecb")), ((), "F1a", f"Washer {WA} OD × {WT}", _w1),
       (("shim",), "F7", f"Steel pack {PACK_SIDE} × {PACK_SIDE} (plates {PLATES})", n("shim"))],
      [f"<b>Shop: roll and punch</b> (only after hold points 1 and 5). Roll the {NCP} cross purlins to <b>{sp(cut('A1'))}</b> and the {w(n('bep'))} base edge purlins to <b>{sp(cut('A14'))}</b>. Punch every hole pair {HOLE} round, {HOLE_IN} in from the top and the bottom of the web ({HOLE_CC} apart). Cross purlins, all {NCP} the same and the same from either end: {', '.join(sp(v) for v in CP_HOLES)}. Base edge purlins, from the front end: {runs(BEP_HOLES)}.",
       f"<b>Shop: edge brackets.</b> Cut {n('ecl')} from {sec('A15')}, {EB['L']:g} long. Drill each leg {HOLE}, {EB['g']} from the heel, {EB_UP[0]:g} and {EB_UP[1]:g} up from the bottom end.",
       f"Set out from your slab survey (page {pg('start')}): door line, centreline and frame outline. Mark the <b>backs</b> of the cross purlin webs, all with one tape from x = {sp(X0)}: x = {runs(CPX[:-1])} for {CN(0)} to {CN(NCP - 2)}, and {sp(CPX[-1])} for {LASTC}.",
       f"<b>Packs.</b> Build each one on its spot to your survey: at most {MAXPL} plates, thickest on top. Under the cross purlins at y = {pm(PACK_IN)}, on the flange centre line; under the base edge purlins at every cross purlin, flush with the platform edge.",
       f"Lay the <b>base edge purlins</b> on their packs, open side out, web backs at y = ±{sp(BEP_W)}, flange tips on the platform edge, x = {sp(X0)} to {sp(X1)}.",
       f"Set each <b>cross purlin</b> between them on its packs, back on its mark, punched holes level with the base edge purlin's. {CN(0)} to {CN(NCP - 2)} open toward the door. {LASTC} is turned round, its flanges flush with the rear end. Each end stops {BEP_W - CP_HALF} short of the base edge purlin web.",
       f"<b>Edge brackets</b>, one at each end of every cross purlin, in the corner behind its web ({LASTC}: in front), heel in the corner, {EB['z0']} clear top and bottom. {w(n('ecb') // n('ecl')).capitalize()} {BOLT} through the punched holes, a {WA} OD washer under every head and nut. At the cross purlin the nut goes inside the C; at the base edge purlin, on its open side, outside the platform. All tight.",
       f"Level the frame on the packs and re-check it square. Nothing is fixed to the slab: the floor stays put by its weight on the packs."],
      [f"All {n('shim')} packs on their spots, {MAXPL} plates or fewer, thickest on top. Levels written down.",
       "Cross purlin tops level ±2 over the full 12 m, and level across.",
       f"{sp(2 * EDGE)} out to out at both ends and the middle ±3; diagonals within 5.",
       f"Each cross purlin back within ±2 of its mark, measured from x = {sp(X0)} with one tape. {LASTC} flush with the rear end.",
       f"All {n('ecb')} bracket bolts tight, a washer under every head and nut."],
      [f"No grout: the steel packs are the permanent bearing. Nothing is drilled into the slab.",
       f"Punch nothing before hold points 1 and 5: the punched holes fix the rail and wall purlin lines for good.",
       f"Never force a cross purlin in: it is {BEP_W - CP_HALF} short of the base edge purlin web at each end."],
      sheets=shs("frame", "fab"), split=3, images2=["p1c", ("frame", f"Base frame: sheet {SHEET_OF['frame']}.")])

# phase 2
_w2 = washers({"cb"})[0]
phase(2, ["p2", "p2b"],
      [(("xcf",), "A2", f"Fixed crossing cleat, {sec('A2')}, {CL['H']} long", n("xcf")),
       (("xcs",), "A3", f"Sliding crossing cleat, {sec('A3')}, {CL['H']} long", n("xcs")),
       (("cb",), "F1", f"{BOLT} bolt, galv, normal nut (leg A)", n("cb")), ((), "F1a", f"Washer {WA} OD × {WT}", _w2)],
      [f"<b>Shop: cleats</b> (sheet {SHEET_OF['fab']}). Cut them {CL['H']} long: {n('xcf')} fixed (A2) from {sec('A2')}, {n('xcs')} sliding (A3) from {sec('A3')}. On every cleat, cut <b>leg A</b> (a {CL['a']} leg) away above {LEG_A_TOP:g} and drill it {HOLE}, {CL['g']} from the heel, {LEG_A_UP:g} up.",
       f"<b>Leg B</b>: on A2 a round {HOLE} hole, {CL['g']} from the heel, <b>{LEG_B_UP:g} up</b>. On A3 (the {CL_SLIDE['b']} leg) a <b>{CL_SLIDE['slot_w']} slot</b> along the leg, {LEG_B_UP:g} up, its centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel. Deburr every hole and slot.",
       f"<b>Where they go:</b> fixed cleats on {CN(0)} under {FIX_UNDER[0][0]} to {FIX_UNDER[0][-1]} and on {CN(1)} under {FIX_UNDER[1][0]} to {FIX_UNDER[1][-1]}; sliding cleats on {SLIDEC} under {LN(ROLE['wall'][0])} to {LN(ROLE['wall'][-1])}. None on {LASTC} and none under the edge purlins.",
       f"Each cleat goes on the <b>back of the cross purlin web</b>: leg A flat on the web, bolted through the upper punched hole ({Z_HA:g} up), at y = {pm(sorted({abs(y) for y in CPY})[:-1])}. Leg B stands up beside the top purlin's web line, on the side away from that purlin's flanges.",
       f"Bolt {BOLT}: head on the cleat, nut inside the C (reach in from the bay in front), a {WA} OD washer under each. Set leg B plumb with a square off the cross purlin's top flange and its face on a string line down the top purlin's web line (y = {', '.join(sp(y) for y in RAILY)} and ±{sp(WALLY)}). Then do it up tight."],
      [f"{n('xcf')} fixed cleats at {FIXC}, {n('xcs')} sliding at {SLIDEC}; none at {LASTC}.",
       "Every leg A cut below the cross purlin top: the strips pass over it later.",
       "Leg B faces on their string lines ±1, plumb, slots running along the floor.",
       f"All {n('cb')} bolts tight, a washer under every head and nut."],
      [f"Round holes only at {FIXC}: they are the fixed point. A slotted cleat there, or a round one further back, stops the purlins growing.",
       f"Drill or punch nothing in the purlins on site. Every hole they need is punched."],
      sheets=shs("fab", "conn"), split=3, images2=[("fab", f"Cleats and brackets: sheet {SHEET_OF['fab']}.")])

# phase 3
_w3a, _w3b = washers({"pb", "pbw"})
phase(3, ["p3", "p3b"],
      [(("lp",), "A4", f"Rail purlin, {ROLLED}, {sp(cut('A4'))}, punched", n("lp")),
       (("wp",), "A5", f"Wall purlin, {ROLLED}, {sp(cut('A5'))}, punched", n("wp")),
       (("ep",), "A16", f"Edge purlin, {ROLLED}, {sp(cut('A16'))}, no holes", n("ep")),
       (("pb", "pbw"), "F1", f"{BOLT} bolt, galv, normal nut (leg B)", n("pb", "pbw")),
       ((), "F1a", f"Washer {WA} OD × {WT}", _w3a), ((), "F1w", f"Washer {WB} OD × {WT}, sliding bolts", _w3b),
       (("slv", "cslot"), "F1t", f"Sleeve {SLV}", n("slv")),
       (("eps",), "F3c", FIXD["F3c"].replace(" self-drilling screw", ""), n("eps")),
      ] + (RIV_NEED if RIVNUT_PH == 3 else []),
      [f"<b>Shop: roll and punch the top purlins.</b> {w(n('lp')).capitalize()} rail purlins (A4), {sp(cut('A4'))}, holes from the front end: {runs(RAIL_HOLES)}. {w(n('wp')).capitalize()} wall purlins (A5), {sp(cut('A5'))}: {runs(WALL_HOLES)}. {w(n('ep')).capitalize()} edge purlins (A16), {sp(cut('A16'))}, no holes. Cut {n('slv')} sleeves (F1t), {SLV}, ends square and deburred.",
       f"Lay the <b>rail purlins</b> ({LNAMES['rail']}) straight on the cross purlins, web backs on the rail lines, y = {', '.join(sp(y) for y in RAILY)}, hard against leg B of every cleat. {LN(ROLE['rail'][0])} and {LN(ROLE['rail'][1])} open to −y, {LN(ROLE['rail'][2])} and {LN(ROLE['rail'][3])} to +y. They run x = {sp(X0)} to {sp(X1)}.",
       f"Lay the <b>wall purlins</b> ({LNAMES['wall']}) the same way, web backs at y = ±{sp(WALLY)}, open toward the middle, x = {sp(XT)} to {sp(X1)}. Their first crossing is {CN(1)}.",
       f"<b>At {FIXC}, the fixed point:</b> {BOLT} through leg B and the purlin's lower punched hole, a {WA} OD washer under the head and the nut, done up tight.",
       f"<b>At {SLIDEC}, the sliding cleats:</b> a {WB} OD washer under the head, on the cleat side; the sleeve through the slot, standing on the purlin web; a {WA} OD washer and the nut inside the C. Tight: the sleeve takes the clamp, so the cleat still slides. At 10 to 25 °C each bolt sits about {HEEL} from the heel end of its slot.",
       f"<b>Edge purlins</b> ({LNAMES['edge']}): turned open side out, flange tips flush with the platform edge, straight on the base edge purlin, web over web, x = {sp(XT)} to {sp(X1)}. Screw the bottom flange down to the base edge purlin's top flange: F3c at y = ±{sp(EPS_Y)}, every {EPS_STEP} from x = {sp(parts.EPS_X[0])} to {sp(parts.EPS_X[-1])} ({len(parts.EPS_X)} a side), driven from outside through the open side."] + (RIV_STEPS if RIVNUT_PH == 3 else []),
      [f"Webs on their lines ±2 over 12 m; rail pairs {sp(VR[1] - VR[0])} apart ±2.", "Every top purlin down on every cross purlin; tops level ±2.",
       f"{FIXC} bolts tight. Every sliding bolt tight on its sleeve, about {HEEL} from the heel end of its slot, never at the far end.",
       f"All {n('eps')} edge purlin screws in; edge purlin flange tips flush with the platform edge.",
      ] + (RIV_CHK if RIVNUT_PH == 3 else []),
      [f"Never leave out a sleeve or swap the {WB} OD washer for a small one. Without them the bolt clamps the cleat and the purlin can't grow: about {GROW} at the rear end at 180 °C.",
       "Weld nothing to the purlins."] + (RIV_WARN if RIVNUT_PH == 3 else []),
      sheets=shs("purlins", "fab", "conn"), split=4, images2=["p3c", "p3d"])

# phase 4
phase(4, ["p4", "p4b", "p4c"],
      [(("strip",), "S1", f"{SHEET_T:g} galv strip, cut from {STRIP_SHEET[0]} × {sp(STRIP_SHEET[1])} sheets ({_S['strip_sheets']})", n("strip")),
       (("ss",), "F3b", FIXD["F3b"].replace(" self-drilling screw", ""), n("ss"))] + (RIV_NEED if RIVNUT_PH == 4 else []),
      [f"Cut the strips: {STRIP_CUTS}. No holes and no notches. The bays, from y −, are {' / '.join(str(v) for v in STRIP_W)} wide.",
       f"Lay them in the {w(len(SROWS))} bays between the top purlins, on the cross purlins, {STRIP_GAP} clear of the purlin lips and of each cleat's leg B. They run from x = {sp(STRIP_X0)} (on the {CN(1)} flange, {STRIP_GAP} clear of the front closer's lips) to {sp(X1)}. End joints on the middle of the {', '.join(JOINT_C[:-1])} and {JOINT_C[-1]} flanges, x = {', '.join(sp(j) for j in JOINTS)}: the short strips go at the front.",
       f"Screw each strip down to every cross purlin flange with F3b, on the flange centre line: no more than {SS_MAX} apart across, {SS_IN} in from the strip edges, one in the middle of each {NARROW} strip. A row {JOFF} each side of every end joint; at the front, one row at x = {sp(SS_X0)}. That is {SS_ROW} a cross purlin, {SS_JOINT} at a joint.",
       f"Leave no screw on {LASTC} (the rear closer sits on the strips there) or where a noggin will sit (x = {sp(_NG('under front wall')[0])} and {sp(_NG('under rear wall')[0])}): those noggins press the strip down {SHEET_T:g} between the cross purlins."] + (RIV_STEPS if RIVNUT_PH == 4 else []),
      ["Every strip flat on every cross purlin, clear of the lips and leg B.", f"End joints on the {', '.join(JOINT_C)} flange centres, a screw row each side.",
       f"Screws seated, none stripped, all heads low (wafer): {n('ss')} in all."] + (RIV_CHK if RIVNUT_PH == 4 else []),
      ["The strips dent if you stand on them between cross purlins. Walk on the purlin lines or lay boards."] + (RIV_WARN if RIVNUT_PH == 4 else []),
      sheets=shs("sheet"))

# phase 5
phase(5, ["p5", "p5b"],
      [(("nog",), "A6", f"Noggin, {ROLLED}, no holes, cut on site", n("nog")),
       (("ncl",), "A7", f"Noggin cleat, {sec('A7')}, {NOG_CLEAT['L']} long", n("ncl")),
       (("stf",), "A12", f"Door-post stiffener, {sec('A12')}, about {cut('A12')}", n("stf")),
       (("ns",), "F3c", FIXD["F3c"].replace(" self-drilling screw", "") + " (cleats, stiffeners)", n("ns")),
       (("ns3",), "F3e", FIXD["F3e"].replace(" self-drilling screw", "") + " (back to back)", n("ns3")),
       (("nso",), "F3a", FIXD["F3a"].replace(" self-drilling screw", "") + ", from outside", n("nso")),
       (("nps",), "F3a", f"The same: apron front noggin to {CN(0)}", n("nps"))],
      [f"<b>Noggins:</b> measure web to web for each one and cut it {NOG_SHORT} short ({NOGL}). Rows: x = {sp(_NG('apron front')[0])} and {sp(_NG('apron middle')[0])} (apron, between the rail purlins only), {sp(_NG('front closer')[0])} (front closer, edge to edge), {sp(_NG('under front wall')[0])} (under the front wall), {sp(_NG('under rear wall')[0])} (under the rear wall), {sp(_NG('rear closer')[0])} (rear closer, edge to edge). Cope each end that meets the open side of a purlin: flanges back {COPE['back']}, web trimmed to {COPE['web']} (sheet {SHEET_OF['fab']}).",
       f"<b>Door-post stiffeners</b>, on the bench, before the x = {sp(X_NF)} noggins go in: cut {n('stf')} from {sec('A12')} to the measured clear height between the noggin flanges (about {cut('A12')}){', heel sniped ' + SNIPE + ' at both ends' if SNIPE else ''}. Slide {len(STIFF['y'])} into each x = {sp(X_NF)} noggin from its coped end, at |y| {', '.join(sp(y) for y in STIFF['y'])}. Tap them tight between the flanges and fix each with {STF_SCR} F3c.",
       f"<b>Cleats</b>: one at each end of every noggin (none at the edge purlins on the rear closer). One screw line per leg, {NOG_CLEAT['gauge']} from the heel: noggin leg at {NOG_CLEAT['zn'][0]} and {NOG_CLEAT['zn'][1]} up the cleat, purlin leg at {NOG_CLEAT['zp'][0]} and {NOG_CLEAT['zp'][1]}, so crossing screws never meet. Noggin tops flush with the purlins; the rear closer sits on the strips, {SHEET_T:g} higher.",
       f"<b>Row order:</b> fit and screw the x = {sp(XT)} row completely before the x = {sp(X_NF)} row. Its noggin-leg screws in the rail bays face the door with only {NOG_ROOM} to the x = {sp(X_NF)} web.",
       f"<b>Back to back:</b> where a purlin web has a noggin on each face in the same row ({BTB} places), clamp both cleats flat to the web and drive {BTB_SCR} F3e through cleat, web and cleat, from one side only: from the wider bay (at {LN(ROLE['wall'][0])} and {LN(ROLE['wall'][-1])}, the {L23} side).",
       f"<b>Outside faces</b>: the apron front (x = {sp(X0)}), the front closer beside the apron (|y| over {sp(VR[-1])}) and the rear closer. Mark each cleat on the outside face and drive F3a wafer screws from outside, through the web into the cleat, so no points stick out and the flashing lies flat.",
       f"<b>Apron front noggin</b> (x = {sp(X0)}): {n('nps')} F3a through its bottom flange into the {CN(0)} top flange, at x = {sp(NPS_X)}. This is the only noggin row screwed down.",
       f"<b>Rear closer</b> (x = {sp(X1)}): don't screw it to {LASTC} or the strips. It rides on the strips and moves with the purlins. Keep {REAR_FREE} clear behind it."],
      [f"All {n('nog')} noggins in, tops flush ±1 (the rear closer {SHEET_T:g} higher).", f"{n('stf')} stiffeners tight in the x = {sp(X_NF)} noggins.",
       f"Every cleat screwed, {n('ns') + n('ns3') + n('nso') + n('nps')} screws in all; back-to-back screws from one side only.",
       f"Rear closer free: no screw into {LASTC} or the strips, no cleat at the edge purlins, {REAR_FREE} clear behind it."],
      ["Back-to-back cleats: screws from one side only. Screws from both sides meet in the web.",
       f"F3c needs a #5 point (hold point 4): it drills the {_CONN['nog-cope']['grip']:g} stack of cleat and web.",
       f"Never screw the rear closer down or cleat it to the edge purlins. It moves out up to about {GROW} when hot."],
      sheets=shs("purlins", "fab", "conn"), split=3, images2=["p5c", ("purlins", f"Top purlins and noggins: sheet {SHEET_OF['purlins']}.")])

# phase 6
phase(6, ["p6", "p6b", ("section", f"Section: sheet {SHEET_OF['section']}.")],
      [(("soft",), "N2", INS_D["N2"], ins("N2")),
       (("wool1", "wool2"), "N1", INS_D["N1"] + ", tolerance −1/+3", ins("N1"))],
      [f"<b>On delivery</b>, stack two slabs under a flat board and measure them. Ordered to −1/+3 per slab (EN 13162 T5) or tighter, a pair measures {2 * (SLAB['T'] - 1)} to {2 * (SLAB['T'] + 3)}: send back anything outside that.",
       f"<b>Soft roll first.</b> Cut it {PD} wide, fold it double and push it inside every top purlin and noggin, past the lips, along the full length. Cut round the nuts of the cleat bolts and the door-post stiffeners. Only inside the insulated box (x = {sp(XT)} to {sp(X1)}), not on the apron.",
       f"<b>Slab, layer 1</b>, on the strips. Cut it square to fit between purlins: tight to the web on the closed side, tight to the lips on the open side. Notch it round each crossing cleat: leg B and its bolt stand about {LEG_B_PROUD} above the strips.",
       f"<b>Slab, layer 2.</b> Same again. {TNOTE['wool2'].split('. ')[0]}. Fill the {NARROW} bays between the wall and edge purlins too: the outer wall insulation stands on them.",
       f"<b>Check the top.</b> Two layers finish about {Z_P - Z_W1:.0f} under the purlin tops: still air under the pans. Lay a straightedge across each pair of purlins and shave anything proud. Leave the apron (x = {sp(X0)} to {sp(XT)}) empty."],
      ["No gaps or voids visible; every cleat notched round.", "Nothing proud of the purlin tops.", "Purlin and noggin insides fully packed."],
      ["A proud slab lifts the pans and jams them under the base plates.",
       "Keep the rockwool dry. Cover it if the building is open to weather."],
      sheets=shs("section"))

# phase 7
phase(7, ["p7", "p7b"],
      [(("bp",), "A8a/b", f"Base plate, {sec('A8a')}, hot ({sp(cut('A8a'))} + {sp(cut('A8b'))})", n("bp")),
       (("run",), "A13a/b", f"Runner, {sec('A13a')} ({sp(cut('A13a'))} + {sp(cut('A13b'))})", n("run")),
       (("vr",), "A9a/b", f"V rail, {sec('A9a')} ({sp(cut('A9a'))} + {sp(cut('A9b'))})", n("vr")),
       (("stop",), "A10", f"End stop, {sec('A10')}, {STOP['L']} long", n("stop")),
       (("rn", "rns", "pslot"), "F5", F5_KIT, n("rn", "rns")),
       ((), "F5s", f"Sleeve {SLEEVE['od']} OD × {SLEEVE['id']} ID × {SLEEVE['L']:g} long (slots)", fx("F5s")),
       (("pan",), "S3–S8", f"{PAN_T} mm galv floor pans", n("pan")), (("pann",), "S5a", "The same, notched at the front wall", n("pann"))],
      [f"<b>Shop, plates</b>, all finished before the rivnuts are set in phase {RIVNUT_PH} (they are the templates): drill the bolt holes {BASE_BOLT_Y} off the rail line on the purlin-flange side, 50 from each plate end (on A8b the last one at x = {sp(HOT_B[-1])}, {STOP['x'] - HOT_B[-1]:g} in front of the end stop face), no more than 500 apart. On a hot plate the middle hole is round {FIX_HOLE} (the plate's fixed point) and the rest are {HOT_SLOT[1]} × {HOT_SLOT[0]} slots along the rail: A8a {len(HOT_A)} bolts, fixed one at x = {sp(HOT_A[len(HOT_A) // 2])}; A8b {len(HOT_B)}, fixed at {sp(HOT_B[len(HOT_B) // 2])}. Make the two centring slugs.",
       f"<b>Shop, runner then rail:</b> weld the {RUNNER['w']} × {RUNNER['t']} runner under each plate, from the rail line {RUNNER['w']} toward the purlin flange, stopping {RUNNER['end']} short of each end: {TNOTE['rweld'][0].lower() + TNOTE['rweld'][1:]} Check the plate is straight. Then weld the rail on, apex up, centred: {TNOTE['weld']} The square-cut angle stands on its inner toe corners, so the apex is about {APEX:.1f} above the plate: <b>rail top about {Z_V:.0f}</b>. Measure the first rail.",
       f"<b>Shop, end stops:</b> weld one across each rear plate, face at x = {sp(STOP['x'])}: a {STOP_FILLET} fillet across the front heel ({STOP['L']}) and along both sides of the foot (2 × {STOP['leg']}). Its top ({STOP_TOP:.0f}) must be at least {STOP_CLEAR} above the wheel axle (rail top + the wheel's groove-root radius), so it suits a groove-root radius up to about {RROOT:.0f}. For bigger wheels use {STOP_BIGLEG} × {STOP['leg']} × {STOP['t']}, {STOP_BIGLEG} leg up (top {STOP_BIG:.0f}), and check the rack frame clears it.",
       f"<b>Pans</b>: lay them loose in the {w(len(PANS))} runs, x = {sp(PANX0)} to {sp(PANX1)}, in pieces {', '.join(f'{sp(a)} → {sp(b)}' for a, b in PAN_X)} ({w(len(PAN_X) - 1)} of {sp(PAN_X[0][1] - PAN_X[0][0])} and a {sp(PAN_X[-1][1] - PAN_X[-1][0])} rear piece), lapped {PAN_LAP}, door-end piece on top. Lay each run's front piece to a string line at x = {sp(PANX0)}, {ON_FLANGE:g} onto the front closer's top flange. Widths: S3/S4 {PAN_W['inner']}, S7/S8 {PAN_W['mid']}, and on the outer runs (S5, S5a, S6) {PAN_W['outer']} + {PAN_UP} upstand at the wall.",
       f"On the outer runs, notch the rear corner of each S5 and S5a {PAN_LAP} along by {PAN_LAP_TRIM} in from the upstand face, through upstand, bend and flat ({PAN_LAP} × {LAP_NOTCH} on the flat blank, before folding). Its flat then lies inside the upstand of the piece below.",
       f"The first outer pieces are the notched S5a, one left and one right: no pan at x &lt; {PAN_NOTCH['x']} beyond |y| {sp(PAN_NOTCH['y'])}, so the front wall stands on the noggin. On the flat blank (about {BLANK:.0f} wide) the notch is {S5A_ALONG:g} along by {S5A_ACROSS} across from the upstand edge, R10 inside corner, cut before folding. The upstand then starts at x = {PAN_NOTCH['x']} and the {TONGUE:g} tongue runs out through the door opening.",
       f"Put a {SPACER_OD} OD × {SPACER} spacer on every rivnut. Check each sits flat on its rivnut head and every pan edge is at least 2 clear of it. Then set each rail on its purlin, runner over the web, door end at x = {HOT0}, with a {HOT_SPLICE[1] - HOT_SPLICE[0]} gap at x = {sp(HOT_SPLICE[0])} (set it with a {HOT_SPLICE[1] - HOT_SPLICE[0]} packer). The pan edges tuck under the plates beside the runner: {TUCK:g} on the web side, {TUCK_B:g} on the bolt side.",
       "<b>Bolt down</b> at every rivnut: in a slot, the sleeve stands on the spacer; 30 OD washer; M10 × 40 bolt with high-temperature threadlocker (hold point 4), about 25 Nm. The sleeve lets the bolt clamp tight while the plate slides under the washer.",
       "At bolting (10 to 25 °C), centre each hot plate on its fixed bolt: every sleeve within ±1 of its slot centre.",
       f"Line up and level the rail apexes across the {HOT_SPLICE[1] - HOT_SPLICE[0]} gap and break the rail-head edges 2&nbsp;×&nbsp;45°. String-line and level every rail."],
      ["Each pan edge slides by hand under the plates. No bolt goes through a pan.",
       "Every spacer flat on its rivnut head; every pan edge at least 2 clear of it.",
       "A sleeve in every slot, within ±1 of its centre; the fixed bolt in the round hole, middle of the plate.",
       f"Rails straight ±1 in any 3 m; gauge {sp(VR[1] - VR[0])} ±2; level across each pair ±1. First rail top measured (about {Z_V:.0f}) and the figure sent to RDM.",
       f"{HOT_SPLICE[1] - HOT_SPLICE[0]} gap at x = {sp(HOT_SPLICE[0])} in plate and rail; apexes level across it."],
      [f"Don't screw or seal the pans down, and nothing between the pans and the walls. They must be free to grow, about {PANGROW} over the full length when hot.",
       f"Rivnut head and spacer stand {RIVNUT_HEAD + SPACER:g}, {RUNNER['t'] - RIVNUT_HEAD - SPACER:g} under the {RUNNER['t']} runner, so the runner always bears. If a plate rocks, look for a spacer not flat on its rivnut head or a pan edge under a spacer.",
       "No silicone anywhere inside the oven, not even a pad on the end stops: it craters powder coat."],
      sheets=shs("pans", "vrail", "fab"), split=5, images2=["p7c", ("vrail", f"Rail detail: sheet {SHEET_OF['vrail']}.")])

# phase 8
phase(8, ["p8", "p8b"],
      [(("bpc", "runc", "vrc"), "A8c/A9c/A13c", f"Cold rail assembly, {cut('A8c')}", n("vrc")),
       (("rnc",), "F5", f"M10 × 40 bolt 8.8, 30 OD washer, 24 OD × {SPACER} spacer (apron)", n("rnc")),
       (("chq",), "S9", SHD["S9"] + " infill", n("chq")), (("cs",), "F3a", FIXD["F3a"].replace(" self-drilling screw", "") + ", chequer plate", n("cs"))],
      [f"<b>Shop, with the hot plates</b> (before the rivnuts go in, phase {RIVNUT_PH}): make the cold rail assemblies like the hot ones (runner first, then the rail), with a round {FIX_HOLE} hole at x = {', '.join(sp(x) for x in COLD[:-1])} and {sp(COLD[-1])}. They are the templates for the {n('rnc')} apron rivnuts.",
       f"Fit them on the rail purlins in front of the doors, x = {sp(COLD0)} to {sp(COLD1)}, and bolt them tight: they stay cold.",
       f"<b>Door joint</b>: the hot rails start at x = {HOT0} and the cold rails end at {sp(COLD1)}: a <b>{HOT0 - COLD1} gap, square cut</b>. Line them up, level them and break the rail-head edges 2&nbsp;×&nbsp;45°.",
       f"Drop the chequer plates between the cold base plates, x = {sp(CHQ_X[0])} to {sp(CHQ_X[1])}, onto the apron noggins and the front closer: {CHQ_SIZES}. {n('cs') // n('chq')} F3a each, into the noggin flanges at x = {sp(CHQ_SCREW_X[0])} and {sp(CHQ_SCREW_X[1])}. {PANX0 - CHQ_X[1]} gap to the pans.",
       f"<b>Roll test</b>: give the V wheels on one side of each rack about 3 mm of side float (a hot rack grows about {round(HOT * (VR[1] - VR[0]))} across its {sp(VR[1] - VR[0])} wheel spacing). Push an empty rack the full length and back on both lanes. Look for tight spots, and check the V wheels sit on the apex all the way."],
      [f"Door gap {HOT0 - COLD1} ±1, square.", "Hot and cold rail tops level across the joint ±1.", "Rack rolls the full length without binding."],
      [f"Outside the outer rail purlins the apron is open, {Z_P - Z_C:g} down to the cross purlin tops. Your runway or a guard goes there, not covered by this set."],
      sheets=shs("pans", "door"), split=2, images2=["p8c", ("door", f"Door threshold: sheet {SHEET_OF['door']}.")])

# phase 9
phase(9, ["p9", "p9b"],
      [(("trk",), "S12", f"Wall base track, {TRACK['t']:g} galv U, {TRACK['inside']} inside, {TRACK['leg']} legs", f"{n('trk')} pieces"),
       (("gsk",), "N3", INS_D["N3"], ins("N3")),
       (("fls",), "S10", f"Side flashing, {FLASH['t']:g} galv, {FLS_L} long", n("fls")), (("fla",), "S10a", f"Apron flashing, {FLASH['t']:g} galv, {round(FLA[1] - FLA[0])} long", n("fla")),
       (("flr",), "S11", f"Rear flashing, {FLASH['t']:g} galv, about {sp(FLR_L)}", n("flr")),
       (("tsf",), "F3b", FIXD["F3b"].replace(" self-drilling screw", "") + " (tracks to the floor)", n("tsf")),
       (("tsl",), "F3f", FIXD["F3f"].replace(" self-drilling screw", "") + " (track legs, flashing)", n("tsl")),
       ((), "F8", FIXD["F8"], fx("F8"))],
      ["Survey the rail tops and the wall purlin top flanges, and write the levels down.",
       f"<b>Side tracks</b>: x = {sp(WALL['side_x'][0])} to {sp(TRACK['side_x1'])}, {TRK_PAST} past the rear wall, on the wall purlin top flange, |y| {sp(parts.TRK_O0)} to {sp(parts.TRK_O1)}: two {sp(TRACK['joint'])} lengths a side, butted at x = {sp(TRACK['joint'])}. Cut the inner leg away for x &lt; {TRACK['cut0']} and x &gt; {sp(TRACK['cut1'])} so the front and rear panels drop in. Screw to the wall purlin at y = ±{sp(TRK_Y)} with F3b wafers, no more than {TSF_MAX} apart, with one {TSF_JOINT} each side of the joint: {TSF_SIDE // 2} a side.",
       f"<b>Front tracks</b>: |y| {sp(WALL['front_y'][0])} to {sp(parts.TRK_O0)} on the x = {sp(X_NF)} noggin, over the stiffeners, {TSF_FRONT // 2} F3b each into the noggin flange. This is the oven's fixed point.",
       f"<b>Rear track</b>: |y| up to {sp(parts.TRK_O0)}, loose on the x = {sp(_NG('under rear wall')[0])} noggin. No screws into the floor.",
       f"Lay the gasket in every track, under every panel, to x = {sp(TRACK['side_x1'])} on the sides.",
       f"<b>Walls</b>: the side panels stand loose in their tracks, so the floor and the walls can slide past each other either way. The front panels are fixed: screw the track legs into the panel skin, {FACE_SCR} per face ({TSL_FRONT} F3f). The rear wall slides: screw its track's outside leg to the panel only ({TSL_REAR} F3f).",
       f"<b>Side flashing</b> (S10): {w(n('fls') // 2)} {FLS_L} lengths a side, lapped {FLASH['lap']}: {FLASH['up']} up behind the cladding (loose), {FLASH['top']} across the edge purlin, {FLASH['down']:g} down over the open sides of the edge purlin and the base edge purlin, {FLASH['hem']} hem, ending {HEM_DOWN:g} below the base frame. Screw it to the edge purlin's top and bottom lips and the base edge purlin's bottom lip: {TSL_FLS // 2} a side.",
       f"<b>Apron flashing</b> (S10a), x = {sp(FLA[0])} to {sp(FLA[1])}: {FLASH['top']} over the base edge purlin's top flange, {FLA_DOWN} down over its open side, {FLASH['hem']} hem. Screw it to the top and bottom lips ({TSL_FLA // 2} a side); it butts the side flashing at x = {sp(FLA[1])}.",
       f"<b>Rear flashing</b> (S11): {FLASH['up']} up, {FLR_DOWN} down over the rear closer and {LASTC}, {FLASH['hem']} hem, with {FLASH['ret']} returns. It stands off {parts.FL_OFF:g} over the wafer heads. Screw it to the rear closer only ({TSL_FLR}); its lower part hangs free, and the returns lap loose outside the side flashing: it moves with the closer.",
       "<b>Silicone</b> (F8) only where nothing moves: the front track to the front panels, outside, and the side flashing laps. Never inside the oven or between the pans and the walls.",
       f"The outer insulation (yours, later) stands on the floor between the wall and edge purlins. Keep its rear cladding at least {REAR_FREE} clear behind the rear flashing. At both rear corners notch it round the side-track end, about {OUT_NOTCH[0]:g} along × {OUT_NOTCH[1]:g} across × {OUT_NOTCH[2]:g} high.",
       f"<b>First heat-up</b>, once hold point 3 is cleared: bring it up in steps (60, 120, then 180 °C, an hour at each). Check the door gap is still about {HOT0 - COLD1}, the gap at x = {sp(HOT_SPLICE[0])} is open, no rail has come loose on its plate, the sliding bolts have moved away from the heel end of their slots, the rear closer is free and a rack rolls while hot."],
      ["Levels recorded.", "Side tracks screwed to the wall purlins, front tracks to the noggin and the panels, rear track to the panel only.",
       f"Gasket under every panel, to x = {sp(TRACK['side_x1'])} on the sides.", f"Flashing screwed to the purlin lips and the rear closer only; returns loose. The hem ends {HEM_DOWN:g} below the base frame ({SHIM - HEM_DOWN:g} above the slab on a {SHIM} pack): clear of the slab all along, also over thinner packs.",
       "First heat-up checks done."],
      [f"Never screw the side panels or the rear track to the floor: at the rear wall the oven (its panels grow about {OVENGROW}) and the floor move past each other, either way. At the front wall they hardly move."],
      sheets=shs("notes", "wall"), split=5, images2=["p9c", ("wall", f"Wall base: sheet {SHEET_OF['wall']}.")])

# ------------------------------------------------------------------ sign-off
rows = []
for k, t, pno in PH:
    rows.append(f"<tr><td>{k}</td><td>{t}</td><td></td><td></td><td></td></tr>")
CONTENTS = ([f"Design check: pages {PAGE_OF['changes']} and {PAGE_OF['open']}", f"Before you start: pages {PAGE_OF['start']} and {PAGE_OF['order']}"]
            + [f"Phase {k}: {t}: page {pno}" for k, t, pno in PH] + [f"Sign-off sheet: page {len(pages) + 1}"])
page("Sign-off sheet", f"""
<table class="sign"><thead><tr><th>Phase</th><th>Work</th><th>Checked by</th><th>Date</th><th>Notes / levels</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<div class="cols2" style="margin-top:6mm">
<div><h3>Plan set (rev {REV})</h3>{ul(SHEETS)}</div>
<div><h3>Contents of this manual</h3>{ul(CONTENTS)}</div>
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
.cols2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:9mm}.cols3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8mm}
.cols2w{display:grid;grid-template-columns:minmax(0,1.22fr) minmax(0,1fr);gap:8mm}
.cols3o{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1.2fr) minmax(0,1fr);gap:7mm}
table.need.wrap td:first-child{white-space:normal}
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
.dcimgs img{width:100%;height:33mm;object-fit:cover;display:block;border:.25mm solid #bbb}.dcimgs figcaption{font-size:7pt;color:#555;margin-top:.8mm}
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
    body = re.sub(r"⟦(\w+)⟧", lambda m: str(PAGE_OF[m.group(1)]), body)     # page numbers from pg()
    hd = "" if i == 0 else f'<div class="hd"><h2>{title}</h2><span class="k">{kicker}</span></div>'
    out.append(f'<div class="pg">{hd}<div class="bd">{body}</div><div class="ft"><span>Oven floor platform · construction manual · rev {REV} · {DATE} · concept design, not checked by an engineer</span><span>{i+1} / {N}</span></div></div>')
out.append("</body></html>")
open(os.path.join(here, "manual.html"), "w").write("".join(out))
print("pages", N)
