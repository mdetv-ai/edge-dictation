"""Single source of design geometry for the oven floor platform (all mm).
x = along the oven from the door line (outside face of the front wall panel), positive into the oven.
y = across from the oven centreline.  z = up from the underside of the beams after shimming.
Every other script (drawings, parts database, model, cutting list, manual) reads from here.
"""
REV = "G"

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
ANCHOR_TAB = dict(x=100, y=80, t=10, hole_in=40, hole=16)   # 16 hole: the 14 masonry bit passes through it (through-setting)
ANCHOR_PACK = dict(x=75, y=150, slot=18)            # slotted steel pack under each tab and flange tip, open toward the bay
SHIM = 6                                             # nominal pack under beams and PFCs (permanent steel packs, no grout)
BEAM_PACK_Y = (2105, 2180)           # beam packs: under the web (2 109-2 116), outer edge 5 past the outer flange tip so it can be tacked
PACK_PLATES = (1, 2, 5, 10)          # at most 3 plates a pack: every size from 2 to 17

# ---------------------------------------------------------------- 1.2 sheet (1250 x 3000)
SHEET_T = 1.2
Z_S = Z_B + SHEET_T                  # 126.2 top of sheet
SHEET_X0 = X0 + 32.5                 # first sheet starts on the C1 flange centre
SHEET_COLS = [(SHEET_X0 + 3000 * k, min(SHEET_X0 + 3000 * (k + 1), X1)) for k in range(4)]
SHEET_ROWS = [(-2175, -925), (-965, 150), (110, 1360), (1320, 2175)]   # 1250, 1115 cut, 1250, 855 cut; laps 40
LAP_STITCH = (210, 460)              # side-lap stitches: two per bay, PFC back + 210 and + 460 (clear of PFC flanges and noggins)
SHEET_FILL = (X0, SHEET_X0)          # 32.5 strips in front of the first sheets, cut from the rear-sheet offcuts: C1 becomes a normal joint
SHEET_HOLE = 24                      # hole in the sheet over each purlin stud, drilled from the measured stud positions (R12 half notches at the joint studs)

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
PB_BOLT_Y = 38                       # purlin stud: in from the purlin web, on the PFC flange centre
STUD = dict(L=35, hole=13, weld=(4, 15))   # M12 x 35 set screw, class 4.6 plain (low-carbon, certificate), head welded under the PFC top flange before the sheet
# hole in the purlin bottom flange over each stud: round 16 at C1 and C2 (the fixed point, both cold, in front of the door
# line), and behind C2 a slot running 36 toward the door and 10 toward the rear of the stud, because the purlin only grows rearward
SLOT = dict(w=16, front=36, rear=10, c2=16)
FIXED_PFCS = (0, 1)                  # C1 and C2 carry the tight nuts and the round holes (wall purlins start behind C1: C2 only)
FIXED_PFC = 1                        # C2: the purlins grow toward the rear from here
EDGE_BOLT_Y = 38                     # edge purlin to beam flange bolt: in from the web
EDGE_BOLT_L = 30                     # M10 x 30: holes drilled through the sheet and beam before the edge purlin goes on

# noggins: (web x = outer face, flange direction in x, first web index, last web index, name)
NOG = [(X0, 1, 2, 5, "apron front"), (-450, 1, 2, 5, "apron middle"), (XT, 1, 0, 7, "front closer"),
       (0, 1, 1, 6, "under front wall"), (11100, -1, 1, 6, "under rear wall"), (X1, -1, 0, 7, "rear closer")]
COPE = dict(back=80, web=155)
NOG_CLEAT = dict(leg=50, t=3, L=150, gauge=32, zn=(35, 115), zp=(55, 95))   # one screw line per leg, 32 from the heel
STIFF = dict(leg=50, t=3, L=198, y=(1400, 1500, 1600))  # door-post stiffeners inside the x = 0 noggins, both sides
REAR_FREE = 25                       # keep clear behind x = 11 300: the purlin ends and rear closer move out up to ~22 when hot

