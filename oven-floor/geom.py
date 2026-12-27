"""Single source of design geometry for the oven floor platform (all mm).
x = along the oven from the door line (outside face of the front wall panel), positive into the oven.
y = across from the oven centreline.  z = up from the underside of the cross purlins (on their packs).
Every other script (drawings, parts database, model, cutting list, manual) reads from here.
"""
REV = "N"

# ---------------------------------------------------------------- the one section: C220 x 70 x 20 x 2.5 off the 400 x 2.5 coil
PD, PB, PL, PT = 220, 70, 20, 2.5     # depth, flange, lip, thickness (girth 220 + 2 x 70 + 2 x 20 = 400)
T_RAIL = T_STD = PT
HOLE, HOLE_IN = 18, 43                # punched web holes for M16: 18 diameter, 43 in from the top and the bottom
HOLE_CC = PD - 2 * HOLE_IN            # 134 between the pair

# ---------------------------------------------------------------- frame extents
X0, X1 = -700, 11300                 # rail purlin ends (12 000); the frame's front and rear
XT = -200                            # front edge of the insulated box (wall and edge purlins start here)
EDGE = 2175                          # half platform width (4350)
SHIM = 6                             # nominal steel pack under the cross purlins (no grout)
PACK_PLATES = (1.2, 2.5, 3)          # your own sheet, sheared from offcuts
PACK_MAX_PLATES = 6                  # at most 6 plates a pack, thickest on top
PACK_MIN, PACK_MAX = 2, 17           # every pack size from 2 to 17 can be made up

# ---------------------------------------------------------------- cross purlins (bottom layer), z = 0 on the packs
# All 21 identical: 4 206 long, punched at the same places (the pattern is symmetric, so C21 is just turned round).
# Their ends stop 2 short of the two base edge purlins (BEP), which run the full length down the outer edges.
# (web outer face x, flange direction in x).  C1 to C20 open toward the door, so every crossing cleat sits on the
# rear face of the web and the sliding bolts move away from the cleat's heel as the purlins grow.  C21 is turned,
# flush with the rear end, under the rear closer: the top purlins just rest on it (no cleats).
CPX = [-625, -100] + [535 + 600 * k for k in range(18)] + [11230]
CP_DIR = [-1] * 20 + [1]
BEP_W = EDGE - PB                     # base edge purlins: web outer face at y = -2105 / +2105, open side OUT,
BEP = [(-BEP_W, -1), (BEP_W, 1)]      # straight under the top edge purlins L1 / L8; x = X0 to X1 (12 000)
CP_HALF = BEP_W - 2                   # cross purlin ends stop 2 short of the base edge purlin webs (4 206 long)
EDGE_CL = dict(t=3, a=75, L=PD - 10, z0=5, g=45, zh=(HOLE_IN, PD - HOLE_IN))   # full-height edge bracket 75 x 75 x 3 x 210, folded in-house (5 clear top and
                                      # bottom): two M16 each leg, through both punched holes of each purlin
Z_C = PD                              # top of the cross purlins
Z_B = Z_C                             # (old name, same level)
FIXED_CPS = (0, 1)                    # C1 and C2: the fixed point (both cold, in front of the door line)
CLEATED_CPS = range(20)               # C1 to C20 carry crossing cleats; C21 none
STRIP_JOINT_CPS = (5, 10, 15)         # strip end joints on the middle of the C6, C11 and C16 flanges

# ---------------------------------------------------------------- top purlins: straight on the cross purlins, no plate between
Z_S = Z_C                            # underside of the top purlins (and of the noggins that hang flush with them)
Z_P = Z_S + PD                       # top of purlins
# (web y = outer face of the web, flange direction, x0, x1, role, thickness).  The edge purlins are turned (open side out)
# so every purlin has its web's outer face to a bay and takes the same cleat.
LONG = [(-2105, -1, XT, X1, "edge", PT), (-1950, 1, XT, X1, "wall", PT),
        (-1188, -1, X0, X1, "rail", PT), (-188, -1, X0, X1, "rail", PT),      # webs 12 inside the rail lines, so each rail line
        (188, 1, X0, X1, "rail", PT), (1188, 1, X0, X1, "rail", PT),          # lands on the flat of the top flange, past the bend
        (1950, -1, XT, X1, "wall", PT), (2105, 1, XT, X1, "edge", PT)]
