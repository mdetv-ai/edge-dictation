"""Phase-by-phase construction manual (A4 landscape HTML, printed to PDF with Chromium).
Usage: python3 make_manual.py <dir with stage renders p1.png ... p9.png, p1b ... p9b.png, p2c.png, cover.png>
"""
import base64, html, io, itertools, json, os, re, sys
from PIL import Image
from plans import render
import parts
from geom import *

here = os.path.dirname(os.path.abspath(__file__))
STAGE = sys.argv[1]
P = json.load(open(os.path.join(here, "plans.json")))
D = P["drawings"]
DATE = "11 Dec 2026"
_DB = parts.build()
_S = parts.schedules(_DB)
_CNT = {T["key"]: T["count"] for T in _DB.types}
_CLASH = parts.clashes(_DB)
_CONN = {c["id"]: c for c in parts.CONNS}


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
    return _NB.sub("\u00a0", s) if isinstance(s, str) else s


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


SHEETS = ['01 Notes, levels, sheet list', '02 Base frame', '03 Sheet layout', '04 Purlin frame and setting-out', '05 Floor pans and rails',
          '06 Section and wall base', '07 Rail detail', '08 Fabricated parts and fixing details', '09 Door threshold',
          '10 Connection schedule (1 of 2)', '11 Connection schedule (2 of 2)', '12 Cutting list: steel',
          '13 Sheet, insulation, fixings, stock order']
TABX = [PFCX[i] + PFC["b"] + (PFCX[i + 1] - PFCX[i] - PFC["b"]) / 2 for i in ANCHOR_BAYS]
Q38 = '3/8" drive'

# ------------------------------------------------------------------ numbers taken from the model
XS = lambda k: PFCX[k] + PFC_DIR[k] * PFC["b"] / 2          # flange centre of C(k+1): the stud line across it
X_C2, X_C21 = XS(FIXED_PFC), XS(len(PFCX) - 1)               # −67.5 (growth measured from here), 11 267.5 (C21 turned round)
FIXC = " and ".join(f"C{k + 1}" for k in FIXED_PFCS)         # "C1 and C2": round holes, tight nuts (the fixed point)
FIXX = " and ".join(sp(XS(k)) for k in FIXED_PFCS)
STUD_RAIL = sorted(w + d * PB_BOLT_Y for w, d, xa, xe, role, t in LONG if role == "rail")
STUD_WALL = sorted(w + d * PB_BOLT_Y for w, d, xa, xe, role, t in LONG if role == "wall")
STUD_Y = sorted(STUD_RAIL + STUD_WALL)
STUD_ENDS = [PFC_HALF + y for y in STUD_Y]                   # stud holes measured from one end of a PFC
STUDS = [(p["c"][0][1], p["c"][0][2]) for p in _DB.parts if key(p) == "stud"]
JOINTS = [c[0] for c in SHEET_COLS]                          # sheet end joints, all on PFC flange centres
JOINT_C = [f"C{k + 1}" for k in range(len(PFCX)) if any(abs(XS(k) - j) < 1 for j in JOINTS)]
NOTCHED = sum(1 for x, y in STUDS if any(abs(x - j) < 1 for j in JOINTS))
ROWS = " / ".join(sp(b - a) for a, b in SHEET_ROWS)
ROWHOLES = " · ".join(f"row {i + 1}: " + ", ".join(sp(y - a) for y in STUD_Y if a < y < b) for i, (a, b) in enumerate(SHEET_ROWS))
GAP = 2 * (BEAM_C - HB["b"] / 2)                             # between the beam flange tips
PLAY = (GAP - 2 * PFC_HALF) / 2
FREE = SLOT["front"] - parts.M12["r"]                        # free travel toward the door end of a slot
REARGAP = SLOT["rear"] - parts.M12["r"]                      # stud to the rear end of its slot when fitted
HOT = 12e-6 * (180 - 20)                                     # steel growth per mm, 20 to 180 °C
GROW = round(HOT * (X_C21 - X_C2))                           # rear purlin ends, measured from C2
OVENGROW = round(HOT * WALL["rear"][0])                      # the oven's own panels, front wall to rear wall, when hot
PACK_BEAM = labelled("shim", "Pack under the y")
PACK_PFC = n("shim") - PACK_BEAM
PACKS = n("shim") + n("apack")                               # every pack spot to level on the slab (beam, PFC, anchor)
PLATES = ", ".join(str(p) for p in PACK_PLATES[:-1]) + f" and {PACK_PLATES[-1]}"
_SIZES = {sum(c) for k in (1, 2, 3) for c in itertools.combinations_with_replacement(PACK_PLATES, k)}
PACK_LO = 2                                                  # thinnest pack worth making
PACK_HI = next(s for s in range(PACK_LO, 100) if s not in _SIZES) - 1      # every size from PACK_LO up to here
GRIND = SHIM - PACK_LO                                       # a PFC spot higher than this above the datum is ground down
BEAM_PAST = BEAM_PACK_Y[1] - EDGE                            # beam pack past the outer flange tip (tacked there)
PFC_PAST = (75 - PFC["b"]) / 2                               # PFC pack past each flange edge
_ANC = [p for p in _DB.parts if key(p) == "anc"][0]["c"][0]  # anchor stud: ('z', x, y, centre z, r, length, ...)
ANC_L = _ANC[5]
EMBED = round(-SHIM - (_ANC[3] - ANC_L / 2))                 # into the concrete
DEPTH0 = EMBED + ANCHOR_TAB["t"]                             # depth stop below the tab top, plus the pack
STAND0 = round(ANC_L - DEPTH0)                               # stud above the tab top, less the pack
STITCH = sorted(xb + o for xb in PFCX[:-1] for o in LAP_STITCH)    # side-lap stitches along each lap
STUD_UP = STUD["L"] - PFC["tf"]                              # stud thread above the PFC top flange
CLEAT_PACK = CLEAT["z0"] - HB["tf"]                          # packer under the cleat on the beam bottom flange
CAV = round(Z_P - Z_S)                                       # purlin top above the sheet: two slabs fill it
SLAB_LO = 2 * (SLAB["T"] - 1)                                # two slabs at the low tolerance (T5: −1/+3)
SLAB_HI = 2 * (SLAB["T"] + 3)                                # two slabs at the high tolerance
WOOL_LOW = CAV - SLAB_LO                                     # wool top: never proud, up to this much below is fine
APEX = Z_V - Z_PLT                                           # rail apex above the base plate (stands on its inner toe corners)
STOP_TOP = Z_PLT + STOP["leg"]
RROOT = STOP_TOP - 10 - Z_V                                  # biggest groove-root radius the stop suits (top 10 above the axle)
STOP_BIG = Z_PLT + 150                                       # 150 × 100 × 10 stop, 150 leg up
NOG_ROOM = round(NOG[3][0] - (XT + T_STD + NOG_CLEAT["t"]))  # x = −200 cleat face to the x = 0 noggin web
L23 = round(next(g["yb"] - g["ya"] for g in parts.nog_pieces() if g["j"] == 1))   # the noggin between L2 and L3
TRK_PAST = TRACK["side_x1"] - WALL["rear"][1]               # side tracks past the rear wall
BTB = n("ns3") // 2
POST = (min(STIFF["y"]) - 50, max(STIFF["y"]) + 50)         # a door post centred in this band sits over a stiffener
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
ON_FLAT = round(XT + PB - (T_STD + 5) - PANX0)               # pans onto the front closer's flat (its lip corner is about 7)
_PAST = [c for c in parts.CONNS if "past" in c]
MINPAST = min(c["past"] for c in _PAST)
MINNAME = [c for c in _PAST if c["past"] == MINPAST][0]["name"]
NOGS = {}
for p in _DB.parts:
    if key(p) == "nog":
        k = (p["meta"]["L"], p["meta"]["cope"])
        NOGS[k] = NOGS.get(k, 0) + 1