# ---------------------------------------------------------------- rails and floor
RIVNUT_HEAD = 1.5
SPACER = 6                           # spacer on each rivnut: 1.5 + 6 = 7.5, 0.5 under the runner so the runner always bears
RUNNER = dict(w=30, t=8, end=10)     # 30 x 8 flat welded under each base plate, rail line to 30 toward the purlin flange
BASE_W, BASE_T = 180, 10             # rail base plate
BASE_BOLT_Y = 58                     # M10 bolt in from the rail line, on the purlin-flange side only
HOT_SLOT = (30, 17)                  # hot plates: slots along x round a 16 OD sleeve, except the middle bolt of each plate (fixed)
FIX_HOLE = 13                        # round holes: the middle (fixed) bolt of each hot plate and every cold plate bolt
SLEEVE = dict(od=16, id=11, L=11.0)  # stands on the spacer: plate 10 + 0.5 under + 0.5 float, so the bolt clamps tight and the plate slides
Z_PLB = Z_P + RUNNER["t"]            # underside of base plate (on its runner)
Z_PLT = Z_PLB + BASE_T               # top of base plate
VLEG = 50                            # 50 x 50 x 6 angle, apex up
V_TOE_OUT, V_TOE_IN = 35.4, 31.1     # square-cut toes: the rail stands on its inner toe corners (31.1 off the rail line);
                                     # the outer toe corners sit 4.2 off the plate
Z_V = Z_PLT + 39.6                   # top of V rail (apex): (50 + 6) x sin 45; 38 to 39.6 with the toe radius, so measure the first one
HOT0, HOT1 = 12, 10900               # hot base plates
HOT_RAIL1 = 10790                    # hot V rail stops short of the plate; end stop welded on the plate
COLD0, COLD1 = X0, -3                # cold base plates and rails on the apron
HOT_SPLICE = (6000, 6012)            # 12 gap between the door-end and rear plates and rails (5988 + 4888 / 4778)
STOP = dict(leg=100, t=10, L=140, x=10800)
PAN_T = 3
Z_PAN = Z_P + PAN_T
PAN_GAP = 72                         # pan edge distance from each rail line on the web side (tucks 18 under the plate)
PAN_GAP_B = 76                       # on the bolt side: 6 clear of the 24 OD spacers (tucks 14)
PANX0, PANX1 = -145, 11030           # front: 14 on the front closer's flat, 10 to the chequer plate; rear: 18 to the rear wall track
PAN_L, PAN_LAP = 2990, 50            # 2 990 pieces leave 10 trim on a 3 000 sheet
PAN_OUT = 1892                       # outer pan edge: upstand 1 889-1 892, 6 clear of the wall track leg
PANS = [(-PAN_OUT, -1200 - PAN_GAP_B), (-1200 + PAN_GAP, -200 - PAN_GAP_B), (-200 + PAN_GAP, 200 - PAN_GAP),
        (200 + PAN_GAP_B, 1200 - PAN_GAP), (1200 + PAN_GAP_B, PAN_OUT)]   # base-plate bolts sit on the outboard side of each rail
PAN_LAP_TRIM = 10                    # outer runs: the upper piece's last 50 is notched 10 in from the upstand face, so it clears the bend below
PAN_UP = 80
PAN_NOTCH = dict(x=60, y=1490)       # door-end outer pans: no pan at x < 60 for |y| > 1 490, clear of the front wall beside the doors
CHQ = [(-1200 + BASE_W / 2 + 3, -200 - BASE_W / 2 - 3), (-200 + BASE_W / 2 + 3, 200 - BASE_W / 2 - 3), (200 + BASE_W / 2 + 3, 1200 - BASE_W / 2 - 3)]
CHQ_X = (X0 + 3, -155)
CHQ_SCREW_X = (X0 + 40, -180)

# ---------------------------------------------------------------- oven wall base (the floor's side of the interface)
TRACK = dict(t=1.2, inside=52, leg=40, cut0=55, cut1=11020, side_x1=11150, joint=5575)
# side tracks and their gasket run 50 past the rear wall (to x = 11 150), so the side panels stay on them whichever way the
# oven and floor move at the rear (oven ahead while heating, floor ahead while cooling); each side is 2 x 5 575, butted at x = 5 575
# folded U the wall panels stand in.  Side tracks: screwed to the wall purlins, panels loose in them (the floor slides
# under the side walls); inner leg cut away at x < 55 and x > 11 020 so the front and rear panels drop in.
# Front tracks: screwed to the x = 0 noggin and to the front panels (the oven's fixed point).
# Rear track: screwed to the rear panel only, loose on the x = 11 100 noggin flange (the floor slides under it).
GASKET = 3                           # 50 x 3 glass-fibre tape under every panel, inside the track
WALL = dict(side=(1900, 1950), side_x=(0, 11100), front=(0, 50), front_y=(1500, 1900), rear=(11050, 11100), H=2500)
Z_WALL = None                        # set below: underside of the wall panels
FLASH = dict(t=0.55, up=100, top=25, down=55, hem=10, rear_h=300, ret=75, lap=100)   # 0.55 galv edge flashings

# ---------------------------------------------------------------- insulation
SLAB = dict(L=1200, W=600, T=100)
Z_W0, Z_W1 = Z_S, Z_S + 200
Z_WALL = Z_P + TRACK["t"] + GASKET   # wall panels stand on the gasket in the track