WEBS = [l[0] for l in LONG]
RAIL_IN = 12                         # rail line to the purlin web's outer face
V_LANE, F_LANE = 200, 1200           # lane rails, measured to the RIGHT of the centreline looking in from the door (in line with the booth's oven lane)
LS = -1                              # in this model x runs into the oven and z up, so y grows to the LEFT looking in: the lane is on the -y side.
                                     # The booth's and the transfer car's packs count y to the right: their y = +200 is y = -200 here
V_LINE, F_LINE = LS * V_LANE, LS * F_LANE     # V rail over L4, flat rail over L3
VR = [V_LINE, F_LINE]

# ---------------------------------------------------------------- 1.2 strips: in the bays between the top purlins, on the cross purlins
SHEET_T = 1.2
Z_ST = Z_C + SHEET_T                 # top of the strips: the insulation sits on them
STRIP_SHEET = (1250, 3000)
STRIP_GAP = 2                        # strip edge to a purlin's lips, to a crossing cleat's leg B and to the front closer
STRIP_X0 = XT + PB + STRIP_GAP       # strips start 2 behind the front closer, on the C2 flange (x = -128), and run to X1

# ---------------------------------------------------------------- crossing cleats (one per crossing, C1 to C20)
# Angle in the corner between the cross purlin web (leg A) and the top purlin web (leg B), on the outer faces.
# Leg A is cut away above Z_C - 2 so the bay strip passes over it; the strip stops 2 clear of leg B.
CL = dict(t=3, a=75, H=160, z0=Z_C - 75, a_top=Z_C - 2, g=45)       # g: bolt gauge from the heel
CL_FIX = dict(b=75)                                                   # fixed: 75 x 75 x 3, round 18 holes
CL_SLIDE = dict(b=125, slot_w=28, c0=40, c1=90, cold=54)              # sliding: 125 x 75 x 3, 28 slot, bolt centres 40 to 90: 14 spare
                                                                      # toward the heel and 14 past the hot end at C20 for punching error
                                                                      # over 12 m (leg A is cut away below the washer, so 40 is clear)
Z_HA = Z_C - HOLE_IN                  # cleat to cross purlin: the cross purlin's upper hole
Z_HB = Z_S + HOLE_IN                  # cleat to top purlin: the top purlin's lower hole
SLEEVE_X = dict(od=26.9, id=20.5, L=4.5)   # 26.9 x 3.2 CHS, 1.5 longer than the 3 cleat leg: room for tolerance,
                                           # so the nut goes up tight on the sleeve and the cleat still slides
M16 = dict(r=8, head_r=13.86, head_h=10, nut_h=13, w_r=17, w_t=3, hw_r=25, hw_t=3)
BOLT_L = 35

def cross_hole_y(w, d):
    """y of the punched hole pair in the cross purlin web for the top purlin with web at w, flange direction d."""
    return w - d * CL["g"]

# No anchors: the floor and the oven on it stay put by their weight (friction on the packs).

ALPHA = 12e-6                        # steel, per degree
T_RUN, T_SET = 180, 10               # oven running temperature; the coldest bolting temperature (bolt up between 10 and 25 C)

# noggins: (web x = outer face, flange direction in x, first web index, last web index, name)
NOG = [(X0, 1, 2, 5, "apron front"), (-450, 1, 2, 5, "apron middle"), (XT, 1, 0, 7, "front closer"),
       (0, 1, 1, 6, "under front wall"),
       *[(xc - 35, 1, 2, 5, f"under cross rail {i + 1}") for i, xc in enumerate((2635, 5035, 7435, 9835))],
       (11100, -1, 1, 6, "under rear wall"), (X1, -1, 0, 7, "rear closer")]