NOGL = ", ".join(f"{q} × {sp(L)} " + ("square", "coped one end", "coped both")[c] for (L, c), q in sorted(NOGS.items(), key=lambda kv: (-kv[0][0], kv[0][1])))
EDGE_X = [PFCX[k] + 300 + PFC["b"] / 2 for k in range(len(PFCX) - 1) if XT <= PFCX[k] + 300 + PFC["b"] / 2 <= X1]
CHQ_SIZES = [r for r in _S["SHEET"] if r[0] == "S9"][0][2].replace(" x ", " × ")
FLS_L = " / ".join(sp(L) for L in sorted({round(p["b"][0][1] - p["b"][0][0]) for p in _DB.parts if key(p) == "fls"}))
FLR_L = 2 * EDGE + 2 * FLASH["ret"]
TSF_SIDE, TSF_FRONT = labelled("tsf", "Side track"), labelled("tsf", "Front track")
TSL_FRONT, TSL_REAR = labelled("tsl", "Front track leg"), labelled("tsl", "Rear track leg")
TSL_FLS, TSL_FLR = labelled("tsl", "Side flashing"), labelled("tsl", "Rear flashing")
_SSB = [p["c"][0] for p in _DB.parts if key(p) == "ss" and p["l"].startswith("Sheet screw into beam flange")]
SSB_Y, SSB_X0 = max(abs(c[2]) for c in _SSB), min(c[1] for c in _SSB)   # sheet screw line along the beam top flanges, and its first screw
FLR_DOWN = round(Z_P - min(b[4] for p in _DB.parts if key(p) == "flr" for b in p["b"]))   # rear flashing, down from the purlin top
TRK_Y = (parts.TRK_O0 + parts.TRK_O1) / 2                     # side track screw line
OUT_NOTCH = (TRACK["side_x1"] + 25 - WALL["rear"][1], 5 * -(-(parts.TRK_O1 - parts.TRK_O0) // 5), TRACK["leg"] + 5)   # rear outer insulation, round each side-track end (along, across, high)
PANGROW = round(HOT * (PANX1 - PANX0))
SH_CONN = next(t[:2] for t in SHEETS if "Connection schedule" in t)
STF_SCR = labelled("ns", "Stiffener screw") // n("stf")       # F3c per door-post stiffener
BTB_SCR = n("ns3") // BTB                                     # F3e per back-to-back pair
FACE_SCR = TSL_FRONT // (2 * labelled("trk", "Front wall track"))   # front track leg screws per panel face
SH_STOCK = next(t[:2] for t in SHEETS if t[3:].startswith("Sheet, insulation"))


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


pages = []
PAGE_OF = {}


def page(title, body, kicker="", text=True, tag=None):
    if tag:
        PAGE_OF[tag] = len(pages) + 1
    pages.append((title, kicker, nb(body) if text else body))


def pg(tag):
    """Page number of a tagged page, filled in once every page is laid out."""
    return f"⟦{tag}⟧"


# ------------------------------------------------------------------ cover
page("Oven floor platform", f"""
<div class="cover">
  <div class="cover-text">
    <div class="eyebrow">Construction manual · floor only · rev {REV}</div>
    <h1>Oven floor platform</h1>
    <p class="lede">Step-by-step build of the insulated floor for the RDM box oven, run at 180&nbsp;°C. It goes with the {len(SHEETS)}-sheet A3 plan set (rev {REV}), the cutting list and the 3D model. Every mark in this manual (A2, S1, F1 …) is a line on the cutting list, and every quantity is counted from the 3D model of the floor.</p>
    <p class="lede"><b>New in rev {REV}:</b> the purlins drop over studs welded under the PFCs in the shop, and every nut goes on from above. Nothing is ever needed under the sheet. Page {pg("changes")} lists all the changes.</p>
    <h3>The build, bottom to top</h3>
    <table class="stack">
      <tr><td>6</td><td>Floor pans 3&nbsp;mm + {w(len(VR))} V rails on base plates and runners</td><td>pans {Z_PAN:g}<br>plates {Z_PLT:g}<br>rails about {Z_V:.0f}</td></tr>
      <tr><td>5</td><td>Rockwool 2 × 100 + soft roll inside the purlins</td><td>to {Z_P:g}</td></tr>
      <tr><td>4</td><td>C200 purlin frame + noggins, on the studs</td><td>{Z_S:g} – {Z_P:g}</td></tr>
      <tr><td>3</td><td>1.2&nbsp;mm galv sheet, holed over the studs</td><td>{Z_B:g} – {Z_S:g}</td></tr>
      <tr><td>2</td><td>125 PFC cross members every 600, studs welded under the top flange</td><td>0 – {Z_B:g}</td></tr>
      <tr><td>1</td><td>125 × 125 I-beams on the long sides, on steel packs</td><td>0 – {Z_B:g}</td></tr>
    </table>
    <p class="small">Heights in mm above the underside of the beams, which sit on steel packs on the slab ({SHIM}&nbsp;mm at the highest spot under the beams). Concept design, not checked by an engineer: see the hold points on page {pg("open")}.</p>
  </div>
  <div class="cover-img">{img("cover", 1300)}</div>
</div>""")

# ------------------------------------------------------------------ design check
if _CLASH:
    clash_li = f"<li><b>{len(_CLASH)} clash groups are still open</b> in the {sp(len(_DB.parts))}-part model. Don't build from this revision until they are fixed.</li>"
    print("WARNING: clashes", {k: len(v) for k, v in _CLASH.items()})
else:
    clash_li = (f"<li><b>No clashes.</b> The check runs over all {sp(len(_DB.parts))} parts in the 3D model, every bolt, nut, screw, weld and pack included. "
                "It now also checks the oven walls and outer insulation against the floor top, and every screw against the others on a common axis.</li>")
SPACER_CLEAR = PAN_GAP_B - BASE_BOLT_Y - 24 / 2               # bolt-side pan edge to the 24 OD spacer
CHANGES = [
    f"<b>The purlins bolt down from above.</b> You asked how the purlins could be bolted to the frame once the sheet covers it. In rev F they couldn't: the nuts were meant to go on below the PFC flange. Now {n('stud')} studs (M12 × 35 set screws, class 4.6, plain) are welded under the PFC top flanges in the shop, before the PFCs go in. The sheet, then the purlin, drop over them. A 30 OD washer and an all-metal lock nut go on from above, inside the C, with a {Q38} 18&nbsp;mm deep socket. Nobody ever needs to get under the sheet.",
    f"<b>Studs you can weld.</b> Class 4.6 alone doesn't promise a weldable steel, so the set screws are cold-forged low-carbon, with a certificate. Each head is turned so two flats face along the PFC, where the torch can reach, and both are welded. Every stud is torque-tested to 30 Nm before its PFC leaves the shop.",
    f"<b>Fixed point at {FIXC}.</b> Both get round {SLOT['c2']} holes and tight nuts on the rail purlins (the wall purlins start behind C1, so theirs is C2). Both are cold and in front of the door line, so they don't fight each other. From C3 back, {SLOT['w']} × {SLOT['front'] + SLOT['rear']} slots let the purlins grow toward the rear: about {GROW} at C21, measured from C2.",
    f"<b>Levels and packs.</b> No grout: a {SHIM} gap is too thin, so the steel packs are the permanent bearing. Level all {PACKS} pack spots on the slab before the beams go down, and grind any PFC spot that is too high. Plates {PLATES}, at most 3 a pack, ordered from that survey. Beam packs stand {BEAM_PAST:g} past the flange tip so they can be tacked; the anchor packs are clamped by the anchor nut.",
    f"<b>Anchors.</b> The tabs are butt welded (a fillet couldn't be made there), with a {ANCHOR_TAB['hole']} hole so the 14 SDS bit passes, each on a slotted pack. The depth stop is set from the tab top ({DEPTH0} + pack), so every hole is {EMBED} into the concrete.",
    f"<b>PFC fit and cleats.</b> A PFC with both cleats on won't go down between the beams. It goes in bare; then each cleat slides in, stands on a {CLEAT_PACK:g} packer, is clamped and is drilled from outside the beam with a pistol or right-angle drill. A mag drill doesn't fit there.",
    f"<b>Sheet.</b> Filler strips (S2a) make C1 a normal joint. The {SHEET_HOLE} holes (R{SHEET_HOLE // 2} half notches at the joints) are drilled from the measured stud positions after phase 2, and each sheet's rear end is trimmed to its joint stud. The lap stitches go two per bay, off the PFC flanges and clear of the noggins.",
    f"<b>Edge bolts.</b> M10 × {EDGE_BOLT_L} (× 40 was too long). Their holes are marked through the bench-drilled edge purlin, which is lifted off to drill the sheet and beam flange from above.",
    f"<b>Noggins.</b> One screw line per cleat leg, {NOG_CLEAT['gauge']} from the heel, so a driver fits. F3c is a 12-24 × 22 hex with a #4 point, which drills the 4.9 and 5.4 stacks (not a 12-14 × 20 #3 Metal Tek). The x = {sp(XT)} row goes in before the x = 0 row. Back-to-back cleats take {BTB_SCR} long screws from one side; on outside faces the screws go in from outside. The rear closer rides free with the purlins. The door-post stiffeners go in on the bench in phase 5, not phase 9.",
    f"<b>Insulation.</b> The slab is ordered to a thickness tolerance (−1/+3) and checked on delivery. After layer 2, straightedge it and shave anything proud. Never proud; 0 to {WOOL_LOW} below is fine.",
    f"<b>Rails.</b> A {RUNNER['w']} × {RUNNER['t']} runner under every base plate puts the wheel load straight onto the purlin web. The hot plates slide on sleeves in slots, with a {HOT_SPLICE[1] - HOT_SPLICE[0]} gap at x = {sp(HOT_SPLICE[0])} and a square {HOT0 - COLD1} gap at the door. The square-cut angle stands on its inner toe corners, so the rail top is about {Z_V:.0f}: measure the first rail.",
    "<b>Rivnuts from the finished plates.</b> Runner, rail and end stop are welded on before phase 4. Each plate is then clamped level on its purlin as the template: a transfer punch in the round holes, a centring slug in the slots.",
    f"<b>End stops.</b> The stop top ({STOP_TOP:.0f}) must be at least 10 above the wheel axle, which suits a groove-root radius up to about {RROOT:.0f}. Bigger wheels need a 150 × 100 × 10 stop, 150 leg up (top {STOP_BIG:.0f}): check the rack frame clears it. The welds are given (6 fillet), and the engineer confirms at least 10 kN per stop at axle height.",
    f"<b>Pans.</b> The bolt-side edges are {PAN_GAP_B} from the rail line, {SPACER_CLEAR:g} clear of the spacers: S3/S4 {PAN_W['inner']} wide, outer pans {PAN_W['outer']} + {PAN_UP}. They tuck {TUCK:g} under the plate on the web side and {TUCK_B:g} on the bolt side. The pans start at x = {sp(PANX0)}, {ON_FLAT} onto the front closer's flat. The {w(n('pann'))} outer pans at the door are notched clear of the front wall (S5a), and each outer lap is notched so the flat clears the upstand bend below. Order by nesting: {_S['pan_nest']['1250 x 3000']} sheets 1 250 × 3 000, or {_S['pan_nest']['1500 x 3000']} of 1 500 × 3 000.",
    f"<b>Phase 9 is new.</b> Wall base track, glass-fibre gasket, and side and rear flashing. The side walls stand loose in the track, the front wall is screwed (the oven's fixed point) and the rear wall slides. The side tracks and gaskets run {TRK_PAST} past the rear wall, to x = {sp(TRACK['side_x1'])}, because the oven and the floor move either way there.",
]
_CH = 8                                                       # items in the left column
page("Design check", f"""
<h3>Changed in rev {REV}</h3>
<div class="cols2">
<div>{ol(CHANGES[:_CH])}</div>
<div>{ol(CHANGES[_CH:], _CH + 1)}</div>
</div>""", "What changed and why", tag="changes")

HOLDS = [
    f"<b>Hold point 1 · before the PFC shop work (phase 2):</b> your rack wheel gauge, wheel loads, wheel OD and groove-root diameter, rack mass and push speed, and RDM's side wall line. The studs fix the rail lines (webs at y = {pm(VR[2:])}) and the wall purlin lines (studs at {pm(STUD_WALL[1:])}, under side walls at |y| {sp(WALL['side'][0])}–{sp(WALL['side'][1])}). Wheel loads before you order the C20024 rail purlins (rough check: about 1 t per wheel). The wheel size sets the end stops (phase 7).",
    f"<b>Hold point 2 · RDM, before phase 5:</b> door posts centred in |y| {sp(POST[0])}–{sp(POST[1])}, and the door weight; the door seal and sill; whether they supply their own floor channel (it replaces S12); OK to screw into their panel skins; the front and rear wall positions; and that the front panels can take about 5 to 8 kN along the oven through the {TSL_FRONT} F3f track-leg screws, or else give the front wall its own restraint.",
    "<b>Hold point 3 · RDM, before the first heat-up:</b> the oven (panels, seals, heaters and controls) rated for 180 °C, and its fume exhaust.",
    "<b>Hold point 4 · when ordering:</b> gasket rated 550 °C or more; threadlocker 230 °C or more; studs class 4.6, plain, low-carbon, with a certificate (C 0.25 % max, S 0.05 % max, no lead); F3c with a #4 point; N1 thickness tolerance −1/+3 or tighter; pack plates by thickness from the slab survey, plus 15 %.",
    f"<b>Hold point 5 · engineer sign-off, before loading racks:</b> your real rack loads; the purlins' fixed point, μ 0.3 × (dead load + all wheel loads on one rail purlin) against the {FIXC} studs (about 15 kN each, 30 kN together) plus the apron-noggin cleats and the F3d into C1; and the end stops, at least 10 kN per stop at axle height (gussets only if more than about 14 kN is needed).",
]
page("Design check, continued", f"""
<div class="cols2">
<div>
<h3>Checked and fine</h3>
<ul class="dots">
{clash_li}
<li>Every bolt has at least {MINPAST:g} mm of thread past its nut ({MINNAME[0].lower() + MINNAME[1:]}). The studs have {_CONN["purlin-pfc"]["past"]:g} on the rail purlins and {_CONN["wall-pfc"]["past"]:g} on the wall purlins. Sheets {SH_CONN} and {int(SH_CONN) + 1} list every joint ply by ply.</li>
<li>Cut at {sp(2 * PFC_HALF)}, a PFC has ±{PLAY:g} of end play between the beam flange tips.</li>
<li>{FIXC} are the purlins' fixed point: round holes, nuts tight. Both are cold and in front of the door line, so they hardly move against each other. The purlins grow toward the rear from there: about {GROW} at C21 at 180 °C, measured from C2. The slots give {FREE} free.</li>
<li>The {WALL["side"][1] - WALL["side"][0]} wall panels stand in a {TRACK["inside"]} track on the {PB} wall purlin flange. The side tracks run {TRK_PAST} past the rear wall, so the side panels stay on them whichever way the oven and the floor move.</li>
</ul>
<h3>Know this</h3>
<ul class="dots">
<li><b>Heat.</b> The purlin webs cross the insulation. Expect roughly 4 to 6 kW more loss than a floor on insulating blocks: under 10% of the 70 kW heater. The slab will run warm under the frame. That is fine for concrete.</li>
<li><b>The oven and the floor move at the rear wall.</b> There they move up to about 10 to 20 relative to each other, either way: the oven ahead while heating (its panels heat first and grow about {OVENGROW}), the floor ahead while cooling. At the front wall they hardly move. That is why only the front wall is screwed down.</li>
<li><b>The purlins lift a little when hot.</b> The slotted nuts are snug, then backed off a quarter turn, so the purlins slide. The nut still holds each one down with about 0.5 play. Near the first and last three studs a purlin may lift up to about 1 mm when hot, which is normal. Never tighten those nuts or fit bigger washers.</li>
</ul>
</div>
<div>
<h3>Still open: the hold points</h3>
{ul(HOLDS)}
</div>
</div>""", "Checked, and still open", tag="open")

# ------------------------------------------------------------------ before you start
page("Before you start", f"""
<div class="cols3">
<div>
<h3>How positions are given</h3>
<ul class="dots">
<li><b>x</b>: along the oven, from the <b>door line</b> (the outside face of the front wall panel). Positive goes into the oven. The frame starts at x = {sp(X0)}.</li>
<li><b>y</b>: across, from the oven <b>centreline</b>. The platform runs from y = {sp(-EDGE)} to +{sp(EDGE)}.</li>
<li><b>Heights</b>: from the underside of the beams, which sit on steel packs ({SHIM} mm at the highest spot under the beams).</li>
<li><b>C1 … C21</b> are the PFCs from the front. <b>L1 … L8</b> are the long purlins from y −.</li>
</ul>
<h3>Tolerances</h3>
<table class="need wrap"><tbody>
<tr><td>Frame level (beam and PFC tops)</td><td>±2 over 12 m</td></tr>
<tr><td>Frame square (diagonals)</td><td>within 5 of each other</td></tr>
<tr><td>Each PFC back on its mark, one tape from x = {sp(X0)}</td><td>±2</td></tr>
<tr><td>Stud lines straight (holes from a jig)</td><td>±1.5</td></tr>
<tr><td>Sheet rear end on its joint stud line</td><td>±1</td></tr>
<tr><td>Rail purlin web on its line</td><td>±2 over 12 m</td></tr>
<tr><td>Rockwool top under the purlin tops</td><td>never proud;<br>0 to {WOOL_LOW} below</td></tr>
<tr><td>Rail straightness</td><td>±1 in any 3 m</td></tr>
<tr><td>Rail gauge (pair)</td><td>1 000 ±2</td></tr>
<tr><td>Rail level across a pair</td><td>±1</td></tr>
<tr><td>Sleeve in its slot, at 10 to 25&nbsp;°C</td><td>±1 of centre</td></tr>
</tbody></table>
<h3>Lifting</h3>
<ul class="dots">
<li>Each 12 m I-beam is about 290 kg: forklift, gantry or chain blocks.</li>
<li>Each 12 m C20024 purlin is about 85 kg: three people.</li>
</ul>
</div>
<div>
<h3>Tools</h3>
<ul class="dots">
<li>Laser level or dumpy, 30 m tape, chalk line, string lines, straightedge</li>
<li>Angle grinder with a diamond cup wheel (slab high spots), cutting and flap discs; saw for sections</li>
<li>Mag drill or drill press, with a jig, for the 13 stud holes in the shop; mag drill for the edge-bolt holes from above</li>
<li>For the cleats: pistol drill (on its side) or right-angle drill, 6 and 14 jobber bits, G-clamps, {CLEAT_PACK:g} packers</li>
<li>Drills 5, 11, 13, 14 and 16, and a step drill to {SHEET_HOLE} (sheet holes)</li>
<li>For the rivnuts: {FIX_HOLE} transfer punch, two centring slugs (shop made) and G-clamps</li>
<li>SDS drill with a 14 × 260 masonry bit and depth stop, resin gun, blow pump and brush</li>
<li>{Q38} ratchet with an 18 mm deep socket (stud nuts, inside the C)</li>
<li>M12 and M10 spanners and sockets, torque wrench (25 to 40 Nm)</li>
<li>M10 steel rivnut tool; 0.1 feeler gauge</li>
<li>Impact driver for the self-drillers, with a short nutsetter (48 or less)</li>
<li>Welder, for the shop work: studs, tabs, runners, rails and stops</li>
<li>Long insulation knife and a rasp board; sealant gun</li>
</ul>
</div>
<div>
<h3>Safety</h3>
<ul class="dots">
<li><b>Welding or grinding galvanised steel</b> gives off zinc fume. Grind the coating back first, weld with extraction, and touch up afterwards with zinc-rich paint.</li>
<li><b>Never weld galvanised or zinc-plated bolts</b>: zinc fume and a porous weld. That is why the studs are plain class 4.6, from certified low-carbon steel. Never weld 8.8 either: welding spoils it.</li>
<li><b>Rockwool</b>: gloves, P2 mask, long sleeves and eye protection when cutting.</li>
<li><b>1.2 sheet</b>: don't walk between PFCs. Walk on the PFC lines or lay boards.</li>
<li><b>Coped and cut edges</b> are sharp. Deburr them.</li>
</ul>
<h3>Hold points</h3>
<table class="need wrap"><tbody>
<tr><td><b>1</b> Rack wheel gauge, wheel loads, wheel OD and groove-root diameter, rack mass and push speed; RDM's side wall line</td><td>before phase 2</td></tr>
<tr><td><b>2</b> RDM: door posts and weight, door seal and sill, floor channel, screws into their panels, front and rear wall positions, front panels taking 5 to 8 kN</td><td>before phase 5</td></tr>
<tr><td><b>3</b> RDM: oven rated for 180 °C, fume exhaust</td><td>before the first heat-up</td></tr>
<tr><td><b>4</b> Gasket 550 °C+, threadlocker 230 °C+, stud certificate, F3c #4 point, N1 tolerance, pack plates from the survey</td><td>when ordering</td></tr>
<tr><td><b>5</b> Engineer: rack loads, the fixed point ({FIXC}), end stops 10 kN each</td><td>before loading racks</td></tr>
</tbody></table>
</div>
</div>""", "Read this first", tag="start")

# ------------------------------------------------------------------ phases
PH = []


def figs(images, drawing=None):
    k = len(images) + (1 if drawing else 0)
    h = (158 - (k - 1) * 3) / k
    out = ""
    for i in images:
        with Image.open(os.path.join(STAGE, i + ".png")) as im:
            a = im.width / im.height
        w = min(120, h * a)
        out += f'<figure style="height:{min(h, w / a + .5):.1f}mm"><div style="width:{w:.1f}mm">{img(i, 1200)}</div></figure>'
    if drawing:
        out += f'<figure class="draw" style="height:{h:.1f}mm">{dwg(drawing[0], 118, h - 9)}<figcaption>{drawing[2]}</figcaption></figure>'
    return f'<div class="imgs">{out}<p class="tint">Parts added in this phase are tinted red.</p></div>'


def phase(n, title, layer, images, needs, steps, chk, warn=None, hp=None, drawing=None, sheets="", split=None, images2=None, more="", hptitle="Hold point"):
    """One phase: pictures on the left; hold point, what you need and the steps on the right.
    With `split`, the phase runs onto a second page from step split + 1: the rest of the steps, the checks, the
    watch-outs and `more` go there, beside `images2`, or in two columns when there are none."""
    PH.append((n, title, len(pages) + 1))
    kick = f"{layer} · plan sheets {sheets}"
    needs = [(m, nb(t), q) for m, t, q in needs]
    steps, chk, warn, hp, more = [nb(x) for x in steps], [nb(x) for x in chk], [nb(x) for x in warn or []], nb(hp), nb(more)
    first = steps if split is None else steps[:split]
    right = (hold(hp, hptitle) if hp else "") + f'<h3>You need</h3>{need(needs)}<h3>Steps</h3>{ol(first)}'
    tail = checks(chk) + (watch(warn) if warn else "") + more
    if split is None:
        right += tail
    page(f"Phase {n} · {title}", f'<div class="phase"><div class="left">{figs(images, drawing)}</div><div class="right">{right}</div></div>', kick, text=False)
    if split is None:
        return
    rest = f'<h3>Steps, continued</h3>{ol(steps[split:], split + 1)}'
    if images2:
        body = f'<div class="phase"><div class="left">{figs(images2)}</div><div class="right">{rest}{tail}</div></div>'
    else:
        body = f'<div class="cols2"><div>{rest}</div><div>{tail}</div></div>'
    page(f"Phase {n} · {title}, continued", body, kick, text=False)


phase(1, "Set out and place the I-beams", "Layer 1", ["p1", "p1b"],
      [("A1", "125 × 125 I-beam, 12 000 (yours)", n("hb")), ("A11", f"Anchor tab 100 × 80 × 10, hole {ANCHOR_TAB['hole']}", n("tab")),
       ("F7", f"Steel pack 75 × 75 under the beams (plates {PLATES})", PACK_BEAM), ("F7a", f"Slotted steel pack 75 × 150, slot {ANCHOR_PACK['slot']}", n("apack")),
       ("F2, F1a", f"M12 × {ANC_L:g} anchor stud, nut, resin; 30 OD washer", n("anc"))],
      [f"<b>Shop, before the beams go down:</b> butt weld the anchor tabs (A11) to the inner tip of each beam's bottom flange, {len(TABX)} per beam, centred at x = {', '.join(sp(x) for x in TABX)}. Bevel the tab edge on both faces, weld both sides with the beam upside down, and grind the underside flush. Drill each tab {ANCHOR_TAB['hole']}, {ANCHOR_TAB['hole_in']} in from the flange tip.",
       f"Clean the slab. Mark the <b>door line</b> (x = 0), the oven <b>centreline</b> (y = 0) and the frame outline: {sp(X1 - X0)} long from {-X0} in front of the door line, {sp(2 * EDGE)} wide. Both diagonals should be <b>{sp(round(((X1 - X0) ** 2 + (2 * EDGE) ** 2) ** .5))}</b>, within 5 of each other.",
       f"<b>Levels.</b> Mark the PFC lines on the slab, on the flange centres: x = {sp(XS(0))}, {sp(XS(1))}, {sp(XS(2))} … {sp(XS(len(PFCX) - 2))}, and {sp(X_C21)} for C21 (turned round). Take levels at all <b>{PACKS} pack spots</b> and write them down: {PACK_BEAM} beam packs, {n('apack')} anchor packs (at the tabs) and {PACK_PFC} PFC packs at y = {pm(STUD_Y[3:])}. The {SHIM} pack goes on the highest beam or anchor spot. Grind any PFC spot more than {GRIND} above that (diamond cup wheel). Order the plates by thickness from this survey, plus 15 %.",
       f"Lay both beams, tabs facing in, outside faces on the {sp(2 * EDGE)} lines. Under each beam at every PFC line, one pack (F7), its outer edge {BEAM_PAST:g} past the outer flange tip (|y| {sp(BEAM_PACK_Y[0])} to {sp(BEAM_PACK_Y[1])}). Under each tab and the flange beside it, a slotted pack (F7a, slot toward the anchor). Every pack: at most 3 plates of {PLATES} (any size from {PACK_LO} to {PACK_HI}), thickest on top. Level the beam tops, then tack each beam pack on the outer flange tip. Don't tack the F7a: the anchor nut clamps it.",
       f"<b>Anchors</b>, once spacing, square and level are right (they fix the beams for good). Drill 14 through each tab hole and pack slot with the SDS 14 × 260 bit until the hole is <b>{EMBED} into the concrete</b>: set the depth stop at {DEPTH0} + pack below the tab top ({DEPTH0 + SHIM} for a {SHIM} pack). Blow, brush, blow. Dry-fit the stud: it stands {STAND0} − pack above the tab top ({STAND0 - SHIM} on a {SHIM} pack). Inject, set the M12 × {ANC_L:g} stud and fill the gap round it in the tab hole.",
       "Once the resin has cured, check the pack is tight (a 0.1 feeler won't go in), then fit the 30 OD washer and nut and torque to about 40 Nm."],
      [f"All {PACKS} pack spots levelled and written down; plates ordered from the survey.",
       "Beam tops level ±2 over the full 12 m, and level with each other across.",
       f"{sp(2 * EDGE)} out to out at both ends and the middle ±3; diagonals within 5.",
       "Every pack 3 plates or fewer, thickest on top. Beam packs tacked on the flange tip; F7a clamped, not tacked.",
       f"Anchor holes {EMBED} into the concrete. Anchors torqued after curing."],
      [f"No grout: a {SHIM} gap is too thin. The steel packs are the permanent bearing.",
       f"Set the depth stop from the tab top, plus the pack. A hole only {EMBED} below the tab top puts the anchor just {EMBED - ANCHOR_TAB['t'] - SHIM} into the concrete.",
       f"The 14 SDS bit is oversize and jams in a 14 hole. Keep the tab holes {ANCHOR_TAB['hole']}."],
      sheets="02, 08", split=4)

phase(2, "Fit the PFC cross members", "Layer 2", ["p2", "p2b"],
      [("A2", f"125 PFC, cut {sp(2 * PFC_HALF)}", n("pfc")), ("F1s", "Stud: M12 × 35 set screw, class 4.6, PLAIN, low-carbon (certificate)", n("stud")),
       ("A3", "Cleat 150 × 90 × 8 angle, 80 long", n("cleat")), ("F1", "M12 × 40 bolt 8.8, nut, 2 washers (cleats)", n("cb")),
       ("F7", f"Steel pack 75 × 75 under the PFCs (plates {PLATES})", PACK_PFC)],
      [f"<b>Shop, studs:</b> cut the {n('pfc')} PFCs to {sp(2 * PFC_HALF)}. Turn each one upside down and drill a 13 hole for each stud in the top flange, from a jig (mag drill or drill press): on the flange centre ({PFC['b'] / 2:g} from the back), at {', '.join(sp(v) for v in STUD_ENDS)} from one end. C1 has no wall studs: leave out {sp(STUD_ENDS[0])} and {sp(STUD_ENDS[-1])}. Each line of studs straight to ±1.5.",
       f"From inside the channel, drop an <b>M12 × 35 set screw, class 4.6, plain</b>, into each hole, head down on the flange. Use only cold-forged low-carbon screws with the certificate (C 0.25 % max, S 0.05 % max, no lead). Turn each head so <b>two flats face along the PFC</b> and weld those two: a {STUD['weld'][0]} fillet over the full flat, wrapped round both corners, about {STUD['weld'][1]} each. Cold galv the head and weld only, not the thread. That is {n('stud')} studs, each standing {STUD_UP:g} out of the top flange.",
       "<b>Shop test</b>, before a PFC leaves the shop: run a plain M12 nut down onto a 12 to 16 spacer on each stud (a short tube or stacked washers, so the nut is fully on the thread) and torque it to <b>30 Nm, no more</b>. Grind out and re-weld any stud that turns.",
       f"<b>Shop, cleats:</b> cut {n('cleat')} cleats 80 long from 150 × 90 × 8 angle. Drill the 150 leg 14 at {CLEAT_PFC_BOLTS[0]} and {CLEAT_PFC_BOLTS[1]} from the heel, centred on the 80. Leave the 90 leg blank: it is drilled on site through the beam web.",
       f"Mark the PFC backs on both beams, all with one tape from x = {sp(X0)}: x = {sp(PFCX[0])}, {sp(PFCX[1])}, {sp(PFCX[2])} … {sp(PFCX[19])}, every 600. C21 is turned round, with its back flush with the beam ends at x = {sp(X1)}.",
       f"Lower each <b>bare</b> PFC between the bottom-flange tips, studs up, open side to the rear (C21's to the front). It is {sp(2 * PFC_HALF)} in a {sp(GAP)} gap: ±{PLAY:g} of end play.",
       f"Run string lines along the stud lines (y = {pm(STUD_Y[3:])}) and slide each PFC along its length until its studs sit on the lines. Pack under each PFC at every stud line (F7), {PFC_PAST:g} past the flange each side, so its top is flush with the beam tops.",
       f"Slide each cleat in under the beam top flange and along into the channel. Stand it on a {CLEAT_PACK:g} packer on the beam bottom flange, heel hard on both webs: 150 leg flat on the PFC web, 90 leg flat on the beam web. G-clamp the 150 leg to the PFC web.",
       f"From outside the beam, drill the beam web and the 90 leg together: {len(CLEAT_BEAM_Z)} holes, {PFC['tw'] + CLEAT_BEAM_GAUGE:g} in from the PFC back, {CLEAT_BEAM_Z[0]:g} and {CLEAT_BEAM_Z[1]:g} up. Use a pistol drill on its side or a right-angle drill, 6 pilot, then 14: a mag drill won't fit between the root fillets. Bolt M12 × 40, head outside the beam.",
       f"From the open side of the channel, drill the PFC web 14 through the cleat's {w(len(CLEAT_PFC_BOLTS))} holes. Bolt M12 × 40, head on the back of the PFC web, nut on the cleat.",
       "Re-check level and square. Tack each PFC pack on its flange edges."],
      ["Every PFC top flush with the beam tops, ±2.", f"Every PFC pack 3 plates or fewer, thickest on top, {PFC_PAST:g} past the flange each side, tacked on both flange edges.",
       f"Each PFC back within ±2 of its mark, measured from x = {sp(X0)} with one tape.",
       "Stud lines straight ±1.5, on their string lines.", f"Every stud welded on its two flats, cold galved and torque-tested to 30 Nm: {n('stud')} checks.",
       f"{n('cb') // n('cleat')} tight bolts in every cleat. Frame still square: diagonals within 5."],
      ["Never bolt a cleat to the PFC first. With both cleats on, a PFC won't go down between the beams.",
       f"Cut the PFCs to exactly {sp(2 * PFC_HALF)}, never longer.",
       "Studs: class 4.6, plain, low-carbon, with the certificate. Never weld a galvanised, zinc-plated, free-cutting or 8.8 bolt.",
       "Never test a stud past 30 Nm: an M12 class 4.6 reaches its proof load at about 35 to 45 Nm."],
      hp=f"Your rack wheel gauge, wheel loads, wheel OD and groove-root diameter, rack mass and push speed, and RDM's side wall line, before any shop work on the PFCs. The studs fix the rail purlin lines (webs at y = {pm(VR[2:])}, studs at {pm(STUD_RAIL[2:])}) and the wall purlin lines (studs at {pm(STUD_WALL[1:])}, under side walls at |y| {sp(WALL['side'][0])}–{sp(WALL['side'][1])}). Get the wheel loads before you order the C20024 rail purlins (rough check: about 1 t per wheel). The wheel size sets the end stops (phase 7).",
      sheets="02, 08, 10", split=4, images2=["p2c"], hptitle="Hold point 1")

phase(3, "Lay the 1.2 mm sheet", "Layer 3", ["p3", "p3b"],
      [("S1", "1.2 galv sheet 1 250 × 3 000", n("sheet")), ("S2", f"1.2 galv sheet, cut (see sheet {SH_STOCK})", n("sheetc")),
       ("S2a", f"1.2 filler strip, {SHEET_X0 - X0:g} wide", n("sfill")),
       ("F3a", "12-24 × 25 wafer-head self-driller, #5 point", n("ss")), ("F3b", "10g-16 × 16 wafer-head stitching screw", n("st"))],
      [f"<b>Measure the studs first.</b> Tape along each stud line from its joint stud ({', '.join(JOINT_C)}) and write down where every stud is. Don't drill from the nominal 600 set-out: the frame and the mill sheet lengths are not that exact.",
       f"Measure each sheet and trim its rear end so it finishes on the next joint stud line ±1. The {w(len(SHEET_ROWS))} rear sheets finish at x = {sp(X1)} (about {sp(SHEET_COLS[-1][1] - SHEET_COLS[-1][0])} long): keep their {SHEET_X0 - X0:g} offcuts, they are the C1 filler strips (S2a).",
       f"Drill from the measured positions: a <b>{SHEET_HOLE} hole</b> (step drill) at every stud, measured from the sheet's front end. Across, from each row's y − edge: {ROWHOLES}. At the joint studs ({', '.join(JOINT_C)}) cut an <b>R{SHEET_HOLE // 2} half notch</b> in each sheet end instead: {NOTCHED} places. Or lay the sheet on the stud tips (they stand {STUD_UP:g} proud), tap it over each stud to dimple it, lift it off and drill.",
       f"Lay the filler strips on the front half of the C1 flange (x = {sp(X0)} to {sp(SHEET_X0)}). Then lay the sheets lengthwise in {w(len(SHEET_ROWS))} rows from the middle of the C1 flange, each one dropped over its studs. Rows across from y = {sp(-EDGE)}: {ROWS}. Side laps 40. End joints on the middle of the C6, C11 and C16 flanges (x = {', '.join(sp(j) for j in JOINTS[1:])}).",
       f"The studs mark the PFC flange centres: chalk between them for the screw rows. Screw the sheet to every PFC at 300 with the wafer-head self-drillers (F3a), with a row 16 each side of every end joint (on C1 at x = {sp(SHEET_X0 - 16)} and {sp(SHEET_X0 + 16)}). Keep every screw 12 clear of the strips where the purlins will sit, and leave none where a noggin will sit on a PFC: C1 between the rail purlins, and all of C21.",
       f"Along the sides, screw into the beam top flange at 300 on the line y = ±{sp(SSB_Y)}, from x = {sp(SSB_X0)}. <b>Stitch the side laps</b> (F3b) two per bay, at PFC back + {LAP_STITCH[0]} and + {LAP_STITCH[1]}: x = {', '.join(sp(x) for x in STITCH[:4])} … {sp(STITCH[-2])}, {sp(STITCH[-1])} ({len(STITCH)} per lap, {n('st')} in all). That keeps them off the PFC flanges and clear of the noggins."],
      ["Every sheet's rear end on its joint stud line ±1.", "Every stud through its hole or notch, the sheet flat on every flange.",
       "Every end joint on a flange centre, with a screw row each side.",
       "Screws snug, none stripped, all heads low (wafer).", "Purlin strips clear of screws. No stitch on a PFC flange."],
      ["The sheet dents if you stand between PFCs. Walk on the PFC lines or lay boards."],
      sheets="03", split=4)

phase(4, "Rail purlins", "Layer 4 · part 1", ["p4", "p4b"],
      [("A4", "C20024 purlin, 12 000", n("lp")), ("F1a", "Heavy washer 30 OD × 3 (on the studs)", n("pb")), ("F1b", "M12 all-metal lock nut", n("pb")),
       ("F5", "M10 steel rivnut, knurled, open end (all base plates)", n("rn", "rns", "rnc"))],
      [f"On the bench, mark each purlin from its own line of studs: measure every stud from the C2 stud and mark the bottom flange to match, {PB_BOLT_Y} in from the web.",
       f"Cut the holes: <b>round {SLOT['c2']} at {FIXC}</b> (x = {FIXX}: the fixed point, both cold, in front of the door line); and at C3 to C21 a <b>{SLOT['w']} × {SLOT['front'] + SLOT['rear']} slot</b> running {SLOT['front']} toward the door and {SLOT['rear']} toward the rear of the mark.",
       f"Lay each purlin over its studs with its <b>web on its rail line</b>. At y = {sp(VR[0])} and {sp(VR[1])} the flanges point to −y; at +{sp(VR[2])} and +{sp(VR[3])} they point to +y. Each runs the full 12 m, x = {sp(X0)} to {sp(X1)}.",
       f"On each stud, from above, inside the C through its open side: a 30 OD washer and an M12 all-metal lock nut. Use a {Q38} ratchet with an 18 mm deep socket.",
       f"At <b>{FIXC}</b> tighten fully, about 30 Nm: this is the fixed point. Everywhere else snug the nut, then back it off a quarter turn, so the purlin slides. The nut still holds it down with about 0.5 play; near the first and last three studs it may lift up to about 1 mm when hot, which is normal.",
       f"<b>Rivnuts, now, before the soft roll goes in.</b> The base plates must be finished first: runner, rail and end stop welded (phase 7 and phase 8 shop work), so the template is the finished plate. Sit each plate on its runner, runner edge on the web's outer face. Put {RUNNER['t']} mm packers (runner offcuts) under the plate's outer edge at both ends and in the middle, so it sits level, and clamp it to the flange with two G-clamps.",
       f"Mark each round hole with a {FIX_HOLE} transfer punch, and centre-punch each slot through a centring slug sitting in it: {HOT_SLOT[0]} × {HOT_SLOT[1]} × 6 obround with a 3 mm centre hole (the shop makes two). Lift the plate off, pilot 5, drill 13 and set the M10 steel rivnuts in the purlin top flange: {n('rn', 'rns', 'rnc')} in all.",
       "Optional: screw a spare M10 bolt or a plastic cap into each rivnut until phase 7, to keep wool out of the threads."],
      [f"Webs on their lines ±2 over 12 m; pairs {sp(VR[1] - VR[0])} apart ±2.", "Purlin tops level ±2.",
       f"{FIXC} nuts tight; every other nut snug and backed off a quarter turn.",
       f"Each stud {REARGAP} from the rear end of its slot, the gap toward the door.",
       "Rivnuts marked from the finished plates, clamped level; every rivnut set square and tight."],
      [f"Never use screws here, never tighten the slotted nuts and never fit bigger washers: the purlins must slide. They grow toward the rear, about {GROW} at C21 at 180 °C, measured from C2.",
       "Weld nothing more onto a plate once it has marked its rivnuts: welding can sweep the hole line."],
      sheets="04, 07, 08", split=5)

phase(5, "Wall purlins, edge purlins and noggins", "Layer 4 · part 2", ["p5", "p5b"],
      [("A5", "C20019 purlin, 11 500 (wall + edge)", n("wp", "ep")), ("F1a/F1b", "30 OD washer + lock nut (wall purlin studs)", n("pbw")),
       ("F4", f"M10 × {EDGE_BOLT_L} bolt 8.8, nut, 2 washers (edge)", n("eb")),
       ("A6", "C20019 noggins, cut on site", n("nog")), ("A7", "Noggin cleat 50 × 50 × 3, 150 long", n("ncl")),
       ("A12", f"Door-post stiffener 50 × 50 × 3, about {cut('A12')}", n("stf")),
       ("F3c", "12-24 × 22 hex, #4 point (cleats, stiffeners)", n("ns")), ("F3e", "12-24 × 32 hex (back-to-back cleats)", n("ns3")),
       ("F3a", "12-24 × 25 wafer, driven from outside", n("nso")), ("F3d", "12-24 × 32 wafer (apron noggin to C1)", n("nps"))],
      [f"<b>Wall purlins</b> (L2, L7): web at y = ±{sp(-LONG[1][0])}, under the outside face of the wall, flanges pointing in, x = {sp(XT)} to {sp(X1)}. Mark and slot them like the rail purlins; they start at x = {sp(XT)}, so their first stud, at C2, is their fixed point: round {SLOT['c2']}, nut tight. Drop them over the studs at y = {pm(STUD_WALL[1:])}: washer and lock nut, tight at C2; elsewhere snug and backed off a quarter turn, as on the rail purlins.",
       f"<b>Edge purlins</b> (L1, L8): web flush with the outside of the beams (y = ±{sp(EDGE)}), flanges in, x = {sp(XT)} to {sp(X1)}. On the bench drill 13, {EDGE_BOLT_Y} in from the web, one per bay: the first {sp(EDGE_X[0] - XT)} from the −x end, then every 600. Lay it, mark the sheet through its holes and lift it off. Mag drill 11 through the sheet and beam flange from above, re-lay and bolt M10 × {EDGE_BOLT_L}: head inside the C, nut on the underside of the beam flange, from outside.",
       f"<b>Noggins:</b> measure web to web for each one and cut it 6 short ({NOGL}). Rows: x = {sp(NOG[0][0])} and {sp(NOG[1][0])} (apron, between the rail purlins only), {sp(NOG[2][0])} (front closer), {sp(NOG[3][0])} (under the front wall), {sp(NOG[4][0])} (under the rear wall), {sp(NOG[5][0])} (rear closer). Cope each end that meets the open side of a purlin: flanges back {COPE['back']}, web trimmed to {COPE['web']} (sheet 08).",
       f"<b>Door-post stiffeners</b>, on the bench, before the x = 0 noggins go in: cut {n('stf')} from 50 × 50 × 3 angle to the measured clear height between the noggin flanges (about {cut('A12')}), heel sniped 8 × 8 at both ends. Slide {len(STIFF['y'])} into each x = 0 noggin from its coped end, at |y| {', '.join(sp(y) for y in STIFF['y'])}. Tap them tight between the flanges and fix each with {STF_SCR} F3c.",
       f"<b>Cleats</b>: one at each end of every noggin (none at the edge purlins on the rear closer). One screw line per leg, {NOG_CLEAT['gauge']} from the heel: noggin leg at {NOG_CLEAT['zn'][0]} and {NOG_CLEAT['zn'][1]} up the cleat, purlin leg at {NOG_CLEAT['zp'][0]} and {NOG_CLEAT['zp'][1]}, so crossing screws never meet. Noggin tops flush with the purlins. F3c is a 12-24 × 22 hex with a #4 point (it drills 5.5 or more). If no 12-24 × 20–22 #4 is stocked, use F3e (12-24 × 32, #5) for these too.",
       f"<b>Row order:</b> fit and screw the x = {sp(XT)} row completely before the x = 0 row. Its noggin-leg screws in the L3–L6 bays face the door with only {NOG_ROOM} to the x = 0 web. If the x = 0 row is already in, use a nutsetter of 48 or shorter on a driver head of 135 or shorter.",
       f"<b>Back-to-back:</b> where a purlin web has a noggin on each face in the same row ({BTB} places), clamp both cleats flat to the web and drive {BTB_SCR} F3e through cleat, web and cleat, from one side only: from the wider bay, and at L2 and L7 from the {L23} side.",
       f"<b>Outside faces</b>: the apron front (x = {sp(X0)}), the front closer beside the apron (|y| over {sp(VR[-1])}), the rear closer and the edge purlins at the front corners. Mark each cleat on the outside face and drive F3a wafer screws from outside, through the web into the cleat. No points stick out and the flashing lies flat.",
       f"<b>Apron front noggin</b> (x = {sp(X0)}): {n('nps')} F3d through its bottom flange, the sheet and the C1 flange at x = {sp(SHEET_X0 + 16)}. This is the only noggin row screwed down.",
       f"<b>Rear closer</b> (x = {sp(X1)}): don't screw it to C21. It rides on the sheet and moves with the purlins. Keep {REAR_FREE} clear behind it."],
      [f"Wall purlin webs at y = ±{sp(-LONG[1][0])} ±2, top flanges straight under a 3 m straightedge (the wall track sits on them).",
       f"All {n('nog')} noggins in, tops flush ±1.", f"{n('stf')} stiffeners tight in the x = 0 noggins.",
       "Edge bolts tight. Wall purlin nuts tight at C2, the rest snug and backed off.", f"Rear closer free: no screw into C21, {REAR_FREE} clear behind it."],
      ["Back-to-back cleats: screws from one side only. Screws from both sides meet in the web.",
       "F3c needs a #4 point that drills 5.5 or more. Don't accept a 12-14 × 20 #3 Metal Tek instead.",
       f"Never screw the rear closer down or cleat it to the edge purlins. Its end grows out up to about {GROW} when hot."],
      hp=f"From RDM, before this phase: the door post positions (each centred in |y| {sp(POST[0])}–{sp(POST[1])}, over a stiffener) and door weight; the door seal and sill; whether they supply their own floor channel (it replaces S12); OK to screw into their panel skins; the front and rear wall positions (phase 9 has the numbers; the side wall line was settled before phase 2); and that the front panels can take about 5 to 8 kN along the oven through the {TSL_FRONT} F3f track-leg screws, or else give the front wall its own restraint.",
      sheets="04, 08, 10", split=3, hptitle="Hold point 2")

phase(6, "Insulate", "Layer 5", ["p6", "p6b"],
      [("N2", "Soft stone-wool roll, unfaced, 50 mm", ins("N2")), ("N1", "Rockwool slab 1 200 × 600 × 100, 140 kg/m³+, tolerance −1/+3", ins("N1"))],
      [f"<b>On delivery</b>, stack two slabs under a flat board and measure them. Ordered to −1/+3 per slab (EN 13162 T5) or tighter, a pair measures {SLAB_LO} to {SLAB_HI}: send back anything outside that. {SLAB_LO} to {CAV} fits as it is; over {CAV}, the top layer stands proud and is shaved back in step 6.",
       f"<b>Soft roll first.</b> Cut 200 strips, fold them double and push them inside every purlin and noggin, past the lips, along the full length. Cut round the stud nuts and the door-post stiffeners. Only inside the insulated box (x = {sp(XT)} to {sp(X1)}), not on the apron.",
       "<b>Slab, layer 1.</b> Cut the 100 slab square to fit between purlins: tight to the web on the closed side, tight to the lips on the open side. Cut 2–3 oversize so it holds by friction.",
       "<b>Slab, layer 2.</b> Same again, with the joints staggered 600 from layer 1.",
       "Fill between the wall and edge purlins too. The outer wall insulation will stand on this.",
       f"<b>Check the top.</b> Lay a straightedge across each pair of purlins. Shave any proud wool with a long insulation knife or a rasp board run along the purlin tops. Never pack a slab up: never proud, 0 to {WOOL_LOW} below is fine.",
       f"Leave the apron (x = {sp(X0)} to {sp(XT)}) empty."],
      ["No gaps or voids visible.", f"Nothing proud of the purlin tops; 0 to {WOOL_LOW} below is fine.", "Purlin insides fully packed."],
      ["A proud slab lifts the pans and jams them under the base plates.",
       "Never pack slabs up to the purlin tops. A few mm low only lets the pans bed onto the wool.",
       "Keep the rockwool dry. Cover it if the building is open to weather."],
      sheets="06, 07")

phase(7, "Floor pans and V rails", "Layer 6", ["p7", "p7b"],
      [("A8a/b", f"180 × 10 base plate, hot ({sp(cut('A8a'))} + {sp(cut('A8b'))})", n("bp")),
       ("A13a/b", f"Runner 30 × 8 flat ({sp(cut('A13a'))} + {sp(cut('A13b'))})", n("run")),
       ("A9a/b", f"V rail 50 × 50 × 6 angle ({sp(cut('A9a'))} + {sp(cut('A9b'))})", n("vr")),
       ("A10", "End stop 100 × 100 × 10 angle, 140 long", n("stop")),
       ("F5", f"M10 × 40 bolt 8.8, 30 OD washer, {SPACER} spacer", n("rn", "rns")), ("F5s", f"Sleeve {SLEEVE['od']} OD × {SLEEVE['id']} ID × {SLEEVE['L']:g} long (slots)", n("rns")),
       ("S3–S8", "3 mm galv floor pans, 2 of them S5a", n("pan", "pann"))],
      [f"<b>Shop, plates</b>, all finished before phase 4 (they are the rivnut templates): drill the bolt holes {BASE_BOLT_Y} off the rail line on the purlin-flange side, 50 from each plate end (on A8b the last one at x = {sp(HOT_B[-1])}, {STOP['x'] - HOT_B[-1]:g} in front of the end stop face, clear of its foot), no more than 500 apart. On a hot plate the middle hole is round {FIX_HOLE} (the plate's fixed point) and the rest are {HOT_SLOT[1]} × {HOT_SLOT[0]} slots along the rail: A8a {len(HOT_A)} bolts, fixed one at x = {sp(HOT_A[len(HOT_A) // 2])}; A8b {len(HOT_B)}, fixed at {sp(HOT_B[len(HOT_B) // 2])}. Make the two obround centring slugs ({HOT_SLOT[0]} × {HOT_SLOT[1]} × 6, 3 mm centre hole).",
       f"<b>Shop, runner then rail:</b> weld the {RUNNER['w']} × {RUNNER['t']} runner under each plate, from the rail line {RUNNER['w']} toward the purlin flange, stopping {RUNNER['end']} short of each end: 40 long fillets at 250 on both edges, staggered. Check the plate is straight. Then weld the rail on, apex up, centred: 50 long at 200, both toes, staggered, filling the 45° groove at each toe (5 leg on the plate), with one within 10 of every rail end. The square-cut angle stands on its inner toe corners, so the apex is about {APEX:.1f} above the plate: <b>rail top about {Z_V:.0f}</b>. Measure the first rail.",
       f"<b>Shop, end stops:</b> weld one across each rear plate, face at x = {sp(STOP['x'])}: a 6 fillet across the front heel ({STOP['L']}) and along both sides of the foot (2 × {STOP['leg']}). Its top ({STOP_TOP:.0f}) must be at least 10 above the wheel axle (rail top + the wheel's groove-root radius), so the {STOP['leg']} × {STOP['leg']} × {STOP['t']} suits a groove-root radius up to about {RROOT:.0f}. For bigger wheels use 150 × {STOP['leg']} × {STOP['t']}, 150 leg up (top {STOP_BIG:.0f}), and check the rack frame clears {STOP_BIG:.0f}.",
       f"<b>Pans</b>: lay them loose in the {w(len(PANS))} runs, x = {sp(PANX0)} to {sp(PANX1)}, in pieces {', '.join(f'{sp(a)} → {sp(b)}' for a, b in PAN_X)} ({w(len(PAN_X) - 1)} of {sp(PAN_X[0][1] - PAN_X[0][0])} and a {sp(PAN_X[-1][1] - PAN_X[-1][0])} rear piece), lapped {PAN_LAP}, door-end piece on top. Lay each run's front piece to a string line at x = {sp(PANX0)}, {ON_FLAT} onto the front closer's flat; the laps take up the length. Widths: S3/S4 {PAN_W['inner']}, S7/S8 {PAN_W['mid']}, and on the outer runs (S5, S5a, S6) {PAN_W['outer']} + {PAN_UP} upstand at the wall.",
       f"On the outer runs, notch the rear corner of each S5 and S5a {PAN_LAP} along by {PAN_LAP_TRIM} in from the upstand face, through upstand, bend and flat ({PAN_LAP} × {LAP_NOTCH} on the flat blank, before folding). Its flat then lies inside the upstand of the piece below.",
       f"The first outer pieces are the notched S5a, one left and one right: no pan at x &lt; {PAN_NOTCH['x']} beyond |y| {sp(PAN_NOTCH['y'])}, so the front wall stands on the noggin. On the flat blank (about {BLANK:.0f} wide) the notch is {S5A_ALONG:g} along by {S5A_ACROSS} across from the upstand edge, R10 inside corner, cut before folding. The upstand then starts at x = {PAN_NOTCH['x']} and the {TONGUE:g} tongue runs out through the door opening.",
       f"Put a 24 OD × {SPACER} spacer on every rivnut. Check each sits flat on its rivnut head and every pan edge is at least 2 clear of it. Then set each rail on its purlin, runner over the web, door end at x = {HOT0}, with a {HOT_SPLICE[1] - HOT_SPLICE[0]} gap at x = {sp(HOT_SPLICE[0])} (set it with a {HOT_SPLICE[1] - HOT_SPLICE[0]} packer). The pan edges tuck under the plates in the {RUNNER['t']} slot beside the runner: {TUCK:g} on the web side, {TUCK_B:g} on the bolt side.",
       "<b>Bolt down</b> at every rivnut: in a slot, the sleeve stands on the spacer; 30 OD washer; M10 × 40 bolt with high-temperature threadlocker (230 °C or more), about 25 Nm. The sleeve lets the bolt clamp tight while the plate slides under the washer.",
       "At bolting (10 to 25 °C), centre each hot plate on its fixed bolt: every sleeve within ±1 of its slot centre, at least 6 clear at each end.",
       f"Line up and level the rail apexes across the {HOT_SPLICE[1] - HOT_SPLICE[0]} gap and break the rail-head edges 2&nbsp;×&nbsp;45°. String-line and level every rail."],
      ["Each pan edge slides by hand under the plates. No bolt goes through a pan.",
       "Every spacer flat on its rivnut head; every pan edge at least 2 clear of it.",
       "A sleeve in every slot, within ±1 of its centre; the fixed bolt in the round hole, middle of the plate.",
       f"Rails straight ±1 in any 3 m; gauge 1 000 ±2; level across each pair ±1. First rail top measured (about {Z_V:.0f}; 385 to 387 with the toe radius) and the figure sent to RDM.",
       f"{HOT_SPLICE[1] - HOT_SPLICE[0]} gap at x = {sp(HOT_SPLICE[0])} in plate and rail; apexes level across it."],
      [f"Don't screw or seal the pans down, and nothing between the pans and the walls. They must be free to grow, about {PANGROW} over the full length when hot.",
       f"Rivnut head and spacer stand {RIVNUT_HEAD + SPACER:g}, {RUNNER['t'] - RIVNUT_HEAD - SPACER:g} under the {RUNNER['t']} runner, so the runner always bears. If a plate rocks, look for a proud slab, a spacer not flat on its rivnut head, or a pan edge under a spacer.",
       "No silicone anywhere inside the oven, not even a pad on the end stops: it craters powder coat."],
      sheets="05, 07, 08", split=3)

phase(8, "Apron, rail joint and roll test", "Apron", ["p8"],
      [("A8c/A9c/A13c", f"Cold rail assembly, {cut('A8c')}", n("vrc")), ("F5", f"M10 × 40 bolt 8.8, 30 OD washer, {SPACER} spacer (apron)", n("rnc")),
       ("S9", "6 mm chequer plate infill", n("chq")), ("F3a", "12-24 × 25 wafer screws, chequer plate", n("cs"))],
      [f"<b>Shop, before phase 4</b> (with the hot plates): make the cold rail assemblies like the hot ones (runner first, then the rail), with a round {FIX_HOLE} hole at x = {', '.join(sp(x) for x in COLD[:-1])} and {sp(COLD[-1])}. They are the templates for the {n('rnc')} apron rivnuts set in phase 4.",
       f"Fit them on the rail purlins in front of the doors, x = {sp(COLD0)} to {sp(COLD1)}, and bolt them tight: they stay cold.",
       f"<b>Door joint</b>: the hot rails start at x = {HOT0} and the cold rails end at {sp(COLD1)}: a <b>{HOT0 - COLD1} gap, square cut</b>. Line them up, level them and break the rail-head edges 2&nbsp;×&nbsp;45°.",
       f"Drop the chequer plates between the cold base plates, x = {sp(CHQ_X[0])} to {sp(CHQ_X[1])}, onto the apron noggins and the front closer: {CHQ_SIZES}. {n('cs') // n('chq')} F3a each, into the noggin flanges at x = {sp(CHQ_SCREW_X[0])} and {sp(CHQ_SCREW_X[1])}. {PANX0 - CHQ_X[1]} gap to the pans.",
       f"<b>Roll test</b>: give the V wheels on one side of each rack about 3 mm of side float (a hot rack grows about {round(HOT * (VR[1] - VR[0]))} across its {sp(VR[1] - VR[0])} wheel spacing). Push an empty rack the full length and back on both lanes. Look for tight spots, and check the V wheels sit on the apex all the way."],
      [f"Door gap {HOT0 - COLD1} ±1, square.", "Hot and cold rail tops level across the joint ±1.", "Rack rolls the full length without binding."],
      ["Outside the outer rail purlins the apron drops 200 to the sheet. Your runway or a guard goes there, not covered by this set."],
      drawing=("door", 115, "Door threshold: sheet 09."), sheets="05, 09")

phase(9, "Hand over to the oven install", "Oven on top", ["p9", "p9b"],
      [("S12", f"Wall base track, 1.2 galv U, {TRACK['inside']} inside, {TRACK['leg']} legs", f"{n('trk')} pieces"),
       ("N3", "Glass-fibre gasket tape 50 × 3, 550 °C+", ins("N3")),
       ("S10", f"Side flashing, 0.55 galv, {FLS_L} long", n("fls")), ("S11", f"Rear flashing, 0.55 galv, about {sp(FLR_L)}", n("flr")),
       ("F3b", "10g-16 × 16 wafer (track to floor)", n("tsf")), ("F3f", "10g-16 × 16 hex (track legs, flashing)", n("tsl")),
       ("F8", "High-temp silicone 260 °C+", fx("F8"))],
      ["Survey the rail tops and the wall purlin top flanges, and write the levels down.",
       f"<b>Side tracks</b>: x = 0 to {sp(TRACK['side_x1'])}, {TRK_PAST} past the rear wall, on the wall purlin top flange, |y| {sp(parts.TRK_O0)} to {sp(parts.TRK_O1)}: two {sp(TRACK['joint'])} lengths a side, butted at x = {sp(TRACK['joint'])}. Cut the inner leg away for x &lt; {TRACK['cut0']} and x &gt; {sp(TRACK['cut1'])} so the front and rear panels drop in. Screw to the wall purlin at y = ±{sp(TRK_Y)} with F3b wafers, no more than 600 apart, with one 25 each side of the joint (x = {sp(TRACK['joint'] - 25)} and {sp(TRACK['joint'] + 25)}): {TSF_SIDE // 2} a side.",
       f"<b>Front tracks</b>: |y| {sp(WALL['front_y'][0])} to {sp(parts.TRK_O0)} on the x = 0 noggin, over the stiffeners, {TSF_FRONT // 2} F3b each into the noggin flange. This is the oven's fixed point.",
       f"<b>Rear track</b>: |y| up to {sp(parts.TRK_O0)}, loose on the x = {sp(NOG[4][0])} noggin. No screws into the floor.",
       f"Lay the gasket in every track, under every panel. On the sides it runs to x = {sp(TRACK['side_x1'])} with the track.",
       f"<b>Walls</b>: the side panels stand loose in their tracks, so the floor and the walls can slide past each other either way. The front panels are fixed: screw the track legs into the panel skin, {FACE_SCR} per face ({TSL_FRONT} F3f). The rear wall slides: screw its track's outside leg to the panel only ({TSL_REAR} F3f).",
       f"<b>Side flashing</b> (S10): {w(n('fls') // 2)} {FLS_L} lengths a side, lapped {FLASH['lap']}: {FLASH['up']} up behind the cladding (loose), {FLASH['top']} across the edge purlin, {FLASH['down']} down its web, {FLASH['hem']} hem. Screw it to the edge purlin web only, {TSL_FLS // 2} a side.",
       f"<b>Rear flashing</b> (S11): {FLASH['up']} up, {FLR_DOWN} down, {FLASH['hem']} hem, with {FLASH['ret']} returns. It stands off {parts.FL_OFF:g} over the wafer heads. Screw it to the rear closer only ({TSL_FLR}) and lap the returns loose outside the side flashing: it moves with the closer.",
       "<b>Silicone</b> (F8) only where nothing moves: the front track to the front panels, outside, and the side flashing laps. Never inside the oven or between the pans and the walls.",
       f"The outer insulation (yours, later) stands on the floor rockwool between the wall and edge purlins. Keep its rear cladding at least {REAR_FREE} clear behind the rear flashing. At both rear corners notch it round the side-track end, about {OUT_NOTCH[0]:g} along × {OUT_NOTCH[1]:g} across × {OUT_NOTCH[2]:g} high.",
       f"<b>First heat-up</b>, once RDM have confirmed the oven's 180 °C rating and fume exhaust: bring it up in steps (60, 120, then 180 °C, an hour at each). Check the door gap is still about {HOT0 - COLD1}, the gap at x = {sp(HOT_SPLICE[0])} is open, no rail has come loose on its plate, every stud nut is in place ({FIXC} tight; the rest still backed off a quarter turn: up to about 1 mm of lift near the first and last three studs is normal, don't tighten them), the rear closer is free and a rack rolls while hot."],
      ["Levels recorded.", f"Side tracks to x = {sp(TRACK['side_x1'])}, screwed at 600 or less and 25 each side of the joint; front tracks screwed to the noggin and the panels; rear track to the panel only.",
       f"Gasket under every panel, to x = {sp(TRACK['side_x1'])} on the sides.", "Flashing screwed to the edge purlins and the rear closer only; returns loose.", "First heat-up checks done."],
      [f"Never screw the side panels or the rear track to the floor. At the rear wall the oven and the floor move up to about 10 to 20 relative to each other, either way: the oven ahead while heating (its panels heat first and grow about {OVENGROW}), the floor ahead while cooling. At the front wall they hardly move.",
       f"Don't load racks until an engineer has signed off your real rack loads, the fixed point and the end stops (hold point 5, page {pg('open')})."],
      hptitle="RDM checks", hp=f"Agreed with RDM before phases 2 and 5. Check them again before the walls go on: whether they supply their own floor channel (it replaces the S12 track); OK to screw the track legs into their panel skins; the front panels taking about 5 to 8 kN along the oven through the {TSL_FRONT} F3f screws, or their own restraint; the door seal and sill (closed doors leave a gap under the {sp(2 * WALL['front_y'][0])} opening); and their wall footprint: {WALL['side'][1] - WALL['side'][0]} panels at |y| {sp(WALL['side'][0])}–{sp(WALL['side'][1])}, front x {WALL['front'][0]}–{WALL['front'][1]}, rear x {sp(WALL['rear'][0])}–{sp(WALL['rear'][1])}. Give them the measured rail top (385 to 387 with the toe radius).",
      sheets="01, 06", split=6)

# ------------------------------------------------------------------ sign-off
rows = []
for k, t, pno in PH:
    rows.append(f"<tr><td>{k}</td><td>{t}</td><td></td><td></td><td></td></tr>")
CONTENTS = ([f"Design check: pages {PAGE_OF['changes']} and {PAGE_OF['open']}", f"Before you start: page {PAGE_OF['start']}"]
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
table.need.wrap td:first-child{white-space:normal}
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
    body = re.sub(r"⟦(\w+)⟧", lambda m: str(PAGE_OF[m.group(1)]), body)     # page numbers from pg()
    hd = "" if i == 0 else f'<div class="hd"><h2>{title}</h2><span class="k">{kicker}</span></div>'
    out.append(f'<div class="pg">{hd}<div class="bd">{body}</div><div class="ft"><span>Oven floor platform · construction manual · rev {REV} · {DATE} · concept design, not checked by an engineer</span><span>{i+1} / {N}</span></div></div>')
out.append("</body></html>")
open(os.path.join(here, "manual.html"), "w").write("".join(out))
print("pages", N)
