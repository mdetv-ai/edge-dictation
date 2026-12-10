"""Single source of design geometry for the oven floor platform (all mm).
x = along the oven from the door line (outside face of the front wall panel), positive into the oven.
y = across from the oven centreline.  z = up from the underside of the beams after shimming.
Every other script (drawings, parts database, model, cutting list, manual) reads from here.
"""
REV = "F"

# ---------------------------------------------------------------- base frame
X0, X1 = -700, 11300                 # I-beam ends
XT = -200                            # front edge of the insulated box
EDGE = 2175                          # half platform width (4350)
BEAM_C = 2112.5                      # I-beam centres (4225 apart), outer flange edges flush with y = +/-2175
HB = dict(b=125, h=125, tw=6.5, tf=9, r=10)          # 125 x 125 I-beam (existing)
PFC = dict(b=65, h=125, tw=4.7, tf=7.5, r=8)         # 125 PFC
PFC_HALF = 2045                      # PFC cut 4090
PFCX = [X0 + 600 * k for k in range(21)]             # back of web, C1..C21; C21 is turned (toes -x, back at X1)
PFC_DIR = [1] * 20 + [-1]
Z_B = 125                            # top of beams and PFCs

# PFC end cleat: angle 150 x 90 x 8, cut 80 long, inside the PFC channel
CLEAT = dict(a=150, b=90, t=8, L=80, z0=22.5)        # z0 = bottom of cleat (centred at 62.5)
CLEAT_PFC_BOLTS = [89, 124]          # from the inner face of the beam web, along y, through the PFC web
CLEAT_BEAM_GAUGE = 50                # from the heel, along x, through the beam web
CLEAT_BEAM_Z = [42.5, 82.5]

# anchor tabs: 100 x 80 x 10 plate welded to the inner bottom-flange tip of each beam, between PFCs
ANCHOR_BAYS = [0, 3, 6, 10, 13, 16, 19]              # bay i lies between C(i+1) and C(i+2)
ANCHOR_TAB = dict(x=100, y=80, t=10, hole_in=40)

# ---------------------------------------------------------------- 1.2 sheet (1250 x 3000)
SHEET_T = 1.2
Z_S = Z_B + SHEET_T                  # 126.2 top of sheet
SHEET_X0 = X0 + 32.5                 # first sheet starts on the C1 flange centre
SHEET_COLS = [(SHEET_X0 + 3000 * k, min(SHEET_X0 + 3000 * (k + 1), X1)) for k in range(4)]
SHEET_ROWS = [(-2175, -925), (-965, 150), (110, 1360), (1320, 2175)]   # 1250, 1115 cut, 1250, 855 cut; laps 40

# ---------------------------------------------------------------- purlin frame (C200)
PD, PB, PL = 203, 76, 20             # C200 depth, flange, lip
T_RAIL, T_STD = 2.4, 1.9
Z_P = Z_S + PD                       # top of purlins
# (web y = outer face of the web, flange direction, x0, x1, role, thickness)
LONG = [(-EDGE, 1, XT, X1, "edge", T_STD), (-1950, 1, XT, X1, "wall", T_STD),
        (-1200, -1, X0, X1, "rail", T_RAIL), (-200, -1, X0, X1, "rail", T_RAIL),
        (200, 1, X0, X1, "rail", T_RAIL), (1200, 1, X0, X1, "rail", T_RAIL),
        (1950, -1, XT, X1, "wall", T_STD), (EDGE, -1, XT, X1, "edge", T_STD)]
WEBS = [l[0] for l in LONG]
VR = [-1200, -200, 200, 1200]        # four V rails, two per rack
PB_BOLT_Y = 38                       # purlin-to-PFC bolt: in from the purlin web, across the flange
SLOT = (40, 14)                      # slot in the purlin bottom flange, long way along x
FIXED_PFC = 1                        # C2 (index 1) carries the tight bolt with a round hole
EDGE_BOLT_Y = 38                     # edge purlin to beam flange bolt: in from the web

# noggins: (web x = outer face, flange direction in x, first web index, last web index, name)
NOG = [(X0, 1, 2, 5, "apron front"), (-450, 1, 2, 5, "apron middle"), (XT, 1, 0, 7, "front closer"),
       (0, 1, 1, 6, "under front wall"), (11100, -1, 1, 6, "under rear wall"), (X1, -1, 0, 7, "rear closer")]
COPE = dict(back=80, web=155)
NOG_CLEAT = dict(leg=50, t=3, L=150)

# ---------------------------------------------------------------- rails and floor
RIVNUT_HEAD = 1.5
SPACER = 4
BASE_W, BASE_T = 180, 10             # rail base plate
BASE_BOLT_Y = 58                     # M10 bolt in from the rail line, on the purlin-flange side only
Z_PLB = Z_P + RIVNUT_HEAD + SPACER   # underside of base plate
Z_PLT = Z_PLB + BASE_T               # top of base plate
VLEG = 50                            # 50 x 50 x 6 angle, apex up
Z_V = Z_PLT + 35.4                   # top of V rail
HOT0, HOT1 = 12, 10900               # hot base plates
HOT_RAIL1 = 10790                    # hot V rail stops short of the plate; end stop welded on the plate
COLD0, COLD1 = X0, -3                # cold base plates and rails on the apron
HOT_SPLICE = 6012                    # base plate and rail joint (6000 + 4888 / 4778)
STOP = dict(leg=100, t=10, L=140, x=10800)
PAN_T = 3
Z_PAN = Z_P + PAN_T
PAN_GAP = 72                         # pan edge distance from each rail line (tucks 18 under the plate)
PANX0, PANX1 = -127, 11046
PANS = [(-1897, -1200 - PAN_GAP), (-1200 + PAN_GAP, -200 - PAN_GAP), (-200 + PAN_GAP, 200 - PAN_GAP),
        (200 + PAN_GAP, 1200 - PAN_GAP), (1200 + PAN_GAP, 1897)]
PAN_UP = 80
CHQ = [(-1200 + BASE_W / 2 + 3, -200 - BASE_W / 2 - 3), (-200 + BASE_W / 2 + 3, 200 - BASE_W / 2 - 3), (200 + BASE_W / 2 + 3, 1200 - BASE_W / 2 - 3)]
CHQ_X = (X0 + 3, -130)

# ---------------------------------------------------------------- insulation
SLAB = dict(L=1200, W=600, T=100)
Z_W0, Z_W1 = Z_S, Z_S + 200