NOG_ON_STRIP = (X1,)                 # the rear closer sits on the strips over C21, 1.2 above the purlin tops
NOG_PRESS = (0, 2600, 5000, 7400, 9800, 11100)               # these hang flush between cross purlins and push the strip under them down 1.2
COPE = dict(back=80, web=170)
NOG_CLEAT = dict(leg=50, t=3, L=150, gauge=32, zn=(35, 115), zp=(55, 95))   # one screw line per leg, 32 from the heel
STIFF = dict(leg=50, t=3, L=PD - 2 * PT - 1, y=(1400, 1500, 1600))  # door-post stiffeners inside the x = 0 noggins, both sides
BEAR = dict(leg=25, t=3, L=PD - 2 * PT - 1, zs=(330, 375, 420), zc=(60, 110, 160))   # bearing stiffeners at the front end: in each rail purlin over C1's web, in C1 under each rail web
SQUARE_TOL = 5                       # the two frame diagonals equal within this
LEVEL_TOL = 2                        # cross purlin tops: within +/- this over the 12 m
RAIL_LEVEL_TOL = 1.5                 # rail purlin tops: within +/- this of the level line at every crossing
REAR_FREE = 35                       # keep clear behind x = 11 300: the purlin ends, closer and rear flashing (its screw heads stand
                                     # 7 behind x = 11 300 cold) move out up to about 23 when hot

# ---------------------------------------------------------------- rails and floor (rev L)
# V rail on L5, bottom to top: 60 x 5 packer (two 2.5 strips from the coil, loose, held by the bolts), 100 x 10 base bar, 30 x 30 x 5 angle apex up.
# Flat rail on L6: a 28 x 18 channel folded from 3 mm sheet, legs down, then 50 x 10 flat bar, M10 countersunk bolts flush in its top: nothing beside it stands
# higher than the pans, so the racks' double flanges (10 deep, 25 to 87 off the rail line) pass clear.
RIVNUT_HEAD = 1.5
RIVNUT_HOLE = 13                     # M10 steel rivnut: drill 13 (check the maker's figure)
RIV_CLR = 20                         # holes in the packers: they drop over the rivnut heads
RUNNER = dict(w=60, t=5, y0=-4)      # V rail packer: 2 strips 60 x 2.5, 4 on the web side of the rail line to 56
BASE_W, BASE_T, BASE_Y0 = 100, 10, -22   # V rail base bar: 22 on the web side of the rail line to 78
BASE_BOLT_Y = 40                     # M10 bolt off the V rail line, on the purlin-flange side
HOT_SLOT = (30, 17)                  # hot base bars: slots along x round a 16 OD sleeve, except the middle bolt of each (fixed)
FIX_HOLE = 13                        # round holes: the middle (fixed) bolt of each hot bar and every cold bar bolt
SLEEVE = dict(od=16, id=11, L=14.5)  # stands on the rivnut head, through the packer and the slot, 1.0 proud of the bar
Z_PLB = Z_P + RUNNER["t"]            # underside of the V rail base bar
Z_PLT = Z_PLB + BASE_T               # top of the V rail base bar (455)
VLEG, VT = 30, 5                     # 30 x 30 x 5 angle, apex up
V_H = (VLEG + VT) * 0.5 ** 0.5       # 24.7 high on its inner toe corners
V_TOE_OUT = VLEG * 0.5 ** 0.5        # 21.2: leg tips
V_TOE_IN = (VLEG - VT) * 0.5 ** 0.5  # 17.7: inner toe corners, where it stands
Z_V = Z_PLT + V_H                    # apex, 479.7
XR_X = (2635, 5035, 7435, 9835)      # transfer car cross rails
XR_LANE = dict(w=60, t=5, y0=-1160, y1=1100, ys=(-1050, -900, -750, -600, -450, 0, 450, 600, 750, 900, 1050), sx=18, fixed=0)
XR = dict(XR_LANE, y0=-XR_LANE["y1"], y1=-XR_LANE["y0"], ys=tuple(-v for v in reversed(XR_LANE["ys"])))
V_GAP = 35                           # V rail, base bar and packer stop 35 either side of each cross rail centre
FRW, FRT = 50, 10                    # flat lane rail 50 x 10
FPK = dict(w=28, h=18, t=3, y0=-4)   # its channel, legs down: 4 on the web side of the rail line to 24, inside the rail's edge
F_BOLT_Y = 10                        # countersunk bolts off the flat rail line
F_BOLT_DX = 625                      # five a piece: middle fixed, the others at 625 and 1 250 each way in slots
F_SLOT = (19, 11)                    # countersunk slot: 4 travel each way
Z_F = Z_P + FPK["h"] + FRT           # top of the flat rail (468)
CARFIL = dict(L=62, dx=23.5, t=3, foot=56)  # the transfer car's own filler (car pack rev D), not a floor part: 62 long, on two 3 mm edges at 23.5 either side of the
                                     # cross rail's middle, 56 long across the oven, standing on the cross rail at the V rail line. It slides over the flat rail on the way
HOT0, HOT_RAIL1 = 12, 10790          # hot rails
HOT1 = HOT_RAIL1
COLD0, COLD1 = X0, -3                # cold rails on the apron
V_SEGS = [(HOT0 if i == 0 else XR_X[i - 1] + V_GAP, XR_X[i] - V_GAP if i < len(XR_X) else HOT_RAIL1) for i in range(len(XR_X) + 1)]
F_SEGS = [(12, 2632), (2640, 5220), (5228, 8005), (8013, 10790)]   # joint 1 sits midway between the two edges of the car's filler at cross rail 1
STOP = dict(a=150, b=75, t=10, x=10800, z0=312, z1=558, bx=(35, 115), bz=(345, 405), cut=Z_P + 6)   # end stop post: 150 x 75 x 10 angle on end, the
                                     # 150 leg bolted flat to the purlin web's outer face, the 75 leg across the wheel path (cut away below the pans)
PAN_T = 3
Z_PAN = Z_P + PAN_T
PAN_WEB = RAIL_IN - 4                 # web side of a lane rail: pan edge 4 on to the purlin, 4 clear of the packer
PAN_BUTT = 4                         # gap between pans that meet on a purlin flange
PANX0, PANX1 = -145, 11030           # front: 15 on the front closer's top flange, 10 to the chequer plate; rear: 18 to the rear wall track
PAN_X = [(PANX0, XR_X[0] - 33)] + [(a + 33, b - 33) for a, b in zip(XR_X, XR_X[1:])] + [(XR_X[-1] + 33, PANX1)]   # runs 2 to 4: pans stop at the cross rails
PAN_L, PAN_LAP = 2990, 50            # 2 990 pieces leave 10 trim on a 3 000 sheet
PAN_OUT = 1892                       # outer pan edge: upstand 1 889-1 892, 6 clear of the wall track leg
_m3, _m4, _m6 = -1188 - 35, -188 - 35, F_LANE + 26    # to the right: butt lines on the L6 and L5 flanges; the L3 flange beside the flat rail's packer
PANS_LANE = [(-PAN_OUT, _m3 - 2), (_m3 + 2, _m4 - 2), (_m4 + 2, V_LANE - PAN_WEB), (V_LANE + 60, F_LANE - PAN_WEB), (_m6 + 2, PAN_OUT)]
PANS = [(-b, -a) for a, b in reversed(PANS_LANE)]     # run 1 is the right-hand outer run, looking in
PAN_LAP_TRIM = 10                    # outer runs: the upper piece's last 50 is notched 10 in from the upstand face, so it clears the bend below
PAN_UP = 80
PAN_NOTCH = dict(x=60, y=1490)       # door-end outer pans: no pan at x < 60 for |y| > 1 490, clear of the front wall beside the doors
TCOVER = dict(x0=-195, x1=-5, y0=PAN_NOTCH["y"] + 2, y1=1946, t=6, sx=-165, sy=(1520, 1640, 1760, 1845), sa=(-165, -40), ya=1914)
                                     # threshold covers: 6 chequer over the wool in front of the wall beside the doors, level with
                                     # the apron, on the front closer's and the wall purlin's top flanges; 4 + 2 screws each
CHQ_LANE = [(-1188 - 67, _m4 - 2), PANS_LANE[2], PANS_LANE[3]]
CHQ = [(-b, -a) for a, b in reversed(CHQ_LANE)]      # apron plates, your 3 mm sheet
CHQ_T = 3
CHQ_X = (X0 + 3, -155)
CHQ_SCREW_X = (X0 + 40, -180)
CORNER = dict(x0=X0 + 5, x1=XT - 5, y0=1272, y1=2145, t=6,          # apron corner covers: 6 chequer at cross purlin level, both sides
              ledge=dict(y0=1290, y1=2100, leg=50, t=3, z_screw=245, y_screw=(1400, 1750, 2030)),   # 50 x 50 x 3 on the front closer
              sx=(X0 + 40, -480, -228), sy=(1450, 1950), sx_bep=(-550, -300))                   # plate screws: C1, middle (none), ledge

# ---------------------------------------------------------------- oven wall base (the floor's side of the interface)
TRACK = dict(t=1.2, inside=52, leg=40, cut0=55, cut1=11020, side_x1=11150, joint=5575)
# side tracks and their gasket run 50 past the rear wall (to x = 11 150), so the side panels stay on them whichever way the
# oven and floor move at the rear (oven ahead while heating, floor ahead while cooling); each side is 2 x 5 575, butted at x = 5 575
# folded U the wall panels stand in.  Side tracks: screwed to the wall purlins, panels loose in them (the floor slides
# under the side walls); inner leg cut away at x < 55 and x > 11 020 so the front and rear panels drop in.
# Front tracks: screwed to the x = 0 noggin and to the front panels (the oven's fixed point).
# Rear track: screwed to the rear panel only, loose on the x = 11 100 noggin flange (the floor slides under it).
GASKET = 3                           # 50 x 3 glass-fibre tape under every panel, inside the track
TRACK_F = dict(t=2.5, sy=(1550, 1700, 1840))  # front wall tracks S12f: 2.5 galv U, so their legs hold the walls' drag by bearing
DOOR_CLR = 10                        # door bottoms at least this above the rail apex
RISER_MAX = 190                      # step onto the apron: risers no higher
MOVE_MAX = 5                         # witness marks: more movement than this, stop and call the engineer
WALL = dict(side=(1900, 1950), side_x=(0, 11100), front=(0, 50), front_y=(1500, 1900), rear=(11050, 11100), H=2500)
Z_WALL = None                        # set below: underside of the wall panels
FLASH = dict(t=0.55, up=100, top=25, down=Z_P + 2, hem=10, ret=75, lap=100, down_r=Z_P - 6)   # 0.55 galv edge flashings, from the floor top
                                     # down to 2 below the base frame over both open sides (they never move); the rear one moves with the
                                     # hot purlins, so it stops 6 above the frame bottom: at least 8 clear of the slab on the thinnest pack

# ---------------------------------------------------------------- insulation
SLAB = dict(L=1200, W=600, T=100)    # layer 1
SLAB2 = dict(L=1200, W=600, T=120)   # layer 2: 120 thick, rasped flush with the purlin tops, so the pans lie on the wool
Z_W0, Z_W1 = Z_ST, Z_P               # insulation from the strips right up to the pans
Z_WALL = Z_P + TRACK["t"] + GASKET   # wall panels stand on the gasket in the track
Z_WALL_F = Z_P + TRACK_F["t"] + GASKET   # the front wall beside the doors stands in its 2.5 track, 1.3 higher


def nog_z(xw):
    """Underside of a noggin row: flush with the purlins, except the rear closer, which sits on the strips."""
    return Z_ST if xw in NOG_ON_STRIP else Z_S
