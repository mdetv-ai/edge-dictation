"""Oven floor platform - construction plan set (floor only), rev H.
Generates to-scale SVG drawings, the notes, levels and tables (plans.json, read by make_pdf.py, the manual and the web page),
the cutting-list CSV and parts.js.
All dimensions in mm. x = along the oven from the door line (outside face of the front wall panel), positive into the oven;
y = across from the oven centreline; z = up from the underside of the cross purlins on their packs.
Every number and count comes from geom.py and the parts model: parts.build(), parts.schedules(), parts.CONNS and parts.holds().
"""
import json, math, os, sys, csv, re, textwrap

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- geometry and model: shared with the parts database and the 3D model
from geom import *
import geom as _geom
import parts as _parts
_DB = _parts.build()
_SCHED = _parts.schedules(_DB)
_HOLDS = _parts.holds(_DB)
_RULES = _parts.site_rules()                               # (phase, text): printed in the notes, each under its phase
_KEY = [T["key"] for T in _DB.types]
PHASES = _parts.PHASES
PH = {T["key"]: T["ph"] for T in _DB.types}                # the phase each part type goes in
RAILS = VR
SEC = f"C{PD} × {PB} × {PL} × {PT:g}"                    # the one purlin section
_NS = {k: v for m in (_geom, _parts) for k, v in vars(m).items() if not k.startswith("_")}


def fill(s):
    """Model text with an f-string placeholder the model left unfilled ('{REAR_FREE}', '{GROW_END:.0f}') gets it filled from geom.py
    and parts.py, so a drawing never shows a brace. Once the model fills them itself this changes nothing."""
    def one(m):
        try:
            return format(eval(m.group(1), {"__builtins__": {}}, _NS), m.group(2) or "")
        except Exception:
            return m.group(0)
    return re.sub(r"\{([A-Za-z_][^{}:]*)(?::([^{}]*))?\}", one, str(s))


def n(k):
    """Model count of a part type."""
    return _DB.types[_DB.tix[k]]["count"] if k in _DB.tix else 0


def mk(k):
    return _DB.types[_DB.tix[k]]["mk"]


def of(*keys):
    """Every model part of these types."""
    return [p for p in _DB.parts if _KEY[p["t"]] in keys]


def sp(v, dp=None):
    """A number in the documents' style: spaced thousands and a real minus sign (12 000, −1 200, 221.2)."""
    if dp is None:
        dp = 0 if abs(v - round(v)) < 1e-6 else 1
    s = f"{abs(v):,.{dp}f}".replace(",", " ")
    return ("−" if v < 0 and s.strip("0. ") else "") + s


def pm(v):
    return "±" + sp(abs(v))


def seq(vals, last=" and "):
    vals = list(vals)
    return vals[0] if len(vals) == 1 else ", ".join(vals[:-1]) + last + vals[-1]


def cn(ks):
    """C numbers of cross purlin indices as a short range: C3 to C20, or C1 and C2."""
    ks = sorted(ks)
    if len(ks) > 2 and ks == list(range(ks[0], ks[-1] + 1)):
        return f"C{ks[0] + 1} to C{ks[-1] + 1}"
    return seq([f"C{k + 1}" for k in ks])


def ln(ls):
    """Top purlin lines (0-based) as L2 to L7, or L1 and L8."""
    ls = sorted(ls)
    if len(ls) > 2 and ls == list(range(ls[0], ls[-1] + 1)):
        return f"L{ls[0] + 1} to L{ls[-1] + 1}"
    return seq([f"L{i + 1}" for i in ls])


# ---------------------------------------------------------------- facts read back from the model
FIXED = cn(FIXED_CPS)
SLIDE_K = [k for k in CLEATED_CPS if k not in FIXED_CPS]
SLIDE = cn(SLIDE_K)
NOCLEAT = cn([k for k in range(len(CPX)) if k not in CLEATED_CPS])
ROLE_LINES = {r: [i for i, l in enumerate(LONG) if l[4] == r] for r in ("edge", "wall", "rail")}
EDGE_L = ln(ROLE_LINES["edge"])
PACK_Y = sorted({round((p["b"][0][2] + p["b"][0][3]) / 2, 2) for p in of("shim")})
PACK_XC, PACK_XE = {}, {}                                      # cross purlin index -> pack centre x: at the web crossings, under the base edge purlins
for p in of("shim"):
    m = re.search(r"C(\d+)", p["l"])
    (PACK_XE if "base edge" in p["l"] else PACK_XC)[int(m.group(1)) - 1] = round((p["b"][0][0] + p["b"][0][1]) / 2, 2)
PACK_YI = [y for y in PACK_Y if abs(y) < BEP_W]                # under the cross purlins, at the web crossings
PACK_YE = [y for y in PACK_Y if abs(y) >= BEP_W]               # under the base edge purlins
PACK_LINE = {}                                                 # pack line y -> the purlin it is under
for _y in PACK_Y:
    if abs(_y) >= BEP_W:
        PACK_LINE[_y] = f"B{1 if _y < 0 else 2}"
    else:
        PACK_LINE[_y] = "L" + str(min(range(len(LONG)), key=lambda i: abs(LONG[i][0] - _y)) + 1)


def _cleat_lines(k):
    return sorted(p["meta"]["li"] for p in of("xcf", "xcs") if p["meta"]["k"] == k)


FIX_AT = "; ".join(f"C{k + 1} under {ln(_cleat_lines(k))}" for k in FIXED_CPS)
STRIPS = sorted(_parts.strip_rows(), key=lambda r: r[0])
STRIP_W = [round(b - a, 1) for a, b, j in STRIPS]
JOINTS = sorted({round(b[1], 1) for p in of("strip") for b in p["b"][-1:]} - {X1})
STRIP_LENS = sorted({p["meta"]["L"] for p in of("strip")})
STRIP_FRONT_L = min(p["meta"]["L"] for p in of("strip"))
C2_BEAR = (CPX[1] - STRIP_X0) if CP_DIR[1] < 0 else (STRIP_X0 - CPX[1])   # strip bearing on the C2 flange
SS_CPS = sorted({int(re.search(r"C(\d+)", p["l"]).group(1)) - 1 for p in of("ss")})
DIPS = sorted({(round(b[0]), round(b[1])) for p in of("strip") for b in p["b"] if b[5] <= Z_C + 1e-6})
WEB_GAP = CL["t"] + STRIP_GAP                                  # strip edge to a web that carries a cleat
EPS_N = n("eps") // max(1, len(ROLE_LINES["edge"]))
SIDE_TSF_Y = sorted({abs(p["c"][0][2]) for p in of("tsf") if p["l"].startswith("Side")})
FL_SCREW_Z = sorted({round(p["c"][0][3], 1) for p in of("tsl") if p["l"].startswith(("Side flashing", "Apron flashing"))})
STOP_TOP = STOP["z1"]
DIAG = math.hypot(X1 - X0, 2 * BEP_W)                          # frame diagonal between the outer corners of the base edge purlin webs
WOOL_FLUSH = abs(Z_W1 - Z_P) < 0.05                            # the wool comes right up to the pans
WOOL_T = f"{SLAB['T']} + {SLAB2['T']}"                         # the two slab layers
FXS_N = n("fxs") // max(1, sum(1 for p in of("xcf")))          # fixed-crossing screws at each fixed crossing
FLR_BOT = Z_P - FLASH["down_r"]                                # bottom of the rear flashing above the frame bottom
TRK_FX0 = min(b[0] for p in of("trkf") for b in p["b"])            # outside face of the front wall track (S12f)
TRKF_T = TRACK_F["t"]                                          # the front wall track is thicker than the side and rear tracks
WALL_F_UP = Z_WALL_F - Z_WALL                                  # so the front wall stands this much higher than the side walls
FLS_BOT = Z_P - FLASH["down"]                                  # bottom of the side flashing (below the frame bottom)


def ph_name_n(ph):
    """'phase 4 (Strips, then bolt the top purlins down)' for a phase number (parts.PHASES)."""
    return f"phase {ph} ({PHASES[ph - 1]})"


def ph_name(key):
    """The same for the phase a part type goes in."""
    return ph_name_n(PH[key])


def PHU(key):
    """ph_name() with a capital, to start a sentence: 'Phase 3 (Top purlins on)'."""
    s = ph_name(key)
    return s[0].upper() + s[1:]


def _cut_x():
    """Section A-A: through a slotted hot base-plate bolt on a rail purlin, with a sliding crossing (not a strip joint) just in
    front of it, so the cut shows the cross purlin, its cleats and bolts, and a base-plate bolt on its sleeve."""
    xs = sorted({p["c"][0][1] for p in of("rns")})
    best = None
    for k in SLIDE_K:
        if k in STRIP_JOINT_CPS:
            continue
        xb = CPX[k] - CP_DIR[k] * CL_SLIDE["cold"]
        for x in xs:
            gap = x - xb
            if 30 <= gap <= 250 and (best is None or gap < best[0]):
                best = (gap, x, k)
    if best is None:
        k = SLIDE_K[len(SLIDE_K) // 2]
        return CPX[k] - CP_DIR[k] * (CL_SLIDE["c1"] + 20), k
    return best[1], best[2]


CUT_X, CUT_K = _cut_x()
CUT_DEPTH = CUT_X - (CPX[CUT_K] + CP_DIR[CUT_K] * PB) + 5      # back to the far side of the cross purlin's flanges

STYLE = """
.o{stroke:var(--ink);fill:none}.steel{fill:var(--steel);stroke:var(--ink)}.pur{fill:var(--steel2);stroke:var(--ink)}
.accent{fill:#f2c9c1;stroke:var(--ink)}.galv{fill:var(--galv);stroke:var(--ink)}.wool{fill:var(--wool);stroke:var(--ink)}.blk{fill:var(--board);stroke:var(--ink)}
.rail{fill:var(--accent);stroke:var(--ink)}.slab{fill:var(--slab);stroke:var(--ink)}.bg{fill:var(--card);stroke:var(--ink)}
.gh{fill:none;stroke:var(--ink);stroke-dasharray:6 4;opacity:.65}.hid{fill:none;stroke:var(--ink);stroke-dasharray:2 2;opacity:.7}
.cl{fill:none;stroke:var(--dim);stroke-dasharray:14 3 2 3;opacity:.8}
.dim{stroke:var(--dim);fill:none}.dt{fill:var(--dim);font-family:var(--mono)}.t{fill:var(--ink);font-family:var(--mono)}
.tb{fill:var(--ink);font-family:var(--mono);font-weight:700}.ta{fill:var(--accent);font-family:var(--mono);font-weight:700}
.bal{fill:var(--card);stroke:var(--ink)}
.bolt{fill:var(--ink);stroke:var(--card)}.pk{fill:var(--ink);fill-opacity:.3;stroke:var(--ink)}.dot{fill:var(--ink);stroke:none}
.soft{fill:var(--wool);fill-opacity:.5;stroke:var(--ink);stroke-dasharray:2 2}.sl{fill:var(--card);stroke:var(--accent)}
rect,line,path,polygon,polyline,circle{vector-effect:non-scaling-stroke;stroke-width:.7}
.k{stroke-width:1.4}.n{stroke-width:.4}
"""
PRINT_VARS = ":root{--ink:#111;--steel:#9aa3aa;--steel2:#cfd5d9;--galv:#e9edf0;--wool:#f3df9a;--board:#f6f1e4;--accent:#d2452a;--slab:#e2e2dc;--card:#fff;--dim:#1f5f86;--mono:'DejaVu Sans Mono','Liberation Mono',monospace}"
CHW = 0.602                                                    # DejaVu Sans Mono advance, in em


class D:
    """One drawing. sc = scale denominator; text sizes are given in paper mm."""
    def __init__(s, sc, mir=False):
        """mir: the drawing is set out in lane measurements (y to the right looking in, x to the right) and turned over left to
        right as it is drawn, so it shows the rail layer as it really stands, on the -y side of the model."""
        s.sc, s.e, s.mir = sc, [], mir

    def f(s, mm):
        return mm * s.sc

    def X(s, x):
        return -x if s.mir else x

    def rect(s, x0, y0, x1, y1, c):
        x0, x1 = s.X(x0), s.X(x1)
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
        s.e.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1-x0:.1f}" height="{y1-y0:.1f}" class="{c}"/>')

    def poly(s, pts, c, closed=True):
        s.e.append(f'<{"polygon" if closed else "polyline"} points="{" ".join(f"{s.X(x):.1f},{y:.1f}" for x, y in pts)}" class="{c}"/>')

    def line(s, x0, y0, x1, y1, c="o"):
        s.e.append(f'<line x1="{s.X(x0):.1f}" y1="{y0:.1f}" x2="{s.X(x1):.1f}" y2="{y1:.1f}" class="{c}"/>')

    def circ(s, x, y, r, c="o"):
        s.e.append(f'<circle cx="{s.X(x):.1f}" cy="{y:.1f}" r="{r:.1f}" class="{c}"/>')

    def obround(s, x0, y0, x1, y1, c):
        x0, x1 = s.X(x0), s.X(x1)
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
        r = min(x1 - x0, y1 - y0) / 2
        s.e.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1-x0:.1f}" height="{y1-y0:.1f}" rx="{r:.1f}" class="{c}"/>')

    def text(s, x, y, txt, mm=2.5, c="t", a="start", rot=None):
        if s.mir:
            a = {"start": "end", "end": "start"}.get(a, a)
            x = -x - (s.f(1.6) if rot is not None else 0)
        r = f' transform="rotate({rot} {x:.1f} {y:.1f})"' if rot is not None else ""
        s.e.append(f'<text x="{x:.1f}" y="{y:.1f}" class="{c}" font-size="{s.f(mm):.1f}" text-anchor="{a}" stroke="var(--card)" stroke-width="{s.f(0.3):.1f}" stroke-linejoin="round" paint-order="stroke"{r}>{str(txt).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")}</text>')

    def tw(s, txt, mm):
        """Width of a text in drawing units."""
        return len(str(txt)) * CHW * s.f(mm)

    def para(s, x, y, txt, wmm, mm=2.0, c="t", lh=1.32):
        """Text wrapped to wmm paper mm wide ('|' starts a new line); returns the y under it."""
        cpl = max(8, int(wmm / (CHW * mm)))
        lines = []
        for block in txt.split("|"):
            lines += textwrap.wrap(block, cpl) or [""]
        for i, l in enumerate(lines):
            s.text(x, y + i * s.f(mm * lh), l, mm, c)
        return y + len(lines) * s.f(mm * lh)

    def hdim(s, x0, x1, y, txt=None, mm=2.3, ext=None, tx=None, out=1):
        """out: where the text goes when it does not fit between the ticks (1 = right, -1 = left)."""
        t = s.f(0.9)
        txt = txt if txt is not None else sp(abs(x1 - x0))
        s.line(x0, y, x1, y, "dim n")
        for x in (x0, x1):
            s.line(x - t, y + t, x + t, y - t, "dim")
            if ext is not None:
                s.line(x, ext, x, y, "dim n")
        if tx is None:
            tx = (x0 + x1) / 2
            room = abs(x1 - x0) - s.tw(txt, mm) - s.f(1.6)
            if room < 0:                                      # too tight: put the text just outside
                tx = (max(x0, x1) + s.f(1) + s.tw(txt, mm) / 2) if out > 0 else (min(x0, x1) - s.f(1) - s.tw(txt, mm) / 2)
        s.text(tx, y - s.f(0.8), txt, mm, "dt", "middle")

    def vdim(s, x, y0, y1, txt=None, mm=2.3, ext=None, ty=None, out=-1):
        """out: where the text goes when it does not fit between the ticks (-1 = above, 1 = below)."""
        t = s.f(0.9)
        txt = txt if txt is not None else sp(abs(y1 - y0))
        s.line(x, y0, x, y1, "dim n")
        for y in (y0, y1):
            s.line(x - t, y + t, x + t, y - t, "dim")
            if ext is not None:
                s.line(ext, y, x, y, "dim n")
        if ty is None:
            ty = (y0 + y1) / 2
            room = abs(y1 - y0) - s.tw(txt, mm) - s.f(1.6)
            if room < 0:
                ty = (min(y0, y1) - s.f(1) - s.tw(txt, mm) / 2) if out < 0 else (max(y0, y1) + s.f(1) + s.tw(txt, mm) / 2)
        s.text(x - s.f(0.8), ty, txt, mm, "dt", "middle", rot=-90)

    def chain_h(s, xs, y, mm=2.3, ext=None, merge=True):
        spans = chain(xs, merge)
        for i, (a, b, t) in enumerate(spans):
            s.hdim(a, b, y, t, mm, ext, out=-1 if i == 0 and len(spans) > 1 else 1)

    def chain_v(s, x, ys, mm=2.3, ext=None, merge=True):
        """A chain of vertical dimensions down the drawing (ys in drawing units, top first)."""
        spans = chain(ys, merge)
        for i, (a, b, t) in enumerate(spans):
            s.vdim(x, a, b, t, mm, ext, out=1 if i == len(spans) - 1 and len(spans) > 1 else -1)

    def lead(s, px, py, tx, ty, txt, mm=2.5, a="start", c="t"):
        s.line(px, py, tx, ty, "o n"); s.circ(px, py, s.f(0.35), "steel")
        lines = txt.split("|")
        for i, l in enumerate(lines):
            s.text(tx + (s.f(0.8) if a == "start" else -s.f(0.8)), ty + s.f(0.9) + i * s.f(mm * 1.25), l, mm, c, a)

    def arrow(s, x, y, dx, dy, size=1.2, c="dot"):
        """A small solid arrow head at (x, y) pointing along (dx, dy); size in paper mm."""
        L = math.hypot(dx, dy) or 1
        ux, uy = dx / L, dy / L
        a, w = s.f(size), s.f(size * 0.45)
        s.poly([(x, y), (x - ux * a - uy * w, y - uy * a + ux * w), (x - ux * a + uy * w, y - uy * a - ux * w)], c)

    def svg(s, vb, title):
        x0, y0, w, h = vb
        if s.mir:
            vb = (-(x0 + w), y0, w, h)
        return {"vb": vb, "sc": s.sc, "title": title, "wmm": w / s.sc, "hmm": h / s.sc,
                "body": "\n".join(s.e)}


def chain(xs, merge=True):
    """Spans between successive positions, runs of equal spans merged: [(a, b, text)]."""
    out, i = [], 0
    while i < len(xs) - 1:
        s_ = xs[i + 1] - xs[i]
        j = i + 1
        while merge and j < len(xs) - 1 and abs((xs[j + 1] - xs[j]) - s_) < 1e-6:
            j += 1
        c = j - i
        out.append((xs[i], xs[j], sp(s_) if c == 1 else f"{c} × {sp(s_)} = {sp(xs[j] - xs[i])}"))
        i = j
    return out



def wrap(t, chars):
    """'|' line breaks added so no line is longer than chars (existing '|' breaks kept)."""
    return "|".join(l for block in t.split("|") for l in (textwrap.wrap(block, chars) or [""]))


def band(d, items, y, x0, x1, chars, mm=2.1):
    """Leader labels side by side in a band under a plan (y = top of the band), in the order of their targets left
    to right, spread evenly between x0 and x1 (items: (px, py, text))."""
    items = sorted(((px, py, wrap(t, chars)) for px, py, t in items), key=lambda it: it[0])
    ws = [max(d.tw(l, mm) for l in t.split("|")) + d.f(1) for _, _, t in items]
    gap = ((x1 - x0) - sum(ws)) / max(1, len(items) - 1)
    x = x0
    for (px, py, t), w in zip(items, ws):
        d.lead(px, py, x, y, t, mm)
        x += w + gap


def stack(d, items, R, mm=2.2, a="start", top=None, bottom=None, gap=0.8, chars=None):
    """Leader labels in a column at x = R: each as near the height of what it points at as it can go, in that order,
    never overlapping (items: (px, py, text); '|' breaks a line)."""
    items = sorted(((px, py, wrap(t, chars) if chars else t) for px, py, t in items), key=lambda it: it[1])
    lh = d.f(mm * 1.25)
    hs = [lh * (t.count("|") + 1) for _, _, t in items]
    ys, y = [], (top if top is not None else -1e12)
    for (px, py, t), h in zip(items, hs):
        y0 = max(py - lh / 2, y)
        ys.append(y0)
        y = y0 + h + d.f(gap)
    if bottom is not None and y - d.f(gap) > bottom:
        end = bottom
        for i in range(len(ys) - 1, -1, -1):
            ys[i] = min(ys[i], end - hs[i])
            end = ys[i] - d.f(gap)
    for (px, py, t), ty in zip(items, ys):
        d.lead(px, py, R, ty, t, mm, a)

def render(d, cls="", style_attr=""):
    x0, y0, w, h = d["vb"]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" class="pl {cls}" '
            f'{style_attr} role="img" aria-label="{d["title"]}"><title>{d["title"]}</title>{d["body"]}</svg>')


# ---------------------------------------------------------------- sections drawn straight from the model's parts
STY = dict(slab="slab", cp="pur", bep="pur", ecl="rail", shim="pk", xcf="rail", xcs="rail", bsc="rail", bsl="rail", lp="steel",
           wp="steel", ep="steel", strip="galv", nog="pur", ncl="rail", stf="rail", soft="soft", wool1="wool", wool2="wool",
           pan="galv", pann="galv", bp="steel", run="steel", vr="rail", stop="steel", bpc="steel", runc="steel", vrc="rail", fr="rail", frc="rail", fch="steel", fchc="steel", xr="steel", fil="accent",
           chq="pur", tcv="pur", cpc="pur", cpl="rail", trk="galv", trkf="galv", gsk="blk", fls="galv", fla="galv", flr="galv",
           panel="gh", outer="gh")
BOLTS = {"ecb", "cb", "pb", "pbw", "fxs", "slv", "eps", "bscs", "bsls", "ss", "ns", "ns3", "nso", "nps", "rn", "rns", "rnc", "cs",
         "tcs", "cpcs", "cpls", "tsf", "tsfa", "tsl", "frb", "frbc", "xrs", "stb"}
SKIP = {"cslot", "pslot", "weld"}
PRIO = dict(slab=0, panel=9, outer=9)
NOHEAVY = {"gh", "wool", "soft", "slab", "bolt", "pk", "blk"}


def _prims(p):
    for b in p["b"]:
        if b[6] in ("hole", "weld"):
            continue
        yield "box", (b[0], b[1]), (b[2], b[3]), (b[4], b[5]), None
    for c in p["c"]:
        a_, cx, cy, cz, r, L = c[:6]
        e = {"x": r, "y": r, "z": r}
        e[a_] = L / 2
        yield "cyl", (cx - e["x"], cx + e["x"]), (cy - e["y"], cy + e["y"]), (cz - e["z"], cz + e["z"]), (a_, r)
    for pr in p["p"]:
        ys = [q[0] for q in pr["poly"]]; zs = [q[1] for q in pr["poly"]]
        yield "prism", (pr["x0"], pr["x1"]), (min(ys), max(ys)), (min(zs), max(zs)), pr["poly"]


_MIR = []


def _mirrored():
    """The model's parts in lane measurements (y turned over), for the mirrored drawings."""
    if not _MIR:
        for p in _DB.parts:
            _MIR.append(dict(p, b=[[b[0], b[1], -b[3], -b[2]] + list(b[4:]) for b in p["b"]], c=[[c[0], c[1], -c[2]] + list(c[3:]) for c in p["c"]],
                             p=[dict(pr, poly=[(-y, z) for y, z in pr["poly"]]) for pr in p["p"]]))
    return _MIR


def lane_ln(ls):
    """The L numbers, on the rail side, of the lines a mirrored drawing is set out on."""
    return ln([len(LONG) - 1 - i for i in ls])


def proj(d, view, cut, depth, win, keys=None, skip=(), over=None):
    """Draw the model's parts in section, clipped to win = (h0, h1, v0, v1) in model mm.
    'yz': looking toward the door (-x), y to the right: what lies up to `depth` beyond the plane x = cut.
    'xz': looking toward +y, x to the right: what lies up to `depth` beyond the plane y = cut.
    On a mirrored drawing cut and win are lane measurements: 'xz' then looks toward -y with x to the left.
    Parts the plane cuts get a heavy outline; nearer parts are drawn over farther ones."""
    h0w, h1w, v0w, v1w = win
    items = []
    for p in (_mirrored() if d.mir else _DB.parts):
        k = _KEY[p["t"]]
        if k in SKIP or k in skip or (keys is not None and k not in keys):
            continue
        cls = (over or {}).get(k) or ("bolt" if k in BOLTS else STY.get(k, "steel"))
        pr = PRIO.get(k, 2 if k in BOLTS else 1)
        for kind, X, Y, Z, extra in _prims(p):
            if view == "yz":
                lo, hi = X
                if not (lo < cut - 1e-6 and hi > cut - depth):
                    continue
                near, iscut, H, V = min(hi, cut), hi > cut + 1e-6, Y, Z
                end_on = kind == "cyl" and extra[0] == "x"
            else:
                lo, hi = Y
                if not (hi > cut + 1e-6 and lo < cut + depth):
                    continue
                near, iscut, H, V = -max(lo, cut), lo < cut - 1e-6, X, Z
                end_on = kind == "cyl" and extra[0] == "y"
            h0, h1, v0, v1 = max(H[0], h0w), min(H[1], h1w), max(V[0], v0w), min(V[1], v1w)
            if h1 <= h0 or v1 <= v0:
                continue
            c = cls + (" k" if iscut and cls not in NOHEAVY else "")
            if end_on:
                hc, vc = (H[0] + H[1]) / 2, (V[0] + V[1]) / 2
                if not (h0w <= hc <= h1w and v0w <= vc <= v1w):
                    continue
                el = f'<circle cx="{d.X(hc):.1f}" cy="{-vc:.1f}" r="{extra[1]:.1f}" class="{c}"/>'
            elif kind == "prism" and view == "yz":
                el = f'<polygon points="{" ".join(f"{d.X(y):.1f},{-z:.1f}" for y, z in extra)}" class="{c}"/>'
            else:
                el = f'<rect x="{min(d.X(h0), d.X(h1)):.1f}" y="{-v1:.1f}" width="{h1 - h0:.1f}" height="{v1 - v0:.1f}" class="{c}"/>'
            items.append((round(near, 3), pr, len(items), el))
    items.sort()
    d.e += [el for *_, el in items]


def Zs(z):
    return -z


def first(key, pred=lambda p: True):
    return next(p for p in of(key) if pred(p))


def cpts(b, h, t, lip, d=1):
    return [(0, 0), (b * d, 0), (b * d, lip), ((b - t) * d, lip), ((b - t) * d, t), (t * d, t), (t * d, h - t), ((b - t) * d, h - t),
            ((b - t) * d, h - lip), (b * d, h - lip), (b * d, h), (0, h)]


def vrail(c, base, zf):
    """V rail outline, apex up, square-cut toes standing on the inner toe corners.  zf(h) maps a height above
    the plate (mm) to drawing units; c is the rail line."""
    h, o, i_ = Z_V - Z_PLT, V_TOE_OUT, V_TOE_IN
    return [(c - o, zf(h - o)), (c, zf(h)), (c + o, zf(h - o)), (c + i_, zf(0)), (c, zf(h - VT * 2 ** 0.5)), (c - i_, zf(0))]


def _pan_pieces():
    out, a = [], PANX0
    while True:
        b = min(a + PAN_L, PANX1)
        out.append((a, b))
        if b >= PANX1:
            return out
        a = b - PAN_LAP


# ---------------------------------------------------------------- plans (x right, y up -> svg y = -y)
def plan_base(d, outline=True):
    if outline:
        d.rect(WALL["side_x"][0], -WALL["side"][1], WALL["side_x"][1], WALL["side"][1], "gh")
    d.line(X0 - d.f(6), 0, X1 + d.f(6), 0, "cl n")


def cp_labels(d, y, arrows=None):
    """C1 ... C21 over each cross purlin; arrows (a y) mark which way its flanges point."""
    for k, (xw, dd) in enumerate(zip(CPX, CP_DIR)):
        xm = xw + dd * PB / 2
        d.text(xm, y, f"C{k + 1}", 1.9, "tb", "middle")
        if arrows is not None:
            d.arrow(xw + dd * PB + dd * d.f(1.4), arrows, dd, 0, 1.1)
            d.line(xw, arrows, xw + dd * PB + dd * d.f(0.4), arrows, "o")


def section_mark(d, x, y0, y1, label, toward=-1):
    """Cut line at x from y0 to y1 (plan y), arrows pointing along x (toward = -1: looking toward the door)."""
    d.line(x, -y0, x, -y1, "cl k")
    for y in (y0, y1):
        d.arrow(x + toward * d.f(3.2), -y, toward, 0, 1.6)
        d.line(x, -y, x + toward * d.f(2.2), -y, "o k")
        d.text(x + toward * d.f(5.2), -y + d.f(1.0), label, 3.2, "tb", "middle")


def plan_frame():
    d = D(40)
    plan_base(d, False)
    for j, (we, de) in enumerate(BEP):                         # base edge purlins B1, B2: web (heavy) and lip lines
        a, b = sorted((we, we + de * PB))
        d.rect(X0, -a, X1, -b, "pur")
        d.line(X0, -we, X1, -we, "o k")
        d.line(X0, -(we + de * (PB - PT)), X1, -(we + de * (PB - PT)), "o n")
        d.text(X1 + d.f(1.2), -(we + de * PB / 2) + d.f(0.7), f"B{j + 1}", 2.0, "tb")
    for k, (xw, dd) in enumerate(zip(CPX, CP_DIR)):            # cross purlins: web (heavy), flange tips
        a, b = sorted((xw, xw + dd * PB))
        d.rect(a, -CP_HALF, b, CP_HALF, "pur")
        d.line(xw, -CP_HALF, xw, CP_HALF, "o k")
        d.line(xw + dd * (PB - PT), -CP_HALF, xw + dd * (PB - PT), CP_HALF, "o n")
    for p in of("ecl"):
        for b in p["b"]:
            d.rect(b[0], -b[2], b[1], -b[3], "rail")
    for p in of("shim"):
        b = p["b"][0]
        d.rect(b[0], -b[2], b[1], -b[3], "pk")
    d.line(0, -EDGE - d.f(3), 0, EDGE + d.f(3), "cl")
    d.text(d.f(0.9), EDGE + d.f(6.6), "DOOR LINE x = 0", 2.0, "ta")
    cp_labels(d, -EDGE - d.f(1.6), EDGE + d.f(2.2))
    top = -EDGE - d.f(8)
    d.chain_h([X0] + CPX + [X1], top, 2.1, ext=-EDGE)
    d.hdim(X0, X1, top - d.f(6), f"{sp(X1 - X0)} BASE EDGE PURLINS B1, B2", 2.2)
    r = X1 + d.f(7)
    d.vdim(r, -CP_HALF, CP_HALF, f"{sp(2 * CP_HALF)} CROSS PURLINS", 2.1, ext=X1)
    d.vdim(r + d.f(6), -BEP_W, BEP_W, f"{sp(2 * BEP_W)} WEBS OF B1, B2", 2.1, ext=X1)
    d.vdim(r + d.f(12), -EDGE, EDGE, f"{sp(2 * EDGE)} PLATFORM", 2.1, ext=X1)
    lx = X0 - d.f(4)
    d.chain_v(lx, sorted(-y for y in PACK_Y), 1.8, ext=X0 - d.f(1), merge=False)
    d.text(lx - d.f(4.4), 0, "PACK CENTRES", 2.0, "dt", "middle", rot=-90)
    d.text(lx - d.f(8.8), 0, "DOOR END", 2.6, "tb", "middle", rot=-90)
    d.lead(CPX[1] + CP_DIR[1] * PB / 2, -1500, 250, -1640, f"{FIXED}: the fixed point|(fixed crossing cleats, sheet 04)", 2.1)
    kb = len(CPX) // 2 + 1
    br = first("ecl", lambda p: f"C{kb + 1}," in p["l"] and "right" in p["l"])["b"][0]
    kp = 5
    we, de = BEP[0]
    y0 = EDGE + d.f(10)
    band(d, [(CPX[2], 1650,
              f"Cross purlins {mk('cp')}, {SEC} × {sp(2 * CP_HALF)}, {n('cp')} off, all punched the same (sheet 08). "
              f"Heavy line = web (outer face); arrows = the way the flanges point. C{len(CPX)} is turned round, flush with the rear end. "
              f"Ends {sp(BEP_W - CP_HALF)} short of the base edge purlin webs."),
             (PACK_XC[kp], -PACK_YI[0],
              f"Steel packs F7, {PACK_SZ} × {PACK_SZ} (dark squares), {n('shim')} off: {len(PACK_YI)} under each cross purlin, "
              f"centred where its web crosses a top purlin web: chalk both web lines on the slab. {PACK_EDGE} under each base edge "
              f"purlin at every cross purlin, on the same web line, flush with the platform edge. Level all {n('shim')} spots first "
              f"(table below, note {note_no('Slab survey')}, hold point {hp('slab')})."),
             ((br[0] + br[1]) / 2, -(br[2] + br[3]) / 2,
              f"Edge brackets {mk('ecl')} (red), {EDGE_CL['a']} × {EDGE_CL['a']} × {EDGE_CL['t']} × {EDGE_CL['L']}, {n('ecl')} off: "
              f"one in each corner, on the outer faces of both webs. {n('ecb')} M16 × {BOLT_L} (F1), {ECB_LEG} through each web's "
              f"punched pair: nuts inside the C and on the base edge purlin's open side. All tight."),
             (9600, -(we + de * PB / 2),
              f"Base edge purlins {mk('bep')} (B1, B2), {SEC} × {sp(X1 - X0)}: web (outer face) at y = {pm(abs(we))}, open side "
              f"out, flange tips flush with the platform edge. The edge purlins {EDGE_L} sit straight on them (sheet 04).")],
         y0, X0 - d.f(16), X1 + d.f(24), 64, 2.1)
    return d.svg((X0 - d.f(22), -EDGE - d.f(20), (X1 - X0) + d.f(48), 2 * EDGE + d.f(20) + d.f(10) + d.f(18)), "Base frame plan")


def plan_strips():
    d = D(40)
    plan_base(d, False)
    for w, dr, xa, xb, nm, t in LONG:                           # top purlins, down before the strips
        a, b = sorted((w, w + dr * PB))
        d.rect(xa, -a, xb, -b, "pur"); d.line(xa, -w, xb, -w, "o k")
    for p in of("strip"):
        bs = p["b"]
        xa, xe, ya, ye = min(b[0] for b in bs), max(b[1] for b in bs), bs[0][2], bs[0][3]
        d.rect(xa, -ya, xe, -ye, "galv")
        for b in bs:
            if b[5] <= Z_C + 1e-6:                               # pressed down under a flush noggin
                d.rect(b[0], -b[2], b[1], -b[3], "blk")
    for xw, dd in zip(CPX, CP_DIR):                             # cross purlin flanges under the strips
        for x in (xw, xw + dd * PB):
            d.line(x, -CP_HALF, x, CP_HALF, "hid n")
    for p in of("xcf", "xcs"):                                  # crossing cleats beside the webs
        for b in p["b"][1:]:
            d.rect(b[0], -b[2], b[1], -b[3], "rail n")
    for g in _parts.nog_pieces():
        if g["xw"] in NOG_PRESS + NOG_ON_STRIP + (XT,):
            d.rect(g["xw"], -g["ya"], g["xw"] + g["fd"] * PB, -g["yb"], "gh")
    for x in JOINTS:
        for a, b, j in STRIPS:
            d.line(x, -a, x, -b, "o k")
    for p in of("ss"):
        c = p["c"][0]
        d.circ(c[1], -c[2], d.f(0.32), "dot")
    cp_labels(d, -EDGE - d.f(1.6))
    top = -EDGE - d.f(7)
    xs = [STRIP_X0] + JOINTS + [X1]
    for a, b in zip(xs[:-1], xs[1:]):
        d.hdim(a, b, top, f"{sp(b - a)} STRIP", 2.2, ext=-EDGE)
    d.hdim(STRIP_X0, 0, top - d.f(6), sp(-STRIP_X0), 2.0, ext=-EDGE)
    d.hdim(0, X1, top - d.f(6), f"{sp(X1)} DOOR LINE TO THE REAR END", 2.2)
    r = X1 + d.f(6)
    for (a, b, j), w in zip(STRIPS, STRIP_W):
        d.vdim(r, -a, -b, sp(w), 1.9, ext=X1)
    d.text(r + d.f(4.5), 0, "STRIP WIDTHS", 2.1, "dt", "middle", rot=-90)
    for i, w in enumerate(WEBS):
        d.text(X1 + d.f(17), -w + d.f(0.7), f"L{i + 1}", 2.0, "tb")
    def mid(j):
        a, b, _ = STRIPS[j]
        return -(a + b) / 2
    d.lead(1300, mid(2), 1600, mid(2) - 160,
           f"{SHEET_T:g} galv strips {mk('strip')}: {n('strip')} pieces, {len(STRIPS)} bays across, laid on the cross purlin|"
           f"flanges after the top purlins (phase 4). No holes, no notches.|"
           f"Cut from {_SCHED['strip_sheets']} sheets {sp(STRIP_SHEET[0])} × {sp(STRIP_SHEET[1])} (below)", 2.1)
    d.lead(JOINTS[1], mid(4), JOINTS[1] + 250, mid(4) - 150,
           f"End joints butt on the middle of the|{seq([f'C{k + 1}' for k in STRIP_JOINT_CPS])} flanges (x = {seq([sp(x) for x in JOINTS])}):|"
           f"a screw row {SS_ROW} each side", 2.1)
    d.lead(STRIP_X0, mid(1), 350, mid(1) - 120,
           f"Strips start at x = {sp(STRIP_X0)}, {STRIP_GAP} behind|the front closer: {sp(C2_BEAR)} on the C2 flange", 2.1)
    p = next(p for p in of("ss") if p["l"] == "Strip screw on C9" and p["c"][0][2] > 1300)
    d.lead(p["c"][0][1], -p["c"][0][2], 3700, mid(5) - 170,
           f"Screws {mk('ss')} {SS_NAME} (dots), {n('ss')}: into the cross purlin|flanges on {cn(SS_CPS)}, at most {SS_PITCH} apart across each "
           f"strip,|{SS_PITCH_FIX} or closer on {SS_FIX_CP}; none under the noggins", 2.1)
    order = _lay_order()                                       # lay the strips from the middle bay outward (site rule)
    xo = (CPX[15] + CPX[16]) / 2                                # mid-bay between C16 and C17, clear of the other labels
    for (a, b, j), k in zip(STRIPS, order):
        ym = -(a + b) / 2
        r_ = min(d.f(1.9), abs(b - a) / 2 - 8)
        d.circ(xo, ym, r_, "bg k")
        d.text(xo, ym + r_ * 0.36, str(k), r_ / d.sc * 1.05, "ta", "middle")
    jm = order.index(1)
    d.lead(xo - d.f(1.9), mid(jm), xo - 330, mid(jm) - 40,
           f"Lay order {', '.join(str(k) for k in sorted(set(order)))}: from the middle bay outward,|kneeling on crawl boards "
           f"(site rule, phase {PH['strip']})", 2.1, "end")
    xd0, xd1 = DIPS[0]
    d.lead((xd0 + xd1) / 2, mid(5) + 150, 250, mid(5) + 60,
           f"Shaded: pressed down {SHEET_T:g} under the|flush noggins (dashed) at x = {seq([sp(x) for x in NOG_PRESS])}", 2.1)
    d.lead(X1 - 40, mid(2), X1 - 380, mid(2) + 120, f"Rear closer (dashed) sits on the|strips over C{len(CPX)}, {SHEET_T:g} proud", 2.1, "end")
    d.lead(7000, mid(1) + 150, 6900, mid(1) - 60,
           f"Strip edges: {STRIP_GAP} from a purlin's lips, {sp(WEB_GAP)} from a web with cleats|"
           f"({CL['t']} cleat + {STRIP_GAP}), and at the cross purlin ends (y = {pm(CP_HALF)}) beside {EDGE_L}", 2.1, "end")
    return d.svg((X0 - d.f(3), -EDGE - d.f(19), (X1 - X0) + d.f(31), 2 * EDGE + d.f(24)), "Strip layout plan")


def _lay_order():
    """Lay order of the strip bays (STRIPS order): 1 for the middle bay, then outward (the phase 4 site rule)."""
    m = min(range(len(STRIPS)), key=lambda j: abs((STRIPS[j][0] + STRIPS[j][1]) / 2))
    return [abs(j - m) + 1 for j in range(len(STRIPS))]


def strip_nest():
    """How the strips come out of the sheets: the model's strip pieces nested by parts.nest_sheets, identical sheets grouped."""
    pieces = [(p["meta"]["w"], p["meta"]["L"]) for p in of("strip")]
    bins = _parts.nest_sheets(pieces, *STRIP_SHEET)
    groups = {}
    for free, items in bins:
        key = tuple(sorted(items, reverse=True))
        groups[key] = groups.get(key, 0) + 1
    W_, L_ = STRIP_SHEET
    d = D(50)
    cols = 4
    gx, gy = L_ + d.f(16), W_ + d.f(13)
    order = sorted(groups.items(), key=lambda kv: (-kv[0][0][0], -len(kv[0]), -kv[0][0][1]))
    k_ = 0
    for i, (items, q) in enumerate(order):
        x0, y0 = (i % cols) * gx, (i // cols) * gy
        d.rect(x0, y0, x0 + L_, y0 + W_, "gh")
        y = y0
        for (w, L) in items:
            d.rect(x0, y, x0 + L, y + w, "galv")
            d.text(x0 + L / 2, y + w / 2 + d.f(0.65), f"{sp(w)} × {sp(L)}", 1.8, "t", "middle")
            y += w + _parts.KERF
        if y0 + W_ - y > d.f(4):
            d.text(x0 + L_ / 2, (y + y0 + W_) / 2 + d.f(0.65), "offcut", 1.8, "t", "middle")
        lab = f"sheet {k_ + 1}" if q == 1 else f"sheets {k_ + 1} to {k_ + q}"
        d.text(x0, y0 - d.f(1.4), f"{lab}: {q} × {sp(W_)} × {sp(L_)}", 2.0, "tb")
        k_ += q
    rows = (len(order) + cols - 1) // cols
    return d.svg((-d.f(2), -d.f(6), cols * gx - d.f(12), rows * gy - d.f(4)), "Strip cutting plan")


def strip_bays():
    """Which bays each strip width goes in, from the model."""
    by = {}
    for p in of("strip"):
        j = p["meta"]["row"]
        by.setdefault(p["meta"]["w"], set()).add(f"L{STRIPS[j][2] + 1}–L{STRIPS[j][2] + 2}")
    return "; ".join(f"{sp(w)} in {seq(sorted(v))}" for w, v in sorted(by.items(), key=lambda kv: -kv[0]))


def plan_purlins():
    d = D(40)
    plan_base(d, True)
    for x, dd in zip(CPX, CP_DIR):                              # cross purlins under (dashed)
        for xx in (x, x + dd * PB):
            d.line(xx, -CP_HALF, xx, CP_HALF, "hid n")
    for w, dr, xa, xb, nm, t in LONG:
        a, b = sorted((w, w + dr * PB))
        d.rect(xa, -a, xb, -b, "pur"); d.line(xa, -w, xb, -w, "o k")
        d.line(xa, -(w + dr * (PB - PT)), xb, -(w + dr * (PB - PT)), "o n")
    for g in _parts.nog_pieces():
        x, fd = g["xw"], g["fd"]
        d.rect(x, -g["ya"], x + fd * PB, -g["yb"], "steel"); d.line(x, -g["ya"], x, -g["yb"], "o k")
    for p in of("stf"):
        for b in p["b"]:
            d.rect(b[0], -b[2], b[1], -b[3], "rail n")
    for p in of("xcf", "xcs"):                                  # cleats: the angle's footprint; fixed solid, sliding open
        xs = [v for b in p["b"] for v in b[:2]]; ys = [v for b in p["b"] for v in b[2:4]]
        d.rect(min(xs), -min(ys), max(xs), -max(ys), "rail" if _KEY[p["t"]] == "xcf" else "sl k")
    for p in of("eps", "fxs"):
        c = p["c"][0]
        d.circ(c[1], -c[2], d.f(0.35), "dot")
    for p in of("bsl", "bsc"):                                  # bearing stiffeners at the front end (inside the purlin and in C1)
        for b in p["b"]:
            d.rect(b[0], -b[2], b[1], -b[3], "rail n")
    section_mark(d, CUT_X, -EDGE - d.f(4.6), EDGE + d.f(4.6), "A")
    cp_labels(d, -EDGE - d.f(1.6))
    top = -EDGE - d.f(8)
    nx = sorted({r[0] for r in NOG})
    d.chain_h([X0] + [x for x in nx if X0 < x < X1] + [X1], top, 2.2, ext=-EDGE, merge=False)
    d.hdim(X0, X1, top - d.f(6), f"{sp(X1 - X0)} RAIL PURLINS {ln(ROLE_LINES['rail'])}", 2.2)
    d.hdim(XT, X1, top - d.f(12), f"{sp(X1 - XT)} WALL AND EDGE PURLINS", 2.2)
    r = X1 + d.f(7)
    for a, b in zip(WEBS[:-1], WEBS[1:]):
        d.vdim(r, -a, -b, None, 2.0, ext=X1)
    for i, w in enumerate(WEBS):
        d.text(r + d.f(1.6), -w + d.f(0.7), f"L{i + 1}", 2.0, "tb")
    d.text(r + d.f(7.5), 0, f"WEB TO WEB (OUTER FACES). RAIL AND WALL LINES: HOLD POINT {hp('rolled and punched')}", 2.0, "ta", "middle", rot=-90)
    rl, wl = ROLE_LINES["rail"], ROLE_LINES["wall"]
    w6 = LONG[rl[-1]]
    d.lead(3000, -(w6[0] + w6[1] * PB / 2), 2700, -1450, f"Rail purlins {mk('lp')} ({ln(rl)}), web on the rail line, {sp(X1 - X0)} long", 2.1)
    w7 = LONG[wl[-1]]
    d.lead(7400, -(w7[0] + w7[1] * PB / 2), 6900, -1640,
           f"Wall purlins {mk('wp')} ({ln(wl)}), web under the outside|face of the side wall, {sp(X1 - XT)} long", 2.1)
    e1 = LONG[ROLE_LINES["edge"][0]]
    d.lead(6000, -(e1[0] + e1[1] * PB / 2), 5000, 1450,
           f"Edge purlins {mk('ep')} ({EDGE_L}), no holes, open side out, straight on the|"
           f"base edge purlins: F3c screws down at {sp(_parts.EPS_X[1] - _parts.EPS_X[0])} (dots)", 2.1)
    k0 = FIXED_CPS[-1]
    p = first("xcf", lambda p: p["meta"]["k"] == k0 and p["meta"]["li"] == rl[0])
    bb = p["b"][1]
    d.lead(bb[1], -(bb[2] + bb[3]) / 2, 600, 480,
           f"Fixed crossing cleats {mk('xcf')} (solid), {n('xcf')}: {FIX_AT}.|Round holes, bolts tight, and {FXS_N} {mk('fxs')} screws flange to "
           f"flange|at each (dots, {n('fxs')}): the fixed point", 2.1)
    d.lead(30, 700, 600, 880,
           f"Noggins {mk('nog')} at x = {seq([sp(x) for x in nx])}, between the webs,|coped where they meet an open C, cleated each end (sheet 08)", 2.1)
    k1 = SLIDE_K[3]
    p = first("xcs", lambda p: p["meta"]["k"] == k1 and p["meta"]["li"] == rl[2])
    bb = p["b"][1]
    d.lead(bb[1], -(bb[2] + bb[3]) / 2, CPX[k1] + 400, -800,
           f"Sliding crossing cleats {mk('xcs')} (open), {n('xcs')}: {SLIDE} under {ln(_cleat_lines(SLIDE_K[0]))}.|"
           f"Bolt on a {SLEEVE_X['L']:g} sleeve in a {CL_SLIDE['slot_w']} slot, centres {CL_SLIDE['c0']} to {CL_SLIDE['c1']} (sheet 08).|"
           f"{NOCLEAT} has no cleats: the purlins rest on it", 2.1)
    kc = SLIDE_K[len(SLIDE_K) // 2 - 1]                         # a sliding crossing mid-floor: the purlin web against leg B
    p = first("xcs", lambda p: p["meta"]["k"] == kc and p["meta"]["li"] == rl[1])
    bb = p["b"][1]
    d.lead(bb[1], -(bb[2] + bb[3]) / 2, CPX[kc] + 300, 330,
           f"{PHU('lp')}: each rail and wall purlin sits straight on the cross purlins, its web|against leg B of every cleat, "
           f"no bolts yet. The leg B bolts, sleeves and fixed-crossing|screws go in after the strips, in phase {PH['pb']}: "
           f"the bolt pulls the web onto leg B", 2.1)
    pb_ = first("bsl", lambda p: p["meta"]["li"] == rl[-1])["b"][1]
    d.lead(pb_[1], -(pb_[2] + pb_[3]) / 2, 100, -1830,                  # in the bay outside the last rail purlin
           f"Bearing stiffeners {mk('bsl')} ({n('bsl') + n('bsc')}): inside the front end of each rail purlin over C1's web,|"
           f"and inside C1 under each rail purlin web (Section B-B, sheet 09)", 2.1)
    sy = sorted(STIFF["y"])
    d.lead(25, sy[1], 600, 1500, f"Door-post stiffeners {mk('stf')} inside the x = 0 noggin|at y = {seq([pm(y) for y in sy])} ({n('stf')} off)", 2.1)
    d.lead(X1 - 40, -700, X1 - 700, -880, f"Rear closer on the strips over C{len(CPX)}:|not screwed down, no cleat at the edge purlins", 2.1, "end")
    return d.svg((X0 - d.f(8), -EDGE - d.f(27), (X1 - X0) + d.f(34), 2 * EDGE + d.f(35)), "Top purlins, crossing cleats and noggins")


def plan_pans():
    d = D(40)
    _vr = sorted({abs(v) for v in VR})
    plan_base(d)
    d.rect(XT, -CP_HALF, X1, CP_HALF, "wool n")
    for w, dr, xa, xb, nm, t in LONG:
        d.rect(xa, -w, xb, -(w + dr * PB), "pur n")
    pieces = _pan_pieces()
    for ri, (y0, y1) in enumerate(PANS):
        if ri in (0, len(PANS) - 1):
            so = -1 if ri == 0 else 1
            yi, yo, yn = (y1, y0, -PAN_NOTCH["y"]) if so < 0 else (y0, y1, PAN_NOTCH["y"])
            pts = [(PANX0, yi), (PANX0, yn), (PAN_NOTCH["x"], yn), (PAN_NOTCH["x"], yo), (PANX1, yo), (PANX1, yi)]
            d.poly([(x, -y) for x, y in pts], "galv")
            d.line(PAN_NOTCH["x"], -(yo - so * PAN_T), PANX1, -(yo - so * PAN_T), "o n")
            for (a, b) in pieces[:-1]:
                d.line(b, -y0, b, -y1, "o"); d.line(b - PAN_LAP, -y0, b - PAN_LAP, -y1, "hid n")
        else:
            for a, b in PAN_X:
                d.rect(a, -y0, b, -y1, "galv")
    for ya, yb in CHQ:
        d.rect(CHQ_X[0], -ya, CHQ_X[1], -yb, "pur")
    for p in of("cpc", "tcv"):                                   # chequer covers: corner covers at cross purlin level, threshold covers
        b = p["b"][0]                                            # up at apron level in front of the wall beside the doors
        d.rect(b[0], -b[2], b[1], -b[3], "pur k")
    for p in of("cpl"):                                          # corner cover ledges on the front closer, under the covers (dashed)
        b = p["b"][0]
        d.rect(b[0], -b[2], b[1], -b[3], "hid n")
    for p in of("tcs", "cpcs"):
        c = p["c"][0]
        d.circ(c[1], -c[2], d.f(0.45), "dot")
    for p in of("trkf"):                                         # front wall tracks S12f beside the doors, on the x = 0 noggin
        xs = [v for b in p["b"] for v in b[:2]]; ys = [v for b in p["b"] for v in b[2:4]]
        d.rect(min(xs), -min(ys), max(xs), -max(ys), "galv k")
    for p in of("xr"):                                           # transfer car cross rails, fillers at the V rail
        b = p["b"]
        d.rect(min(v[0] for v in b), -min(v[2] for v in b), max(v[1] for v in b), -max(v[3] for v in b), "steel")
    for p in of("bp", "bpc", "fch", "fchc", "fr", "frc"):
        b = p["b"]
        d.rect(min(v[0] for v in b), -min(v[2] for v in b), max(v[1] for v in b), -max(v[3] for v in b), "rail" if _KEY[p["t"]] in ("fr", "frc") else "steel")
    for a, b in V_SEGS + [(COLD0, COLD1)]:
        d.rect(a, -(V_LINE - V_TOE_OUT), b, -(V_LINE + V_TOE_OUT), "rail"); d.line(a, -V_LINE, b, -V_LINE, "o n")
    for p in of("stop"):
        for b in p["b"]:
            d.rect(b[0], -b[2], b[1], -b[3], "o k")
    for p in of("rn", "rnc", "frb", "frbc", "xrs"):
        c = p["c"][0]; d.circ(c[1], -c[2], d.f(0.4 if _KEY[p["t"]] == "xrs" else 0.45), "bg" if "slotted" in p["l"] else "dot")
    for p in of("rns"):
        c = p["c"][0]; d.circ(c[1], -c[2], d.f(0.45), "bg")
    for v, t_ in ((-1, "LEFT-HAND SIDE, LOOKING IN FROM THE DOOR"), (1, "RIGHT-HAND SIDE, LOOKING IN FROM THE DOOR: THE RAILS ARE ON THIS SIDE")):
        d.text(5200, v * 1995 + d.f(0.8), t_, 2.3, "tb", "middle")
    top = -EDGE - d.f(6)
    for k, (a, b_) in enumerate(pieces):
        d.hdim(a, b_, top - (d.f(5) if k % 2 else 0), f"{sp(b_ - a)} OUTER PAN", 2.2, ext=-EDGE)
    t2 = top - d.f(12)
    for a, b_ in V_SEGS:
        d.hdim(a, b_, t2, f"{sp(b_ - a)} V RAIL", 2.2)
    d.hdim(COLD0, COLD1, t2, sp(COLD1 - COLD0), 2.2)
    d.hdim(XR_X[0], XR_X[1], t2 - d.f(6), f"{sp(XR_X[1] - XR_X[0])} CROSS RAILS (ALL THREE BAYS THE SAME)", 2.2)
    d.hdim(0, XR_X[0], t2 - d.f(6), f"{sp(XR_X[0])} DOOR LINE TO THE FIRST CROSS RAIL", 2.2)
    r = X1 + d.f(6)
    for (y0, y1) in PANS:
        w = y1 - y0
        nm = f"{sp(w)} + {PAN_UP} UP" if (y0, y1) in (PANS[0], PANS[-1]) else sp(w)
        d.vdim(r, -y0, -y1, nm, 1.9, ext=PANX1)
    cc = first("cpc", lambda p: p["b"][0][2] < 0)["b"][0]       # the corner cover on the -y side (bottom of the plan)
    ty = EDGE + d.f(2.2)
    d.line((cc[0] + cc[1]) / 2, -(cc[2] + cc[3]) / 2, -600, ty, "o n"); d.circ((cc[0] + cc[1]) / 2, -(cc[2] + cc[3]) / 2, d.f(0.35), "steel")
    d.lead(-450, 700, -600, ty,
           f"Apron plates, {CHQ_T} sheet: {mk('chq')} between and beside the rails, x = {sp(CHQ_X[0])} to {sp(CHQ_X[1])}, at apron level; "
           f"corner covers {mk('cpc')} {sp(cc[1] - cc[0])} × {sp(cc[3] - cc[2])} ({n('cpc')} off) beside it, {sp(Z_P - Z_C)} lower at cross purlin|"
           f"level: each on C1's top flange, the base edge purlin's and a ledge {mk('cpl')} (dashed) screwed to the front closer's "
           f"outside face. {n('cpcs') // n('cpc')} {mk('cpcs')} per cover (dots), {n('cpls') // n('cpl')} {mk('cpls')} per ledge. "
           f"{PHU('cpc')}", 2.1)
    d.lead(700, -200, 1500, 470, f"V rail, y = {sp(V_LINE)}: {VR_ANG} angle on a {BASE_W} × {BASE_T} base bar, {len(V_SEGS)} pieces and the apron piece,|"
           f"stopping {V_GAP} either side of each cross rail's centre line", 2.1)
    d.lead(6700, -F_LINE, 6950, 1400, f"Flat rail, y = {sp(F_LINE)}: {FRW} × {FRT} flat on a folded channel,|{len(F_SEGS)} pieces ({' / '.join(sp(b - a) for a, b in F_SEGS)}), 8 gaps", 2.1)
    d.lead(XR_X[1], -V_LINE, XR_X[1] + 260, -480, f"{2 * V_GAP} gap in the V rail at each cross rail.|The transfer car's own fillers drop in here", 2.1)
    d.lead(XR_X[2], 900, XR_X[2] + 260, 960, f"Cross rail {mk('xr')} for the transfer car: {XR['w']} × {XR['t']} flat, y = {sp(XR['y0'])} to {sp(XR['y1'])},|{n('xrs') // n('xr')} {mk('xrs')} each, on its own row of noggins", 2.1)
    d.lead(COLD1, -V_LINE, 300, -480, f"{sp(HOT0 - COLD1)} gap at the door line, both rails", 2.1)
    d.lead(STOP["x"] + 50, -(V_LINE - 15), HOT1 - 300, 480, f"End stop {mk('stop')} behind each rail,|bolted to the purlin web, face at x = {sp(STOP['x'])}", 2.1, "end")
    p = min((p for p in of("rns")), key=lambda p: abs(p["c"][0][1] - 7900))
    c = p["c"][0]
    d.lead(c[1], -c[2], 8100, -640, f"Rail bolts F5 and F10 (dots): solid = fixed, round hole;|open = sliding, in a slot", 2.1)
    a1, b1 = pieces[0]
    d.lead(b1 - 25, 1600, b1 + 400, 1690, f"End laps {PAN_LAP}, door-end piece on top, loose. Outer runs: the upper piece's|"
           f"last {PAN_LAP} notched {PAN_LAP_TRIM} in from the upstand face, so it lies inside the lower upstand. Runs 2 to 4 stop at the cross rails", 2.1)
    tg = PAN_NOTCH["y"] - PANS[-1][0]
    d.lead(PANX0 + 30, -1400, 450, -1720, f"{mk('pann')}: outer pans notched x < {sp(PAN_NOTCH['x'])} beyond y = {pm(PAN_NOTCH['y'])} ({sp(PAN_NOTCH['x'] - PANX0)} along x,|"
           f"{sp(tg)} tongue), so the front wall and its {sp(TRKF_T)} track {mk('trkf')} stand on the x = 0 noggin. Pans start at x = {sp(PANX0)}", 2.1)
    tc = first("tcv")["b"][0]
    d.lead((tc[0] + tc[1]) / 2, -(tc[2] + tc[3]) / 2, 450, 1300,
           f"{mk('tcv')}: threshold cover, {sp(tc[5] - tc[4])} chequer plate {sp(tc[1] - tc[0])} × {sp(tc[3] - tc[2])}, {n('tcv')} off (one each side "
           f"of the doors), 3 above the apron plates:|over the wool in front of the wall, on the front closer's and the wall purlin's top flanges, "
           f"{sp(TRK_FX0 - tc[1])} clear of the front track.|{n('tcs') // n('tcv')} {mk('tcs')} screws each (dots): {TCS_NOG} into the closer, "
           f"{TCS_WP} into the wall purlin. {PHU('tcv')}", 2.1)
    for lab, yy, (xl, xr) in (("B", -DOOR_YC, (-800, 800)), ("C", TH_YC, (TH_X[0] - 60, TH_X[1]))):
        d.line(xl, -yy, xr, -yy, "cl k")
        for x, s_ in ((xl, -1), (xr, 1)):
            d.text(x + s_ * d.f(2.4), -yy + d.f(1.1), lab, 3.0, "tb", "middle")
            u = 1 if lab == "B" else -1                            # B-B looks toward the right-hand wall, C-C toward the left-hand one
            d.arrow(x, -yy + u * d.f(2.6), 0, u, 1.5)
            d.line(x, -yy, x, -yy + u * d.f(1.8), "o k")
    return d.svg((X0 - d.f(8), -EDGE - d.f(28), (X1 - X0) + d.f(30), 2 * EDGE + d.f(37)), "Floor pans and rails plan")


# ---------------------------------------------------------------- section across (y right, z up), looking toward the door
LEV = [(-SHIM, f"ABOUT {sp(-SHIM)} SLAB AT THE DATUM SPOT ({sp(SHIM)} PACK)"), (0, "0 UNDERSIDE OF THE CROSS PURLINS (DATUM)"),
       (Z_C, f"{sp(Z_C)} TOP OF CROSS PURLINS" + (" = UNDERSIDE OF TOP PURLINS" if Z_S == Z_C else "")),
       (Z_ST, f"{sp(Z_ST)} TOP OF STRIPS")] + \
      ([(Z_P, f"{sp(Z_P)} TOP OF PURLINS = TOP OF THE WOOL (RASPED FLUSH)")] if WOOL_FLUSH else
       [(Z_W1, f"{sp(Z_W1)} TOP OF INSULATION"), (Z_P, f"{sp(Z_P)} TOP OF PURLINS")]) + \
      [(Z_PAN, f"{sp(Z_PAN)} FLOOR (TOP OF PANS)"), (Z_WALL, f"{sp(Z_WALL)} BASE OF THE SIDE WALL PANELS"),
       (Z_PLB, f"{sp(Z_PLB)} / {sp(Z_PLT)} V RAIL BASE BAR UNDERSIDE / TOP"), (Z_F, f"{sp(Z_F)} TOP OF THE FLAT RAIL"), (Z_V, f"ABOUT {Z_V:.0f} TOP OF THE V RAIL (MEASURE)")]
if Z_S != Z_C:
    LEV.insert(3, (Z_S, f"{sp(Z_S)} UNDERSIDE OF TOP PURLINS"))


def section_aa():
    d = D(20)
    zt = 820
    win = (-2450, 2450, -140, zt)
    proj(d, "yz", CUT_X, CUT_DEPTH, win)
    b = Zs(-140) + d.f(7)
    for a, c in zip(WEBS[:-1], WEBS[1:]):
        d.hdim(a, c, b, None, 2.1, ext=Zs(-140))
    for i, w in enumerate(WEBS):
        d.text(w, b + d.f(3.7), f"L{i + 1}", 2.0, "tb", "middle")
    d.text(-EDGE - d.f(3), b + d.f(0.6), "TOP PURLIN WEBS (OUTER FACES)", 2.0, "dt", "end")
    d.hdim(-EDGE, EDGE, b + d.f(9.5), f"{sp(2 * EDGE)} PLATFORM", 2.2, ext=Zs(0))
    u = PAN_OUT - PAN_T
    d.hdim(-u, u, Zs(zt - 60), f"{sp(2 * u)} BETWEEN PAN UPSTANDS", 2.2, ext=Zs(Z_P + PAN_UP))
    x = 2450 + d.f(3)
    lv = LEV
    for i, (z, t) in enumerate(lv):
        ty = Zs(-110 + i * (zt + 60) / len(lv))
        d.line(EDGE + 10, Zs(z), x, Zs(z), "dim n"); d.line(x, Zs(z), x + d.f(3), ty, "dim n")
        d.text(x + d.f(3.8), ty + d.f(0.7), t, 2.0, "dt")
    for v in RAILS:
        s_ = 1 if v > 0 else -1
        d.lead(v, Zs(Z_V if v == V_LINE else Z_F), v + s_ * 260, Zs(640), f"{'V' if v == V_LINE else 'Flat'} rail|y = {sp(v)}", 2.2, "start" if s_ > 0 else "end")
    wl = LONG[ROLE_LINES["wall"][0]][0]
    rl = LONG[ROLE_LINES["rail"][0]]
    pk = min(PACK_YI)
    stack(d, [(wl + 25, Zs(700), "Oven side wall in its track on the gasket; outer insulation dashed"),
              (-1600, Zs(Z_PAN - 1), f"Loose floor pan, {PAN_T:g} sheet, lying on the wool"),
              (rl[0] + rl[1] * 1.2, Zs(380), f"Top purlins, cut: rail purlins {ln(ROLE_LINES['rail'])}, wall purlins "
                                             f"{ln(ROLE_LINES['wall'])}, edge purlins {EDGE_L}"),
              (-1650, Zs(320), f"Rockwool slab {WOOL_T} ({mk('wool1')}, {mk('wool2')}) on the strips, rasped flush with the purlin tops"),
              (-1500, Zs(Z_ST - 0.5), f"{SHEET_T:g} strips between the top purlins, on the cross purlin"),
              (-1450, Zs(120), f"Cross purlin C{CUT_K + 1} beyond, on its packs"),
              (BEP[0][0] - 20, Zs(60), f"Base edge purlin B1 ({mk('bep')}), open side out"),
              (pk, Zs(-3), "Steel packs F7 on the slab")],
          -2450 - d.f(3), 2.2, "end", top=Zs(zt), bottom=Zs(-140), chars=40)
    return d.svg((-2450 - d.f(58), Zs(zt) - d.f(4), 4900 + d.f(58 + 76), zt + 140 + d.f(4) + d.f(7) + d.f(13)),
                 f"Section A-A across the floor at x = {sp(CUT_X)}, looking toward the door")


def detail_wall():
    d = D(5)
    win = (1690, 2240, -40, 600)
    proj(d, "yz", CUT_X, CUT_DEPTH, win)
    w7, d7 = LONG[ROLE_LINES["wall"][-1]][:2]
    w8, d8 = LONG[ROLE_LINES["edge"][-1]][:2]
    we, de = BEP[1]
    x1 = win[0] - d.f(3)
    d.vdim(x1, Zs(Z_S), Zs(Z_P), f"{sp(Z_P - Z_S)} TOP PURLIN", 2.1, ext=1760)
    d.vdim(x1, Zs(0), Zs(Z_C), f"{sp(Z_C)} CROSS PURLIN", 2.1, ext=1760)
    d.hdim(w7, EDGE, Zs(Z_P + 110), sp(EDGE - w7), 2.1, ext=Zs(Z_P))
    d.hdim(we, EDGE, Zs(-25), sp(EDGE - we), 2.1, ext=Zs(-6))
    fl = FLASH
    trk = _parts.TRK_O0
    xe = _parts.EPS_X[0]
    stack(d, [(1925, Zs(560), "Oven side wall panel (RDM) standing on the gasket; outer insulation (later), dashed"),
              (trk + 30, Zs(Z_P + 22), f"Wall base track {mk('trk')} screwed to the wall purlin at y = {pm(SIDE_TSF_Y[-1])}, at most "
                                        f"{TSF_PITCH} apart (wafer heads). The panel stands loose in it on the gasket: floor and wall slide either way"),
              (EDGE + fl["t"], Zs(Z_P - 150), f"Side flashing {mk('fls')}, {fl['t']:g} galv: {fl['up']} up behind the cladding (loose), {fl['top']} "
                                              f"over the edge purlin, down its open side and the base edge purlin's to {sp(FLS_BOT)} "
                                              f"({sp(SHIM + FLS_BOT)} above the slab at the {sp(SHIM)} pack), {fl['hem']} hem. Screwed to "
                                              f"both lips of the edge purlin and the bottom lip of the base edge purlin ({sp(FL_SCREW_Z[0])} up). "
                                              f"It never moves. The rear flashing {mk('flr')} moves, so it stops at {sp(FLR_BOT)} (detail 4)"),
              (w8 + d8 * 40, Zs(Z_P - 40), f"Edge purlin {ln(ROLE_LINES['edge'][-1:])}, no holes, open side out, straight on the base edge purlin"),
              (w7 - 30, Zs(330), f"Wall purlin {ln(ROLE_LINES['wall'][-1:])}, web under the outside face of the wall panel"),
              (w8 + d8 * PB / 2, Zs(Z_C + 3), f"F3c screw down through both flanges every {sp(_parts.EPS_X[1] - xe)} (x = {sp(xe)} to "
                                              f"{sp(_parts.EPS_X[-1])}), from outside"),
              (we + de * 20, Zs(150), f"Base edge purlin B2 ({mk('bep')}), open side out"),
              (EDGE - 30, Zs(-3), "Pack F7 under it at every cross purlin, flush with the platform edge")],
          2265, 2.2, top=Zs(600), bottom=Zs(-40), chars=50)
    p = first("ecl", lambda p: f"C{CUT_K + 1}," in p["l"] and "left" in p["l"])
    L_ = x1 - d.f(9)
    stack(d, [(PAN_OUT - 1, Zs(Z_P + 60), f"Pan upstand {PAN_UP}, {sp(trk - PAN_OUT)} clear of the track"),
              (1760, Zs(Z_PAN - 1), "Loose pan"),
              (w7 - 35, Zs(400), "Soft wool roll inside each C"),
              (1760, Zs(300), f"Rockwool slab {WOOL_T}, rasped flush with the purlin tops: the pan lies on it"),
              (1800, Zs(Z_C + 0.6), f"{SHEET_T:g} strip on the cross purlin flange"),
              (w7 + 30, Zs(CL["z0"] + 25), f"Sliding crossing cleat {mk('xcs')}: leg A bolted to C{CUT_K + 1}, leg B to the wall purlin on a sleeve"),
              (p["b"][0][2] + 10, Zs(110), f"Edge bracket {mk('ecl')} on the outer faces of both webs: {ECB_LEG} × M16 each leg, nuts inside "
                                           "the C and on the open side"),
              (1720, Zs(60), f"Cross purlin C{CUT_K + 1} (beyond)")],
          L_, 2.2, "end", top=Zs(600), bottom=Zs(-40), chars=34)
    return d.svg((1300, Zs(600), 1320, 600 + 60), "Detail 1 - wall base and platform edge")


def detail_rail(name):
    d = D(4, mir=True)
    li = [i for i in ROLE_LINES["rail"] if LONG[i][1] > 0][0]
    c, dr = LONG[li][0], LONG[li][1]
    win = (c - 330, c + 250, -40, 525)
    proj(d, "yz", CUT_X, CUT_DEPTH, win, over={"wool1": "soft", "wool2": "soft"})
    R = V_LANE
    d.hdim(R + BASE_Y0, R + BASE_Y0 + BASE_W, Zs(Z_V + 18), f"{BASE_W} BASE BAR", 2.2)
    d.hdim(R, R + BASE_BOLT_Y, Zs(Z_V + 5), sp(BASE_BOLT_Y), 2.2)
    d.hdim(c, R, Zs(Z_V + 34), f"{RAIL_IN} RAIL LINE TO WEB", 2.0, ext=Zs(Z_V))
    d.vdim(c - 290, Zs(Z_S), Zs(Z_P), sp(Z_P - Z_S), 2.2, ext=c - 10)
    d.vdim(c - 290, Zs(0), Zs(Z_C), sp(Z_C), 2.2, ext=c - 10)
    d.lead(c - 100, Zs(Z_PAN), c - 160, Zs(490),
           f"Loose pan, its edge on the purlin flange|and under the base bar; free to slide", 2.3, "end")
    stack(d, [(R + 6, Zs(Z_V - 6), f"{VR_ANG} angle, apex up, standing on its inner toe corners: top {Z_V - Z_PLT:.1f} above the bar. Stitch welded"),
              (R + 70, Zs(Z_PLT - 4), f"{BASE_W} × {BASE_T} base bar, {-BASE_Y0} on the web side of the rail line"),
              (R + BASE_BOLT_Y + 8, Zs(Z_P + RIVNUT_HEAD + 8),
               f"{F5_BOLT} into a steel rivnut, {BASE_BOLT_Y} off the rail line: sleeve {SLEEVE['od']} OD × {SLEEVE['L']:g} (F5s) standing on the rivnut "
               f"head through a {HOT_SLOT[1]} × {HOT_SLOT[0]} slot, {sp(SLEEVE_FLOAT)} proud of the bar, {F5_WASH} OD washer: the bolt is tight, the bar slides. "
               f"Middle bolt of each hot bar in a round {FIX_HOLE} hole, tight"),
              (R + 20, Zs(Z_P + 3), f"Packer {mk('run')}: two loose strips {RUNNER['w']} × 2.5, {RIV_CLR} holes over the rivnut heads"),
              (c + dr * 1.2, Zs(380), f"Rail purlin {lane_ln([li])}, {SEC}, straight on the cross purlin: the wheel load goes down its web"),
              (c + dr * 40, Zs(330), "Soft wool roll packed inside the C"),
              (c + 160, Zs(300), f"Rigid rockwool slab {WOOL_T} on the strip, rasped flush with the purlin tops: the pan lies on it "
                                 "(shown see-through)"),
              (c - dr * 20, Zs(Z_HB + 22), f"Crossing cleat leg B, bolted through the purlin's lower punched hole: M16 on a sleeve in the slot "
                                            f"(sliding, {SLIDE})"),
              (c - dr * 45, Zs(Z_HA), f"Leg A bolted to C{CUT_K + 1} through its upper punched hole"),
              (c + 150, Zs(Z_ST), f"{SHEET_T:g} strip on the cross purlin flange"),
              (c + 200, Zs(110), f"Cross purlin C{CUT_K + 1} (beyond), {SEC}, on its packs")],
          c + 285, 2.2, top=Zs(545), bottom=Zs(-40), chars=52)
    return d.svg((c - 420, Zs(560), 1150, 560 + 60), name)


def detail_flat():
    d = D(1.5, mir=True)
    p0 = min((p for p in of("frb") if "slotted" in p["l"]), key=lambda p: abs(p["c"][0][1] - 3000))
    x, R, w = p0["c"][0][1], F_LANE, F_LANE - RAIL_IN
    win = (R - 70, R + 80, 395, 482)
    proj(d, "yz", x, 60, win, over={"wool1": "soft", "wool2": "soft"})
    d.hdim(R - FRW / 2, R + FRW / 2, Zs(Z_F + 12), f"{FRW} FLAT RAIL", 2.2, ext=Zs(Z_F))
    d.hdim(R, R + F_BOLT_Y, Zs(Z_F + 5), sp(F_BOLT_Y), 2.0)
    d.line(R, Zs(Z_F + 24), R, Zs(400), "cl n")
    d.hdim(w, R, Zs(Z_F + 19), f"{RAIL_IN}", 2.0, ext=Zs(Z_P))
    d.vdim(R - 45, Zs(Z_P), Zs(Z_F - FRT), sp(FPK["h"]), 2.0, ext=R - 5)
    d.vdim(R - 45, Zs(Z_F - FRT), Zs(Z_F), sp(FRT), 2.0, ext=R - 25)
    stack(d, [(R + 20, Zs(Z_F - 4), f"{FRW} × {FRT} flat {mk('fr')}, top {sp(Z_F)}. Nothing beside it stands higher than the pans, so the racks' wheel flanges pass both sides"),
              (R + F_BOLT_Y, Zs(Z_F - 2), f"M10 × 50 countersunk socket screw, {F_BOLT_Y} off the line, head flush, into a steel rivnut. Middle one of five round and tight; "
                                          f"the rest in {F_SLOT[1]} × {F_SLOT[0]} countersunk slots: nip up, back off a quarter turn"),
              (R + FPK["y0"] + FPK["w"] - 1, Zs(Z_P + 8), f"Channel {mk('fch')}, {FPK['w']} × {FPK['h']}, folded from your {FPK['t']} sheet, legs down on the flat of the flange"),
              (R + 60, Zs(Z_PAN - 1), "Loose pan, 4 clear of the channel"),
              (w + 1.2, Zs(405), f"Rail purlin {lane_ln([5])}")], R + 88, 2.1, top=Zs(484), bottom=Zs(395), chars=46)
    return d.svg((R - 78, Zs(500), 285, 112), "Detail 7 - flat rail")


def detail_cross():
    """Cut at the first cross rail along the V rail, with the transfer car's filler dashed in the gap."""
    d = D(2, mir=True)
    X = XR_X[0]
    win = (X - 130, X + 130, 385, 482)
    proj(d, "xz", V_LANE - 1, 60, win, over={"wool1": "soft", "wool2": "soft"})
    z0 = 2 + Z_P
    c = CARFIL                                                   # the car's filler, dashed: angle on two side plates
    d.rect(X - c["L"] / 2, Zs(Z_V), X + c["L"] / 2, Zs(Z_V - V_TOE_OUT), "gh")
    for s in (-1, 1):
        d.rect(X + s * c["dx"] - c["t"] / 2, Zs(Z_V - V_TOE_OUT), X + s * c["dx"] + c["t"] / 2, Zs(Z_P + XR["t"]), "gh")
    d.hdim(X - V_GAP, X + V_GAP, Zs(Z_V + 6), f"{2 * V_GAP} GAP", 2.0, ext=Zs(Z_V))
    d.hdim(X - CARFIL["L"] / 2, X + CARFIL["L"] / 2, Zs(Z_V + 17), f"{CARFIL['L']} CAR'S FILLER, 4 CLEAR EACH END", 2.0, ext=Zs(Z_V))
    d.hdim(X - XR["w"] / 2, X + XR["w"] / 2, Zs(376), f"{XR['w']} CROSS RAIL", 2.0, ext=Zs(Z_P))
    stack(d, [(X + 15, Zs(Z_V - 8), "Dashed: the transfer car's own hinged filler (car pack, rev D), top level with the V rail. Not a floor part"),
              (X + CARFIL["dx"], Zs(Z_P + 8), "It stands on two 3 mm edges, 47 apart, on the cross rail"),
              (X + 27, Zs(Z_P + 2.5), f"Cross rail {mk('xr')}, {XR['w']} × {XR['t']}, on a row of noggins; screw heads flush"),
              (X + 90, Zs(Z_PLT - 5), "V rail, base bar and packer stop here"),
              (X + 100, Zs(430), f"Rail purlin {lane_ln([4])}, seen from its open side")], X + 138, 2.0, top=Zs(490), bottom=Zs(380), chars=34)
    return d.svg((X - 140, Zs(507), 406, 140), f"Detail 5 - the V rail gap at a cross rail (cut along the V rail)")


def detail_stop():
    d = D(5, mir=True)
    x0 = STOP["x"]
    win = (x0 - 150, X1 + 10, 210, 600)
    proj(d, "xz", V_LANE - RAIL_IN - STOP["t"] - 2, 120, win, skip=("strip", "ss", "fls", "flr", "tsl", "cb", "pb", "slv", "ns", "ns3", "nso", "panel", "outer", "pan", "wool1", "wool2", "soft", "trk", "nog", "ncl", "xcs", "xcf"))
    ax, r = Z_V + 42.5, 42.5
    d.circ(x0 - 62.5, Zs(ax), 62.5, "gh"); d.circ(x0 - 62.5, Zs(ax), 5, "gh")
    d.line(x0 - 62.5, Zs(ax), x0 + 180, Zs(ax), "dim n")
    d.vdim(x0 + 190, Zs(ax), Zs(STOP["z1"]), f"{STOP['z1'] - ax:.0f}", 1.9, ext=x0 + STOP["a"])
    d.vdim(x0 + 235, Zs(Z_P), Zs(STOP["z1"]), sp(STOP["z1"] - Z_P), 1.9, ext=x0 + STOP["a"])
    d.vdim(x0 + 235, Zs(STOP["z0"]), Zs(Z_P), sp(Z_P - STOP["z0"]), 1.9, ext=x0 + STOP["a"])
    d.hdim(x0, x0 + STOP["bx"][0], Zs(STOP["z0"] - 14), None, 1.8, ext=Zs(STOP["z0"])); d.hdim(x0, x0 + STOP["bx"][1], Zs(STOP["z0"] - 34), None, 1.8, ext=Zs(STOP["z0"]))
    d.vdim(x0 - 22, Zs(STOP["z0"]), Zs(STOP["bz"][0]), sp(STOP["bz"][0] - STOP["z0"]), 1.8, ext=x0)
    d.vdim(x0 - 48, Zs(STOP["z0"]), Zs(STOP["bz"][1]), sp(STOP["bz"][1] - STOP["z0"]), 1.8, ext=x0)
    d.hdim(x0 - 10, x0, Zs(STOP["z1"] + 16), None, 1.8, ext=Zs(STOP["z1"]))
    stack(d, [(x0 + 60, Zs(STOP["z1"] - 10), f"End stop {mk('stop')}, {n('stop')} off: {STOP['a']} × {STOP['b']} × {STOP['t']} angle, {STOP['z1'] - STOP['z0']} long, standing on end. "
                                              f"The {STOP['a']} leg is flat on the purlin web's outer face; the {STOP['b']} leg points over the purlin, square across the wheel path, cut away for the bottom {STOP['cut'] - STOP['z0']}"),
              (x0 + STOP["bx"][1], Zs(STOP["bz"][1]), "Four M16 × 35 in 18 holes, nuts inside the C, done up before the wool goes in. No weld"),
              (x0 + 200, Zs(300), "Rail purlin web, L4 or L3 (rail line 12 in from it)")], X1 + d.f(4), 2.0, top=Zs(600), bottom=Zs(210), chars=33)
    d.text(x0 - 62.5, Zs(ax + 72), "WHEEL", 1.8, "t", "middle")
    return d.svg((x0 - 200, Zs(630), 965, 440), "Detail 6 - end stop, seen from the web side")


def fab2():
    """Rail parts as flat patterns: A19, A20."""
    d = D(10)
    def bar(y, L, w, holes, label, body, brk=None):
        """holes: (x, offset from the near edge, kind)"""
        d.rect(0, y, L, y + w, "steel")
        for hx, hy, kind, lab in holes:
            if kind == "slot":
                d.obround(hx - 9.5, y + hy - 5.5, hx + 9.5, y + hy + 5.5, "bg k")
            else:
                d.circ(hx, y + hy, kind, "bg k")
        d.text(0, y - d.f(7.5), label, 2.3, "tb")
        d.para(L + d.f(8), y - d.f(5), body, 95, 1.9)
    # cross rail, true scale
    y = 60
    xs = XR_LANE["ys"]
    bar(y, XR_LANE["y1"] - XR_LANE["y0"], XR["w"], [(v - XR_LANE["y0"], XR["w"] / 2 + (XR["sx"] if i % 2 else -XR["sx"]), 6 if i == XR_LANE["ys"].index(0) else 6, None) for i, v in enumerate(xs)], f"A20 CROSS RAIL · {n('xr')} off",
        f"{XR['w']} × {XR['t']} flat, {sp(XR_LANE['y1'] - XR_LANE['y0'])} long. Eleven M6 countersunk holes, alternately {XR['sx']} either side of the middle: the sixth round 6.6, "
        f"the rest 6.6 × 12 slots along the bar. Heads flush or just below: the car's fillers slide along the bar.")
    d.chain_h([0] + [v - XR_LANE["y0"] for v in xs] + [XR_LANE["y1"] - XR_LANE["y0"]], y + XR["w"] + d.f(4), 1.8, ext=y + XR["w"], merge=False)
    # flat rail
    y = 330
    L = F_SEGS[0][1] - F_SEGS[0][0]
    m = L / 2
    hs = [m + k * F_BOLT_DX for k in (-2, -1, 0, 1, 2)]
    bar(y, L, FRW, [(h, FRW / 2 + F_BOLT_Y, 5.5 if i == 2 else "slot", None) for i, h in enumerate(hs)], f"A19 FLAT RAIL · {n('fr')} off ({' / '.join(sp(b - a) for a, b in F_SEGS)}), A19c apron {n('frc')} off",
        f"{FRW} × {FRT} flat. Five holes {F_BOLT_DX} apart from the middle, {FRW / 2 + F_BOLT_Y:g} from the web-side edge, countersunk 20: middle round 11, the rest {F_SLOT[0]} × {F_SLOT[1]} slots. "
        f"Channel A21 has the same holes, not countersunk.")
    d.chain_h([0] + hs + [L], y + FRW + d.f(4), 1.8, ext=y + FRW, merge=False)
    return d.svg((-80, -50, 3780, 560), "Rail parts")


DOOR_LI = [i for i in ROLE_LINES["rail"] if LONG[i][1] > 0][0]         # Section B-B: on this rail purlin (lane measurements),
DOOR_YC = LONG[DOOR_LI][0] - 100                                         # in the bay beside it, looking at its web


def detail_door():
    d = D(6, mir=True)
    xa, xb = -740, 640
    li = DOOR_LI
    w, dr = LONG[li][0], LONG[li][1]
    yc = DOOR_YC
    zt = 600
    win = (xa, xb, -60, zt)
    proj(d, "xz", yc, PB + BASE_W, win, over={"wool1": "soft", "wool2": "soft"})
    # hidden behind the rail purlin's web, dashed: the bearing stiffener in its front end and the fixed-crossing screws
    bsl = first("bsl", lambda p: p["meta"]["li"] == li)
    xs_ = [v for b in bsl["b"] for v in b[:2]]; zs_ = [v for b in bsl["b"] for v in b[4:6]]
    d.rect(min(xs_), -min(zs_), max(xs_), -max(zs_), "hid k")
    d.line(bsl["b"][0][0], -min(zs_), bsl["b"][0][0], -max(zs_), "hid")             # the standing leg, edge on
    bsc = first("bsc", lambda p: p["meta"]["li"] == li)                                # inside C1, seen through its open side
    fx = sorted((p for p in of("fxs") if p["l"].startswith(f"L{li + 1} screwed down")), key=lambda p: p["c"][0][1])
    for p in fx:
        for c in p["c"]:
            d.rect(c[1] - c[4], -(c[3] - c[5] / 2), c[1] + c[4], -(c[3] + c[5] / 2), "hid k")
    d.line(0, Zs(-60), 0, Zs(zt), "cl")
    d.text(d.f(0.9), Zs(zt) - d.f(1.2), f"DOOR LINE x = 0. DOORS AND THEIR BOTTOM SEAL OR SILL: RDM (HOLD POINT {hp('RDM doors')})", 2.1, "ta")
    d.text(xa + 10, Zs(zt - 45), "OUTSIDE THE OVEN", 3, "tb"); d.text(120, Zs(zt - 45), "INSIDE THE OVEN (HOT)", 3, "tb")
    d.hdim(COLD1, HOT0, Zs(Z_V + 25), sp(HOT0 - COLD1), 2.2, ext=Zs(Z_V))
    b = Zs(-60) + d.f(6)
    d.chain_h([X0] + [x for x in CPX if xa < x < xb and x < 0] + [0] + [x for x in CPX if 0 < x < xb], b, 2.2, ext=Zs(0), merge=False)
    d.text(X0, b + d.f(4.2), "FRONT END, C1 AND C2 WEBS (OUTER FACES), DOOR LINE, C3 WEB", 2.0, "dt")
    k1, k2 = FIXED_CPS[-1], SLIDE_K[0]
    gn = next(g for g in _parts.nog_pieces() if g["xw"] == NOG_X[1])
    stack(d, [(-560, Zs(330), f"Rail purlin {lane_ln([li])} runs straight through the door line, {sp(X1 - X0)} in one length, straight on the cross purlins"),
              (-300, Zs(Z_V - 12), f"Apron V rail and base bar ({mk('vrc')}, {mk('bpc')}), fixed: a HOT label on each rail (site rule, phase {HOT_PH})"),
              (-400, Zs(Z_P + 3), f"Apron plate {mk('chq')} on the apron noggins"),
              (XT + 30, Zs(250), f"Front closer noggin, x = {sp(XT)}"),
              (CPX[k1] - CP_DIR[k1] * CL["g"], Zs(Z_HB), f"Fixed cleats at {FIXED}: round holes, bolts tight, plus {FXS_N} {mk('fxs')} "
                                                          f"screws each (dashed, behind the web) down through the purlin's bottom flange "
                                                          f"into the cross purlin's, phase {PH['fxs']}: the fixed point. The top purlins "
                                                          "grow toward the rear"),
              (STRIP_X0 + 20, Zs(Z_ST), f"Strip from x = {sp(STRIP_X0)}, on the C2 flange"),
              (gn["xw"] + gn["fd"] * PT / 2, Zs(Z_P - 60), f"Apron noggins x = {sp(NOG_X[0])} and {sp(NOG_X[1])}"),
              (PACK_XC[0], Zs(-3), f"C1 and C2 on their packs {mk('shim')}"),
              ((min(xs_) + max(xs_)) / 2, Zs(285), f"Bearing stiffener {mk('bsl')} (dashed) inside the purlin's front end, over C1's web: "
                                                   f"{n('bsls') // n('bsl')} {mk('bsls')} through the web from outside, phase {PH['bsl']}"),
              (bsc["b"][0][0] + 8, Zs(40), f"Bearing stiffener {mk('bsc')} inside C1 under the purlin web: {n('bscs') // n('bsc')} "
                                            f"{mk('bscs')} through C1's web from behind, phase {PH['bsc']}")],
          xa - d.f(3), 2.3, "end", top=Zs(zt), bottom=Zs(-60), chars=44)
    stack(d, [(320, Zs(Z_PLT + 10), f"Hot rail starts {sp(HOT0)} inside the door line, on its packer"),
              (250, Zs(Z_P + 1.5), f"Loose floor pans from x = {sp(PANX0)}"),
              (300, Zs(330), "Rockwool slab and soft roll, shown see-through"),
              (30, Zs(280), "Noggin under the front wall and doorway, x = 0, with the door-post stiffeners"),
              (CPX[k2] - CP_DIR[k2] * CL_SLIDE["cold"], Zs(Z_HB), f"From C{k2 + 1} back: sliding cleats, bolt on a sleeve in the slot, "
                                                                  f"{CL_SLIDE['cold']} from the heel when cold"),
              (CPX[k2] + CP_DIR[k2] * PT / 2, Zs(110), f"Cross purlin C{k2 + 1} on its packs")],
          xb + d.f(3), 2.3, top=Zs(zt), bottom=Zs(-60), chars=44)
    return d.svg((xa - d.f(67), Zs(zt) - d.f(5), (xb - xa) + d.f(67 + 66), zt + 60 + d.f(5) + d.f(6) + d.f(7)),
                 f"Section B-B at the door line, on rail purlin {lane_ln([li])}")



def detail_rear():
    """Detail 4: the rear end, cut along the floor in the bay between the two rail purlins on the +y side (x right, z up),
    looking toward the side wall: C21, the rear closer and the rear flashing cut; the purlin end beyond."""
    d = D(6)
    rl = [i for i in ROLE_LINES["rail"] if LONG[i][1] > 0]
    la, lb = LONG[rl[0]], LONG[rl[-1]]
    yc = round((la[0] + la[1] * PB + lb[0]) / 2)                          # middle of the bay
    zt, zb = 560, -30
    xa, xb = X1 - 320, X1 + 50
    win = (xa, xb, zb, zt)
    proj(d, "xz", yc, lb[0] + lb[1] * PB - yc + 5, win)
    wb = max((b for p in of("wool2") for b in p["b"] if b[2] <= yc <= b[3] and b[0] < X1), key=lambda b: b[1])   # last slab bay
    fl = FLASH
    xf = max(b[1] for p in of("flr") for b in p["b"][:1])                 # outside face of the rear flashing
    ztr = max(b[5] for p in of("trk") if p["l"] == "Rear wall track" for b in p["b"])
    xtr = min(b[0] for p in of("trk") if p["l"] == "Rear wall track" for b in p["b"])
    d.line(X1, Zs(zb), X1, Zs(zt), "cl n")
    d.hdim(X1, X1 + REAR_FREE, Zs(300), None, 2.0, ext=Zs(Z_P))
    d.vdim(xf + d.f(3.5), Zs(0), Zs(FLR_BOT), None, 2.0, ext=xf, out=1)
    stack(d, [(xf, Zs(fl["up"] + Z_P - 20), f"Rear flashing {mk('flr')}, {fl['t']:g} galv: {fl['up']} up (loose), down over the rear closer, the purlin "
                                              f"ends and C{len(CPX)} to {sp(FLR_BOT)} (about {sp(FLR_BOT + SHIM)} above the slab at the "
                                              f"{sp(SHIM)} pack), {fl['hem']} hem. Screwed ({mk('tsl')}) to the rear closer only: it moves with the purlins "
                                              "and never touches the slab"),
              (X1 + REAR_FREE, Zs(300), f"Keep {REAR_FREE} clear behind x = {sp(X1)}: the purlin ends, the closer and the flashing move out "
                                        f"up to about {GROW_REAR:.0f} when hot"),
              (X1 - 20, Zs(Z_ST + 150), f"Rear closer {mk('nog')} on the strips over C{len(CPX)}, {SHEET_T:g} above the purlin tops. Not "
                                       "screwed down: it rides with the purlins"),
              (CPX[-1] + CP_DIR[-1] * 1.25, Zs(110), f"C{len(CPX)} turned round, flush with the rear end. No cleats: the top purlins "
                                                     "slide over it"),
              (X1 - PB / 2, Zs(-SHIM / 2), f"Pack {mk('shim')} under it (beyond)")],
          xb + d.f(7.5), 1.9, top=Zs(zt), bottom=Zs(zb), chars=23)
    stack(d, [(xtr + 10, Zs(ztr), f"Rear wall track {mk('trk')}, loose on the x = {sp(WALL['rear'][1])} noggin, screwed to the panel only. Panel "
                                  "and outer insulation dashed"),
              (PANX1 - 10, Zs(Z_PAN - 1.5), f"Pans stop {sp(xtr - PANX1)} short of the track"),
              ((wb[0] + wb[1]) / 2, Zs((wb[4] + wb[5]) / 2), f"Rockwool slab {WOOL_T}, rasped flush"),
              ((xa + PANX1) / 2, Zs(Z_ST - 0.6), f"{SHEET_T:g} strip, on to the rear end")],
          xa - d.f(2.5), 1.9, "end", top=Zs(zt), bottom=Zs(zb), chars=20)
    return d.svg((xa - d.f(27), Zs(zt) - d.f(3), (xb - xa) + d.f(27 + 35), (zt - zb) + d.f(6)), "Detail 4 - rear end")


TH_YC = TCOVER["sy"][0]                                        # Section C-C: through a threshold cover screw,
TH_X = (X0 - 40, 230)                                          # from in front of C1 (the corner cover on it) to inside the door line
TCS_WP = sum(1 for p in of("tcs") if "wall purlin" in p["l"]) // max(1, n("tcv"))   # threshold cover screws into the wall purlin
TCS_NOG = n("tcs") // max(1, n("tcv")) - TCS_WP                                     # and into the front closer


def detail_thresh():
    """Section C-C beside the doors, through a threshold cover screw (x right, z up), looking toward the side wall: from in front of
    C1 (the corner cover on it and its ledge) over the front closer and the threshold cover to inside the door line."""
    d = D(8)
    tc, cc = TCOVER, CORNER
    wl = LONG[ROLE_LINES["wall"][-1]]
    zt, zb = 560, -40
    xa, xb = TH_X
    win = (xa, xb, zb, zt)
    proj(d, "xz", TH_YC, wl[0] - TH_YC + 5, win)
    d.line(0, Zs(zb), 0, Zs(zt), "cl n")
    d.text(d.f(0.8), Zs(zt) - d.f(0.8), "DOOR LINE x = 0", 2.0, "ta")
    d.hdim(tc["x0"], tc["x1"], Zs(Z_P + 60), None, 2.0, ext=Zs(Z_P + tc["t"]))
    d.hdim(cc["x0"], cc["x1"], Zs(Z_C + 60), None, 2.0, ext=Zs(Z_C + cc["t"]))
    xs_ = (cc["x0"] + cc["x1"]) / 2 + 60                                        # the step from the apron level down to the corner cover
    d.vdim(xs_, Zs(Z_C + cc["t"]), Zs(Z_P + tc["t"]), f"{sp(Z_P - Z_C)} STEP", 2.0)
    d.line(xs_ - d.f(1.2), Zs(Z_P + tc["t"]), tc["x0"], Zs(Z_P + tc["t"]), "dim n")
    nog = first("nog", lambda p: p["l"].startswith(f"Noggin front closer") and p["b"][0][2] < TH_YC < p["b"][0][3])
    stf = first("stf", lambda p: max(b[3] for b in p["b"]) > TH_YC)
    led = first("cpl", lambda p: p["b"][0][2] < TH_YC < p["b"][0][3])
    lv = max(led["b"], key=lambda b: b[5])                                   # the ledge's standing leg, on the closer's face
    k2 = FIXED_CPS[-1]
    stack(d, [(tc["x0"] + 30, Zs(Z_P + tc["t"] / 2), f"Threshold cover {mk('tcv')}, {tc['t']:g} chequer plate, one each side of the doors, "
                                                     f"3 above the apron plates: on the front closer's top flange and the wall purlin's, "
                                                     f"{sp(TRK_FX0 - tc['x1'])} clear of the front track"),
              (tc["sx"], Zs(Z_P - 12), f"{n('tcs') // n('tcv')} {mk('tcs')} screws each: {TCS_NOG} into the closer, {TCS_WP} into the "
                                       f"wall purlin, phase {PH['tcs']}"),
              (nog["b"][0][0], Zs(330), f"Front closer x = {sp(XT)}: a HOT label on its outer face (site rule, phase {HOT_PH})"),
              ((lv[0] + lv[1]) / 2, Zs(lv[5] - 12), f"Ledge {mk('cpl')} on the closer's outer face, flat leg level with C1's top: "
                                                     f"{n('cpls') // n('cpl')} {mk('cpls')} into the closer web"),
              ((cc["x0"] + cc["x1"]) / 2, Zs(Z_C + cc["t"] / 2), f"Corner cover {mk('cpc')}, two layers of 3 sheet, on C1, the base edge "
                                                                 f"purlin and the ledge: {n('cpcs') // n('cpc')} {mk('cpcs')}, phase {PH['cpc']}"),
              (CPX[0] + CP_DIR[0] * 1.25, Zs(110), "C1 on its packs")],
          xa - d.f(3), 2.0, "end", top=Zs(zt), bottom=Zs(zb), chars=34)
    stack(d, [(25, Zs(Z_WALL_F + 40), f"Front wall panel (RDM), dashed, on the gasket in its track: {sp(WALL_F_UP)} higher than the side "
                                       f"walls (hold point {hp('RDM doors')})"),
              (52, Zs(Z_P + 20), f"Front wall track {mk('trkf')}, {TRKF_T:g} galv: {n('tsfa') // n('trkf')} {mk('tsfa')} into the x = 0 "
                                 f"noggin. Its legs bear on the panel ({TSL_FACE} {mk('tsl')} each face only locate it): the oven's fixed point"),
              (PAN_NOTCH["x"] + 10, Zs(Z_PAN - 1), f"Outer pan {mk('pann')}, notched: it starts at x = {sp(PAN_NOTCH['x'])} beside the door"),
              ((stf["b"][0][0] + stf["b"][0][1]) / 2, Zs(330), "x = 0 noggin with a door-post stiffener inside"),
              (-60, Zs(300), f"Rockwool slab {WOOL_T} up to the cover"),
              (-60, Zs(Z_ST - 0.6), f"{SHEET_T:g} strip from x = {sp(STRIP_X0)}, on the C{k2 + 1} flange"),
              (CPX[k2] + CP_DIR[k2] * 1.25, Zs(110), f"C{k2 + 1}, the fixed point, on its packs")],
          xb + d.f(3), 2.0, top=Zs(zt), bottom=Zs(zb), chars=32)
    return d.svg((xa - d.f(46), Zs(zt) - d.f(4), (xb - xa) + d.f(46 + 45), (zt - zb) + d.f(7)),
                 f"Section C-C beside the doors, through a threshold cover at y = {pm(TH_YC)}")

# ---------------------------------------------------------------- fabricated parts (opened-out angles, outside faces)
def _ang(d, x0, base, la, lb, H, Ha=None, c="rail"):
    """An angle opened out about its heel, outside faces: leg A la wide left of the heel, leg B lb wide right of it,
    H tall (leg A only Ha tall where it is cut away).  Returns the heel x."""
    hx = x0 + la
    d.rect(x0, base - (Ha or H), hx, base, c)
    d.rect(hx, base - H, hx + lb, base, c)
    d.line(hx, base - H - d.f(1.2), hx, base + d.f(1.2), "cl n")
    return hx


def _scr(d, x, y, r=3.2):
    """A self-drilling screw position."""
    d.circ(x, y, r, "bg")
    d.line(x - r * 1.5, y, x + r * 1.5, y, "o n"); d.line(x, y - r * 1.5, x, y + r * 1.5, "o n")


def _item(d, x, y, title, body, wmm=50, mm=1.9):
    d.text(x, y, title, 2.3, "tb")
    return d.para(x, y + d.f(3.9), body, wmm, mm)


def _model_text(key, pat, conv=int):
    """A number quoted in a model note or schedule row (so the drawings say what the model says)."""
    for src in ([fill(f'{T["n"]}. {T["note"]}') for T in _DB.types if T["key"] == key] + [" ".join(map(str, r)) for k in ("CUT", "FIX", "SHEET", "INSUL")
                                                                              for r in _SCHED[k] if r[0] == key]):
        m = re.search(pat, src)
        if m:
            return conv(m.group(1))
    return None


SNIPE = _model_text("A12", r"sniped (\d+) x")
SNIPE18 = _model_text("A18", r"sniped (\d+) x")                         # the bearing stiffeners' heel snipe
MAXPL = PACK_MAX_PLATES                                        # at most this many plates a pack (geom.py)
AXLE_CLR = _model_text("stop", r"at least (\d+) above the wheel axle")
SS_PITCH = _model_text("ss", r"at most (\d+) apart")
SS_PITCH_FIX = _model_text("ss", r"\((\d+) on C\d+\)")         # closer on the fixed cross purlin
SS_FIX_CP = _model_text("ss", r"\(\d+ on (C\d+)\)", str)
SS_ROW = _model_text("ss", r"row (\d+) each side")
SLEEVE_TOL = _model_text("rns", r"within (±\d+)", str)
F5_NM = _model_text("F5", r"about (\d+) Nm")
OUTER_T = _model_text("outer", r"[Oo]uter insulation (\d+)")
FEELER = _model_text("slv", r"(\d+(?:\.\d+)?) feeler", str)    # the sliding cleat check under the 50 OD washer
SLEEVE_FLOAT = _parts.SLEEVE_FLOAT                             # base-plate sleeve above the plate
ROOT_MAX = STOP_TOP - (AXLE_CLR or 0) - Z_V                    # largest groove-root radius the stop suits
PACK_SZ = round(of("shim")[0]["b"][0][1] - of("shim")[0]["b"][0][0])
NOG_END = round(min(g["ya"] - g["fa"] for g in _parts.nog_pieces()), 1)   # noggin end clear of the purlin web
PLATE_END = min(round(p["c"][0][1] - HOT0, 1) for p in of("rn", "rns") if abs(p["c"][0][1] - HOT0) < 200)
BAR_PITCH = max(round(b - a) for a, b in zip(*(lambda v: (v, v[1:]))(sorted(p["c"][0][1] for p in of("rn", "rns")))))
TN = {}
for _T in _DB.types:
    TN.setdefault(_T["key"], _T["n"])


def _model_any(pat, conv=int):
    """A number quoted anywhere in the model's words: type names and notes, connection notes, hold points."""
    srcs = [fill(f'{T["n"]}. {T["note"]}') for T in _DB.types]
    for c in _parts.CONNS:
        srcs += [fill(c.get(k, "")) for k in ("name", "fastener", "check", "access", "note")]
    srcs += [f"{w}. {t}" for _, w, t in _HOLDS]
    for src in srcs:
        m = re.search(pat, src)
        if m:
            return conv(m.group(1))
    return None


def hp(word):
    """The number of the hold point whose 'when' says `word` (parts.holds): 'rolled and punched', 'slab', 'first pieces',
    'RDM doors', 'square and level', 'closing up', 'first heat-up', 'ordering', 'first rack', 'engineer'. Never a typed number."""
    return next((h for h, w, t in _HOLDS if word in w), None) or next(h for h, w, t in _HOLDS if word in f"{w}. {t}")


def note_no(start):
    """The number of the note that starts with `start` (hold points come first)."""
    return next(i + 1 for i, t in enumerate(NOTES) if t.startswith(start))


F5_BOLT = _model_text("rn", r"^(M\d+ × \d+) bolt", str)             # base plate bolt, from the model's name
F5_WASH = _model_text("rn", r"(\d+) OD washer")
VR_ANG = _model_text("vr", r"(\d+ × \d+ × \d+) angle", str)
SS_NAME = _model_text("ss", r"^(\S+ × \d+ wafer)", str)
TSF_PITCH = _model_text("tsf", r"at most (\d+) apart")
PLATE_MAX = _model_any(r"(\d+) max apart")
NCL_SCR = _model_text("ns", r"(\d+) into the noggin web")
NS3_N = _model_text("ns3", r"(\d+) screws through")
WOOL_LAYERS = len({k for k in _KEY if k.startswith("wool")})
WOOL_STAG = _model_text("wool2", r"staggered (\d+)")
OVEN_C = T_RUN                                                       # the oven's running temperature (geom.py)
GROW_C20 = _parts.GROW_C20                                           # growth when hot at the last sliding bolt (C20)
GROW_REAR = _parts.GROW_END                                          # and at the rear end
ECB_LEG = n("ecb") // n("ecl") // 2                                 # bolts through each leg of an edge bracket
CB_PER = n("cb") // (n("xcf") + n("xcs"))                           # bolts through each leg of a crossing cleat
PACK_EDGE = sum(1 for p in of("shim") if "base edge" in p["l"]) // (len(BEP) * len(CPX))
LEGB_UP = round(Z_HB - CL["z0"])                                     # leg B hole height up the cleat
COLD_RANGE = _model_text("cslot", r"At (\d+ to \d+ °C)", str)          # the bolting temperature
FXS_AT = _model_text("fxs", r"(\d+ from the cross purlin web, \d+ and \d+ from the top purlin web)", str)
WOOL_PROUD = Z_W0 + SLAB["T"] + SLAB2["T"] - Z_P                      # the two slab layers stand this far proud before rasping
RASP = _model_text("wool2", r"\((\d+ to \d+ below) is fine", str)      # how far below the purlin tops the rasped wool may be
THIRD = _model_text("wool2", r"third layer of (\d+)")                  # no layer 2 slabs: two layer 1 slabs and this
HOT_RULE = next((t for ph, t in _RULES if "HOT" in t), "")            # the site rule for the door threshold
HOT_PH = next((ph for ph, t in _RULES if "HOT" in t), len(PHASES))
_btb = next(c for c in _parts.CONNS if c["id"] == "nog-btb")                # back-to-back noggin cleats, in the model's words
BTB_HOLD = re.search(r"(hold both cleats [^,;.]*?(?: \([^)]*\))?)(?=[,;.]| then)", fill(_btb["check"])).group(1)
BTB_FROM = fill(_btb["access"]).rstrip(".").lower()
TSL_FACE = sum(1 for p in of("tsl") if p["l"].startswith("Front track leg screw, outside")) // max(1, n("trkf"))   # leg screws a face
FL_RET = _model_text("fls", r"runs on (\d+)")                              # the flashings' folded ends at the front corners
EDGE_X0 = min(LONG[i][2] for i in ROLE_LINES["edge"])                       # front end of the edge purlins


def _stf_screws():
    """Door-post stiffener: screw distance from the heel and heights from its bottom, from the model."""
    s = of("stf")[0]
    legB, legA = s["b"][0], s["b"][1]
    yb = (legB[2] + legB[3]) / 2
    heel = min((legA[2], legA[3]), key=lambda v: abs(v - yb))
    lab = s["l"].split(" at ")[-1]
    sc = [p for p in of("ns") if p["l"] == f"Stiffener screw at {lab}"]
    g = round(abs(sc[0]["c"][0][2] - heel), 1)
    return g, [round(p["c"][0][3] - legA[4]) for p in sc]


def fab():
    d = D(6)
    r18 = HOLE / 2
    B1, T1 = 262, 300                                      # row 1: underside of the parts, title line
    za, zb, ha = Z_HA - CL["z0"], Z_HB - CL["z0"], CL["a_top"] - CL["z0"]
    cs = CL_SLIDE
    # A2 fixed crossing cleat
    x = 66
    hx = _ang(d, x, B1, CL["a"], CL_FIX["b"], CL["H"], ha)
    d.circ(hx - CL["g"], B1 - za, r18, "bg k"); d.circ(hx + CL["g"], B1 - zb, r18, "bg k")
    d.hdim(hx - CL["g"], hx, B1 + d.f(2.6), None, 1.8, ext=B1); d.hdim(hx, hx + CL["g"], B1 + d.f(2.6), None, 1.8, ext=B1)
    d.vdim(x - d.f(2), B1 - za, B1, None, 1.8, ext=x); d.vdim(x - d.f(5.2), B1 - ha, B1, None, 1.8, ext=x)
    d.vdim(hx + CL_FIX["b"] + d.f(2), B1 - zb, B1, None, 1.8, ext=hx + CL_FIX["b"])
    d.vdim(hx + CL_FIX["b"] + d.f(5.2), B1 - CL["H"], B1, None, 1.8, ext=hx + CL_FIX["b"])
    d.text(x + CL["a"] / 2, B1 - ha - d.f(1.2), "A", 2.2, "tb", "middle"); d.text(hx + CL_FIX["b"] / 2, B1 - CL["H"] - d.f(1.2), "B", 2.2, "tb", "middle")
    _item(d, 0, T1, f"A2 FIXED CROSSING CLEAT · {n('xcf')} off",
          f"Made in-house: {CL['t']} mm sheet folded to {CL['a']} × {CL_FIX['b']}, {CL['H']} long. Shown opened out (outside faces). Leg A goes on the cross purlin web: "
          f"cut it away above {ha}. Round {HOLE} holes {CL['g']} from the heel: leg A {za} up, leg B {zb} up. {FIXED} only: bolts tight. Handed: {n('xcf') // 2} + {n('xcf') // 2} mirror.", 52)
    # A3 sliding crossing cleat
    x = 420
    hx = _ang(d, x, B1, CL["a"], cs["b"], CL["H"], ha)
    d.circ(hx - CL["g"], B1 - za, r18, "bg k")
    sz = B1 - zb
    d.obround(hx + cs["c0"] - cs["slot_w"] / 2, sz - cs["slot_w"] / 2, hx + cs["c1"] + cs["slot_w"] / 2, sz + cs["slot_w"] / 2, "bg k")
    d.circ(hx + cs["cold"], sz, SLEEVE_X["od"] / 2, "hid"); d.circ(hx + cs["cold"], sz, 1.6, "dot")
    d.hdim(hx, hx + cs["c0"], B1 - CL["H"] - d.f(2.2), None, 1.8, ext=B1 - CL["H"])
    d.hdim(hx, hx + cs["c1"], B1 - CL["H"] - d.f(5.4), None, 1.8)
    d.hdim(hx, hx + cs["cold"], B1 + d.f(2.6), f"{cs['cold']} COLD", 1.8, ext=sz)
    d.hdim(hx - CL["g"], hx, B1 + d.f(2.6), None, 1.8, ext=B1)
    d.vdim(hx + cs["b"] + d.f(2), sz - cs["slot_w"] / 2, sz + cs["slot_w"] / 2, None, 1.8, ext=hx + cs["b"])
    d.vdim(hx + cs["b"] + d.f(5.2), sz, B1, None, 1.8, ext=hx + cs["b"])
    d.vdim(x - d.f(2), B1 - za, B1, None, 1.8, ext=x)
    d.text(x + CL["a"] / 2, B1 - ha - d.f(1.2), "A", 2.2, "tb", "middle"); d.text(hx + cs["b"] / 2 + 20, B1 - d.f(2.0), "B", 2.2, "tb", "middle")
    _item(d, 354, T1, f"A3 SLIDING CROSSING CLEAT · {n('xcs')} off",
          f"Made in-house: {CL['t']} mm sheet folded to {CL['a']} × {cs['b']}, {CL['H']} long. Leg A as A2. Leg B ({cs['b']}): a {cs['slot_w']} slot {zb} up, bolt centres "
          f"{cs['c0']} to {cs['c1']} from the heel. The sleeve (dashed) is set {cs['cold']} from the heel cold and moves away "
          f"as the purlin grows. {SLIDE}. Handed: {n('xcs') // 2} + {n('xcs') // 2} mirror.", 52)
    # A15 edge bracket
    e = EDGE_CL
    x = 790
    hx = _ang(d, x, B1, e["a"], e["a"], e["L"])
    zs_ = [zz - e["z0"] for zz in e["zh"]]
    for z in zs_:
        d.circ(hx - e["g"], B1 - z, r18, "bg k"); d.circ(hx + e["g"], B1 - z, r18, "bg k")
    d.hdim(hx, hx + e["g"], B1 + d.f(2.6), None, 1.8, ext=B1); d.hdim(hx - e["g"], hx, B1 + d.f(2.6), None, 1.8, ext=B1)
    d.vdim(hx + e["a"] + d.f(2), B1 - zs_[0], B1, None, 1.8, ext=hx + e["a"])
    d.vdim(hx + e["a"] + d.f(5.2), B1 - zs_[1], B1, None, 1.8, ext=hx + e["a"])
    d.vdim(x - d.f(2), B1 - e["L"], B1, None, 1.8, ext=x)
    d.text(x + e["a"] / 2, B1 - e["L"] - d.f(1.2), "A", 2.2, "tb", "middle"); d.text(hx + e["a"] / 2, B1 - e["L"] - d.f(1.2), "B", 2.2, "tb", "middle")
    _item(d, 730, T1, f"A15 EDGE BRACKET · {n('ecl')} off",
          f"Made in-house: {e['t']} mm sheet folded to {e['a']} × {e['a']}, {e['L']} long ({e['z0']} clear of the purlin top and bottom). Two round {HOLE} holes in each leg, "
          f"{e['g']} from the heel, {zs_[0]} and {zs_[1]} up: through both punched holes of each purlin. Leg A on the cross purlin web, "
          f"leg B on the base edge purlin web.", 46)
    # A7 noggin cleat
    nc = NOG_CLEAT
    x = 1100
    hx = _ang(d, x, B1, nc["leg"], nc["leg"], nc["L"])
    for zz in nc["zn"]:
        _scr(d, hx - nc["gauge"], B1 - zz)
    for zz in nc["zp"]:
        _scr(d, hx + nc["gauge"], B1 - zz)
    d.hdim(hx - nc["gauge"], hx, B1 + d.f(2.6), None, 1.8, ext=B1); d.hdim(hx, hx + nc["gauge"], B1 + d.f(2.6), None, 1.8, ext=B1)
    d.vdim(x - d.f(2), B1 - nc["zn"][1], B1, None, 1.8, ext=x); d.vdim(x - d.f(5.2), B1 - nc["zn"][0], B1, None, 1.8, ext=x)
    d.vdim(hx + nc["leg"] + d.f(2), B1 - nc["zp"][1], B1, None, 1.8, ext=hx + nc["leg"])
    d.vdim(hx + nc["leg"] + d.f(5.2), B1 - nc["zp"][0], B1, None, 1.8, ext=hx + nc["leg"])
    d.text(x + nc["leg"] / 2, B1 - nc["L"] - d.f(1.2), "N", 2.2, "tb", "middle"); d.text(hx + nc["leg"] / 2, B1 - nc["L"] - d.f(1.2), "P", 2.2, "tb", "middle")
    _item(d, 1040, T1, f"A7 NOGGIN CLEAT · {n('ncl')} off",
          f"Made in-house: {nc['t']} mm sheet folded to {nc['leg']} × {nc['leg']}, {nc['L']} long. 4.5 pilot holes where shown: {NCL_SCR} F3c per leg, {nc['gauge']} from the heel. "
          f"Leg N on the noggin web, leg P on the purlin web.", 38)
    # A12 door-post stiffener
    g12, z12 = _stf_screws()
    lg, L12 = STIFF["leg"], round(STIFF["L"])
    x = 1370
    hx = _ang(d, x, B1, lg, lg, L12)
    if SNIPE:
        for yy, s_ in ((B1 - L12, 1), (B1, -1)):
            d.poly([(hx - SNIPE, yy), (hx + SNIPE, yy), (hx, yy + s_ * SNIPE)], "bg")
    for z in z12:
        _scr(d, hx - g12, B1 - z)
    d.vdim(x - d.f(2), B1 - L12, B1, None, 1.8, ext=x)
    d.vdim(hx + lg + d.f(2), B1 - z12[0], B1, None, 1.8, ext=hx + lg)
    d.hdim(hx - g12, hx, B1 + d.f(2.6), None, 1.8, ext=B1)
    y12 = _item(d, 1310, T1, f"A12 DOOR-POST STIFFENER · {n('stf')} off",
                f"Made in-house: {STIFF['t']} mm sheet folded to {lg} × {lg}, {L12} long: check it against the measured clear height" + (f", heel sniped {SNIPE} × {SNIPE} both ends" if SNIPE else "") +
                f". {len(z12)} pilot holes 4.5 in leg A for the F3c into the noggin web, {' / '.join(str(z) for z in z12)} up. Handed.", 42)
    # A18 bearing stiffener: folded, with pilot holes
    lb_, L18 = BEAR["leg"], round(BEAR["L"])
    x = 1528
    hx = _ang(d, x, B1, lb_, lb_, L18, c="rail")
    if SNIPE18:
        for yy, s_ in ((B1 - L18, 1), (B1, -1)):
            d.poly([(hx - SNIPE18, yy), (hx + SNIPE18, yy), (hx, yy + s_ * SNIPE18)], "bg")
    d.vdim(hx + lb_ + d.f(2), B1 - L18, B1, None, 1.8, ext=hx + lb_)
    _item(d, 1310, y12 + d.f(2.2), f"A18 BEARING STIFFENER · {n('bsc') + n('bsl')} off",
          f"Made in-house: {BEAR['t']} mm sheet folded to {lb_} × {lb_}, {L18} long (check the clear height)" +
          (f", heel sniped {SNIPE18} × {SNIPE18}" if SNIPE18 else "") + f". {n('bscs') // n('bsc')} pilot holes 4.5, 14 from the heel. Handed. "
          f"{n('bsc')} marked C1 (phase {PH['bsc']}), {n('bsl')} marked RP (phase {PH['bsl']}): sheet 09.", 46)

    # ---- row 2
    B2, T2 = 742, 790
    # noggin end cope
    x0 = 66
    d.poly([(x0 + px, B2 - pz) for px, pz in cpts(PB, PD, PT, PL, 1)], "pur")
    xa = x0 + PT + NOG_END
    xc, xe = xa + COPE["back"], xa + COPE["back"] + 190
    zc0, zc1 = (PD - COPE["web"]) / 2, (PD + COPE["web"]) / 2
    d.poly([(xa, B2 - zc1), (xc, B2 - zc1), (xc, B2 - PD), (xe, B2 - PD), (xe, B2), (xc, B2), (xc, B2 - zc0), (xa, B2 - zc0)], "steel")
    d.line(xc, B2 - PT, xe, B2 - PT, "o n"); d.line(xc, B2 - PD + PT, xe, B2 - PD + PT, "o n")
    d.line(xe - 8, B2 + 10, xe + 8, B2 - PD - 10, "o")
    d.hdim(xa, xc, B2 - PD - d.f(2.4), f"{COPE['back']}", 1.8, ext=B2 - zc1)
    d.vdim(xe + d.f(3.2), B2 - zc1, B2 - zc0, None, 1.8, ext=xc)
    d.vdim(x0 - d.f(2), B2 - PD + PL, B2 - PL, None, 1.8, ext=x0)
    d.text(x0 + 4, B2 + d.f(3.2), "PURLIN", 1.8, "t"); d.text(xc + 40, B2 - PD / 2, "NOGGIN", 2.0, "tb")
    _item(d, 0, T2, "A6 NOGGIN END COPE",
          f"Where a noggin meets the open side of a purlin, cut its flanges and lips off {COPE['back']} back and trim the web to {COPE['web']} high, "
          f"so it slides past the purlin's lips ({PD - 2 * PL} clear between them). Noggins are cut {2 * NOG_END:g} shorter than the measured web to web.", 52)
    # base bar end (plan)
    x, y0 = 470, 560
    Lp = 420
    mid = y0 - BASE_Y0
    d.rect(x, y0, x + Lp, y0 + BASE_W, "steel")
    d.rect(x, mid - V_TOE_OUT, x + Lp, mid + V_TOE_OUT, "rail")
    d.line(x - 20, mid, x + Lp + 30, mid, "cl")
    yb_ = mid + BASE_BOLT_Y
    d.obround(x + PLATE_END - HOT_SLOT[0] / 2, yb_ - HOT_SLOT[1] / 2, x + PLATE_END + HOT_SLOT[0] / 2, yb_ + HOT_SLOT[1] / 2, "bg k")
    d.circ(x + PLATE_END, yb_, SLEEVE["od"] / 2, "o n")
    d.line(x + Lp - 22, y0 - 10, x + Lp - 2, y0 + BASE_W + 10, "o"); d.line(x + Lp - 10, y0 - 10, x + Lp + 10, y0 + BASE_W + 10, "o")
    d.hdim(x, x + PLATE_END, y0 - d.f(2.4), None, 1.8, ext=y0)
    d.vdim(x + Lp + d.f(5.6), y0, yb_, None, 1.8, ext=x + Lp - 10)
    d.vdim(x - d.f(2.6), y0, y0 + BASE_W, None, 1.8, ext=x)
    d.vdim(x - d.f(6), y0, mid, None, 1.8, ext=x)
    d.text(x + PLATE_END + 30, yb_ + 5, f"{HOT_SLOT[1]} × {HOT_SLOT[0]} SLOT", 1.8, "t")
    d.text(x + 150, mid - 4, "V RAIL ON TOP", 1.8, "tb")
    _item(d, 420, T2, f"A8 V RAIL BASE BAR · {n('bp')} off, A8c {n('bpc')} off",
          f"{BASE_W} × {BASE_T} flat, rail line {-BASE_Y0} from the web-side edge. {F5_BOLT.split(" × ")[0]} bolts "
          f"{BASE_BOLT_Y} off the rail line, {sp(PLATE_END)} from each end, at most {BAR_PITCH} apart. Hot bars: the middle hole "
          f"round {FIX_HOLE}, the rest {HOT_SLOT[1]} × {HOT_SLOT[0]} slots with a sleeve. Apron bar ({mk('bpc')}): all round {FIX_HOLE}. Mark the rivnuts from the finished rail. "
          f"Packer strips {mk('run')}: {RUNNER['w']} wide, {RIV_CLR} holes at the same centres, {BASE_BOLT_Y - RUNNER['y0']} from the web-side edge.", 76)
    # V rail weld (section)
    x = 980
    cx, pt = x + 110, 640
    d.rect(cx + BASE_Y0, pt, cx + BASE_Y0 + BASE_W, pt + BASE_T, "steel")
    d.poly(vrail(cx, pt, lambda h: pt - h), "rail")
    for s_ in (-1, 1):
        d.poly([(cx + s_ * V_TOE_IN, pt), (cx + s_ * V_TOE_OUT, pt), (cx + s_ * V_TOE_OUT, pt - (Z_V - Z_PLT - V_TOE_OUT))], "steel k")
    d.hdim(cx + BASE_Y0, cx + BASE_Y0 + BASE_W, pt + d.f(4.6), None, 1.8)
    d.vdim(cx + BASE_Y0 - d.f(2), pt - (Z_V - Z_PLT), pt, f"{Z_V - Z_PLT:.1f}", 1.8, ext=cx)
    d.lead(cx + V_TOE_OUT, pt - 2, cx + 90, pt - 60, "weld, flush", 1.8)
    _item(d, 980, T2, "A9 V RAIL ON ITS BASE BAR",
          f"The only welds in the floor. The rail stands on its inner toe corners, apex {Z_V - Z_PLT:.1f} above the bar (measure the first one). Stitch welds 50 long, 200 centres staggered, filling the groove at both toes "
          f"and not proud of the leg tips: a wheel rim runs 5 above the bar. One stitch within 10 of every rail end. Check the bar is straight after. "
          f"Paint with stove paint (note {note_no('Finish')}).", 50)
    # end stop, front and side
    x, pt = 1328, 690
    q, d = d, D(d.sc, mir=True)                                  # drawn heel left, then turned over: heel right, seen from the outside faces
    H = STOP["z1"] - STOP["z0"]
    k = 0.5
    yy = lambda z: pt - (z - STOP["z0"]) * k * 1.0
    d.rect(x, yy(STOP["z1"]), x + STOP["a"] * k, yy(STOP["z0"]), "pur")
    d.line(x + STOP["t"] * k, yy(STOP["z1"]), x + STOP["t"] * k, yy(STOP["z0"]), "hid")
    for bx_ in STOP["bx"]:
        for bz in STOP["bz"]:
            d.circ(x + bx_ * k, yy(bz), 9 * k, "bg k")
    x2 = x + STOP["a"] * k + d.f(9)
    d.poly([(x2, yy(STOP["z0"])), (x2, yy(STOP["z1"])), (x2 + STOP["b"] * k, yy(STOP["z1"])), (x2 + STOP["b"] * k, yy(STOP["cut"])), (x2 + STOP["t"] * k, yy(STOP["cut"])), (x2 + STOP["t"] * k, yy(STOP["z0"]))], "pur")
    d.vdim(x2 + STOP["b"] * k + d.f(2.4), yy(STOP["z1"]), yy(STOP["z0"]), sp(H), 1.8, ext=x2 + STOP["b"] * k)
    d.vdim(x2 + STOP["b"] * k + d.f(6), yy(STOP["cut"]), yy(STOP["z0"]), sp(STOP["cut"] - STOP["z0"]), 1.8, ext=x2 + STOP["b"] * k)
    d.hdim(x, x + STOP["a"] * k, yy(STOP["z1"]) - d.f(2), sp(STOP["a"]), 1.8, ext=yy(STOP["z1"]))
    d.hdim(x2, x2 + STOP["b"] * k, yy(STOP["z1"]) - d.f(2), sp(STOP["b"]), 1.8, ext=yy(STOP["z1"]))
    m = x2 + STOP["b"] * k + d.f(6) + x                          # back over the same patch of the sheet
    q.e.append(f'<g transform="translate({m:.1f} 0)">' + "".join(d.e) + "</g>")
    d = q
    _item(d, 1310, T2, f"A10 REAR END STOP · {n('stop')} off",
          f"{STOP['a']} × {STOP['b']} × {STOP['t']} angle, {sp(H)} long, both the same hand, seen here from the outside faces (heel on the right). {STOP['a']} leg: four {HOLE} holes, {STOP['bx'][0]} and {STOP['bx'][1]} from the heel, {STOP['bz'][0] - STOP['z0']} and "
          f"{STOP['bz'][1] - STOP['z0']} up. {STOP['b']} leg: cut away for the bottom {STOP['cut'] - STOP['z0']}. Detail 6, sheet 14. A buffer on each stop face: hold point {hp('engineer')}.", 46)
    return d.svg((-24, -22, 1640, 975), "Fabricated parts and fixing details")


def detail_slide():
    """Section through a sliding crossing bolt and a view of the slot, straight from the model."""
    d = D(2)
    k = SLIDE_K[len(SLIDE_K) // 2]
    li = next(i for i in ROLE_LINES["rail"] if LONG[i][1] > 0)
    w, dd = LONG[li][0], LONG[li][1]
    pb = first("pb", lambda p: p["l"].startswith(f"L{li + 1} to its cleat at C{k + 1} ("))
    slv = first("slv", lambda p: p["l"] == f"Sleeve, L{li + 1} at C{k + 1}")
    xcs = first("xcs", lambda p: p["meta"] == dict(k=k, li=li))
    cs = CL_SLIDE
    y0w, y1w, z0w, z1w = w - 46, w + 40, Z_HB - 44, Z_HB + 40
    # leg B with its slot, the purlin web with its punched hole, the bottom flange
    lb = xcs["b"][1]
    for za_, zb_ in ((max(lb[4], z0w), Z_HB - cs["slot_w"] / 2), (Z_HB + cs["slot_w"] / 2, min(lb[5], z1w))):
        d.rect(lb[2], -za_, lb[3], -zb_, "rail k")
    d.rect(w, -max(Z_S, z0w), w + dd * PT, -(Z_HB - HOLE / 2), "pur k")
    d.rect(w, -(Z_HB + HOLE / 2), w + dd * PT, -z1w, "pur k")
    d.rect(w + dd * PT, -Z_S, w + dd * (PB if dd * PB < y1w - w else y1w - w), -(Z_S + PT), "pur k")
    d.rect(y0w, -Z_C, w - CL["t"], -(Z_C - PT), "pur n")                     # cross purlin top flange, beyond
    # sleeve walls, then the bolt: washers, shank, head and nut, as the model has them
    c = slv["c"][0]
    for s_ in (-1, 1):
        d.rect(c[2] - c[5] / 2, -(Z_HB + s_ * SLEEVE_X["id"] / 2), c[2] + c[5] / 2, -(Z_HB + s_ * SLEEVE_X["od"] / 2), "steel k")
    cyl = sorted(pb["c"], key=lambda c: (c[7] != "wash", c[4] < 10))
    for c in cyl:
        if c[7] == "wash":
            d.rect(c[2] - c[5] / 2, -(c[3] + c[4]), c[2] + c[5] / 2, -(c[3] - c[4]), "galv k")
    sh = next(c for c in pb["c"] if c[4] == M16["r"])
    d.rect(sh[2] - sh[5] / 2, -(Z_HB + M16["r"]), sh[2] + sh[5] / 2, -(Z_HB - M16["r"]), "steel")
    for c in pb["c"]:
        if c[7] == "bolt" and c[4] != M16["r"]:
            d.rect(c[2] - c[5] / 2, -(c[3] + c[4]), c[2] + c[5] / 2, -(c[3] - c[4]), "steel k")
    d.line(y0w, -Z_HB, y1w, -Z_HB, "cl n")
    hw = next(c for c in pb["c"] if c[7] == "wash" and c[4] == M16["hw_r"])
    nut = max((c for c in pb["c"] if c[7] == "bolt"), key=lambda c: c[2] * dd)
    head = min((c for c in pb["c"] if c[7] == "bolt" and c[4] != M16["r"]), key=lambda c: c[2] * dd)
    R = y1w + 6
    lab = [(head[2], Z_HB + head[4] - 2, f"M16 × {BOLT_L} (F1), head outside"),
           (hw[2], Z_HB + hw[4] - 2, f"{2 * M16['hw_r']} OD washer under the head, over|the {cs['slot_w']} slot: a {FEELER} feeler passes under it"),
           (c[2] if False else slv["c"][0][2], Z_HB + SLEEVE_X["od"] / 2 - 1, f"sleeve {SLEEVE_X['od']} OD × {(SLEEVE_X['od'] - SLEEVE_X['id']) / 2:.1f}, "
            f"{SLEEVE_X['L']:g} long (F1t):|{SLEEVE_X['L'] - CL['t']:g} longer than the cleat is thick"),
           ((lb[2] + lb[3]) / 2, Z_HB - cs["slot_w"] / 2 - 10, f"cleat leg B ({mk('xcs')}), {CL['t']} thick,|{cs['slot_w']} slot"),
           (w + dd * PT / 2, Z_HB - HOLE / 2 - 14, f"top purlin web {PT:g}, punched {HOLE}"),
           (nut[2], Z_HB - nut[4] + 2, f"{2 * M16['w_r']} OD washer and a normal|nut inside the C: tight")]
    ys = [Z_HB + 36, Z_HB + 22, Z_HB + 8, Z_HB - 8, Z_HB - 22, Z_HB - 36]
    for (px, pz, t), ty in zip(lab, ys):
        d.lead(px, -pz, R, -ty, t, 1.9)
    # the slot, seen from outside: cold and hot positions of the sleeve
    zt = -(Z_HB - 44) + 34                                  # top of this view
    hx0 = y0w + 4
    sz = zt + 40
    d.rect(hx0, zt, hx0 + cs["b"], zt + 80, "rail")
    d.line(hx0, zt - 6, hx0, zt + 86, "cl n")
    d.obround(hx0 + cs["c0"] - cs["slot_w"] / 2, sz - cs["slot_w"] / 2, hx0 + cs["c1"] + cs["slot_w"] / 2, sz + cs["slot_w"] / 2, "bg k")
    grow = GROW_C20                                          # the model's figure for the bolt at C20, hot
    d.circ(hx0 + cs["cold"], sz, SLEEVE_X["od"] / 2, "steel k"); d.circ(hx0 + cs["cold"], sz, M16["r"], "bg")
    d.circ(hx0 + cs["cold"] + grow, sz, SLEEVE_X["od"] / 2, "hid")
    d.hdim(hx0, hx0 + cs["c0"], zt - d.f(2.2), None, 1.8, ext=zt)
    d.hdim(hx0, hx0 + cs["c1"], zt - d.f(5.4), None, 1.8)
    d.hdim(hx0, hx0 + cs["cold"], zt + 80 + d.f(3), f"{cs['cold']} COLD", 1.8, ext=sz)
    d.hdim(hx0 + cs["cold"], hx0 + cs["cold"] + grow, zt + 80 + d.f(6.4), f"UP TO ABOUT {grow:.0f} HOT", 1.8, ext=sz)
    d.vdim(hx0 + cs["b"] + d.f(2), sz - cs["slot_w"] / 2, sz + cs["slot_w"] / 2, None, 1.8, ext=hx0 + cs["b"])
    d.arrow(hx0 + cs["b"] + d.f(9), zt + 8, 1, 0, 1.4)
    d.line(hx0 + cs["b"] + d.f(2), zt + 8, hx0 + cs["b"] + d.f(8), zt + 8, "o")
    d.text(hx0 + cs["b"] + d.f(2), zt + 8 - d.f(1.4), "TOWARD THE REAR", 1.7, "t")
    d.text(hx0 - 2, zt - d.f(9), f"LEG B FROM OUTSIDE, HEEL ON THE LEFT ({SLIDE})", 1.8, "tb")
    return d.svg((y0w - 8, -z1w - 10, y1w - y0w + 140, (zt + 80 + d.f(10)) + z1w + 10),
                 "Detail 3 - sliding crossing bolt")


# ---------------------------------------------------------------- tables
SETTING_HEAD = ["Line", "Web at y (outer face)", "Flanges toward", "Section", "Length", "x range", "Role", "Mark"]


def setting_table():
    role = {"edge": "edge purlin, on {b}", "wall": "wall purlin, under the side wall", "rail": "rail purlin"}
    key = {"edge": "ep", "wall": "wp", "rail": "lp"}
    rows = []
    for i, (w, dr, xa, xb, nm, t) in enumerate(LONG):
        b = f"B{1 if w < 0 else 2}"
        rows.append((f"L{i + 1}", sp(w), "−y" if dr < 0 else "+y", SEC, sp(xb - xa), f"{sp(xa)} to {sp(xb)}", role[nm].format(b=b), mk(key[nm])))
    for j, (w, dr) in enumerate(BEP):
        rows.append((f"B{j + 1}", sp(w), "−y" if dr < 0 else "+y", SEC, sp(X1 - X0), f"{sp(X0)} to {sp(X1)}",
                     f"base edge purlin, z 0 to {sp(Z_C)}, under L{1 if w < 0 else len(LONG)}", mk("bep")))
    return rows


PUNCH_HEAD = ["Mark", "Part", "Length", "Qty", "Hole pairs at (mm from the end named)", "Holes used"]


def punch_table():
    """Every hole pair the roll-former punches, read back from the bolts in the model."""
    ys = sorted({round(p["c"][0][2], 1) for p in of("cb")} | {round(p["c"][0][2], 1) for p in of("ecb") if p["through"][0] == "cp"})
    edge = sorted({round(p["c"][0][2], 1) for p in of("ecb") if p["through"][0] == "cp"})
    ex = sorted({round(p["c"][0][1], 1) for p in of("ecb") if p["through"][0] == "bep"})
    lx = sorted({round(p["c"][0][1], 1) for p in of("pb")})
    wx = sorted({round(p["c"][0][1], 1) for p in of("pbw")})
    L = lambda xs, x0: ", ".join(sp(x - x0) for x in xs)
    up, lo = f"the upper hole ({HOLE_IN} from the top)", f"the lower hole ({HOLE_IN} from the bottom)"
    edge_s = " and ".join(sp(y + CP_HALF) for y in edge if y < 0) if len(edge) else ""
    return [
        (mk("cp"), f"Cross purlin C1 to C{len(CPX)}", sp(2 * CP_HALF), n("cp"), f"From either end ({len(ys)} pairs, the same both ways): {L(ys, -CP_HALF)}",
         f"Both holes at {sp(edge[0] + CP_HALF)} and {sp(edge[-1] + CP_HALF)} (edge brackets); the rest {up} only (crossing cleat leg A)"),
        (mk("bep"), "Base edge purlin B1, B2", sp(X1 - X0), n("bep"), f"From the front end, x = {sp(X0)} ({len(ex)} pairs): {L(ex, X0)}", "Both holes (edge brackets)"),
        (mk("lp"), f"Rail purlin {ln(ROLE_LINES['rail'])}", sp(X1 - X0), n("lp"), f"From the front end, x = {sp(X0)} ({len(lx)} pairs): {L(lx, X0)}",
         f"{lo[0].upper() + lo[1:]} only (crossing cleat leg B)"),
        (mk("wp"), f"Wall purlin {ln(ROLE_LINES['wall'])}", sp(X1 - XT), n("wp"), f"From the front end, x = {sp(XT)} ({len(wx)} pairs): {L(wx, XT)}",
         f"{lo[0].upper() + lo[1:]} only (crossing cleat leg B)"),
        (mk("ep"), f"Edge purlin {EDGE_L}", sp(X1 - XT), n("ep"), "No holes", "Screwed down to the base edge purlins"),
        (mk("nog"), "Noggins (all rows)", "to suit", n("nog"), "No holes", f"Cleats are screwed ({mk('ns')})"),
    ]


def punch_note():
    h = hp("first pieces")
    return (f"The roll-former punches every hole: pairs of {HOLE} holes in the web, {HOLE_IN} in from the top and the bottom ({HOLE_CC} apart). "
            f"First pieces (hold point {h}): roll and punch one {mk('lp')} and one {mk('bep')}, lay them side by side and check the hole pairs "
            f"against each other, and an {mk('wp')} the same way, before you roll the rest. Paint FRONT on the front end of every {mk('lp')}, "
            f"{mk('wp')} and {mk('bep')} as it comes off. The hole pairs are the same both sides of the oven: a right-hand piece is the same "
            f"part turned upside down (top to bottom), never end for end.")


def pack_table():
    """Slab survey sheet: one column per cross purlin, one row per pack line; blanks for the levels. Every pack sits centred
    on the cross purlin's web line (one row of x), unless the model ever puts the base edge purlin packs elsewhere."""
    head = ["Pack line, y"] + [f"C{k + 1}" for k in range(len(CPX))]
    if all(abs(PACK_XC[k] - PACK_XE[k]) < 0.5 for k in range(len(CPX))):
        rows = [["pack x, on the web line"] + [sp(PACK_XC[k], 0) for k in range(len(CPX))]]
    else:
        rows = [["pack x, crossings"] + [sp(PACK_XC[k], 0) for k in range(len(CPX))],
                ["pack x, edges (B1, B2)"] + [sp(PACK_XE[k], 0) for k in range(len(CPX))]]
    for y in PACK_Y:
        rows.append([f"{PACK_LINE[y]}, {sp(y, 0)}"] + [""] * len(CPX))
    return head, rows


CUT = _SCHED["CUT"]
SHEET = _SCHED["SHEET"]
INSUL = _SCHED["INSUL"]
FIX = _SCHED["FIX"]
ORDER = _SCHED["ORDER"]
LEVELS = [(f"Slab top at the datum spot (the {sp(SHIM)} mm pack)", f"about {sp(-SHIM)}"),
          (f"Bottom of the side and apron flashings {mk('fls')}, {mk('fla')} (they never move)", sp(FLS_BOT)),
          ("Underside of the cross purlins and the base edge purlins (top of the packs): the datum", "0"),
          (f"Bottom of the rear flashing {mk('flr')}: it moves with the purlins, so it stays off the slab", sp(FLR_BOT)),
          ("Top of the cross purlins" + (" = underside of the top purlins (straight on them)" if Z_S == Z_C else ""), sp(Z_C)),
          (f"Top of the corner covers {mk('cpc')} beside the apron", sp(Z_C + CORNER["t"]))]
if Z_S != Z_C:
    LEVELS.append(("Underside of the top purlins", sp(Z_S)))
LEVELS += [("Top of the strips", sp(Z_ST))]
LEVELS += ([(f"Top of the top purlins = top of the wool ({sp(Z_W1 - Z_W0)} of rockwool slab, {WOOL_T}, rasped flush)", sp(Z_P))] if WOOL_FLUSH else
           [(f"Top of the insulation ({sp(Z_W1 - Z_W0)} of rockwool slab)", sp(Z_W1)), ("Top of the top purlins", sp(Z_P))])
LEVELS += [("Floor (top of the pans, lying on the wool)", sp(Z_PAN)),
           (f"Top of the threshold covers {mk('tcv')}", sp(Z_P + TCOVER["t"])), (f"Top of the apron plates {mk('chq')}", sp(Z_P + CHQ_T)),
           (f"Base of the side and rear wall panels (track {TRACK['t']:g} + gasket {GASKET:g})", sp(Z_WALL)),
           (f"Base of the front wall panels beside the doors (track {TRKF_T:g} + gasket {GASKET:g})", sp(Z_WALL_F)),
           ("Top of the transfer car cross rails", sp(Z_P + XR["t"])),
           ("Underside / top of the V rail base bars", f"{sp(Z_PLB)} / {sp(Z_PLT)}"), ("Top of the flat rail", sp(Z_F)),
           ("Top of the V rail (measure the first one)", f"about {Z_V:.0f}")]
LEVELS.sort(key=lambda r: float(re.search(r"-?\d+(?:\.\d+)?", re.sub(r"\s", "", r[1].replace("−", "-"))).group()))  # bottom to top

NOG_X = sorted({r[0] for r in NOG})
HOLDS = [f"Hold point {h} · {when}. {text}" for h, when, text in _HOLDS]
RULES = [f"Site rule · {ph_name_n(ph)}. {text}" for ph, text in sorted(_RULES, key=lambda r: r[0])]
_v = sorted({abs(v) for v in VR})
_webs = sorted({abs(l[0]) for l in LONG if l[4] != "edge"})            # the top purlin webs the crossing packs sit under
_tc = TCOVER


def _datum_rule():
    """The datum packing rule, as the model words it (the cross purlin connection check, else the slab hold point)."""
    for s in [fill(c["check"]) for c in _parts.CONNS if c["id"] == "cross"] + [t for _, w, t in _HOLDS if "slab" in w]:
        m = re.search(r"(pick a datum spot for a .*?any lower, stop and ask\.)", s, re.I)
        if m:
            return m.group(1)[0].upper() + m.group(1)[1:]
    raise SystemExit("plans.py: the model no longer words the datum packing rule")


DATUM_RULE = _datum_rule()
_galv = next(r for r in ORDER if str(r[0]).startswith("Finish:"))          # the finish, from the stock order
_coil = []                                                                          # parts rolled from the coil: no finish needed
for _r in CUT:
    _mk = re.sub(r"[a-z]+$", "", _r[0])
    if _r[1].startswith(SEC.replace(" × ", " x ")) and _mk not in _coil:
        _coil.append(_mk)
_coil.sort(key=lambda m: int(re.sub(r"\D", "", m) or 0))
NOTES = HOLDS + RULES + [
    f"x is measured from the door line: the outside face of the oven's front wall panel, positive into the oven. The frame runs from x = {sp(X0)} "
    f"to {sp(X1)}. y is measured from the oven centreline: the platform is {sp(2 * EDGE)} wide. Levels are measured up from the underside of the "
    f"cross purlins on their packs (0).",
    f"Slab survey and packs (hold point {hp('slab')}): before anything goes down, mark out the cross purlin lines and take a level at all "
    f"{n('shim')} pack spots (table on sheet 02). {len(PACK_YI)} under each cross purlin, one where each top purlin web crosses it (webs at "
    f"y = {seq([pm(y) for y in _webs])}): chalk both web lines on the slab and centre the pack on the cross, so half of it shows past the cross "
    f"purlin web. {PACK_EDGE} under each base edge purlin at every cross purlin (y = {pm(PACK_YE[-1])}), on the same web line, flush with the "
    f"platform edge. {DATUM_RULE} Packs are {PACK_SZ} × {PACK_SZ} steel plates of {seq([f'{v:g}' for v in PACK_PLATES])}, at most {MAXPL} to a "
    "pack, thickest on top, with a dab of construction adhesive under each. No grout.",
    f"Setting out: mark the door line and the two base edge purlin webs ({pm(BEP_W)}, outer faces). Lay the base edge purlins B1 and B2 on their "
    f"packs, open side out, then the cross purlins C1 to C{len(CPX)} with their webs at the x on sheet 02, flanges toward the door except "
    f"C{len(CPX)}. Square the frame (diagonals about {sp(round(DIAG))}, equal within {SQUARE_TOL}) and level it before you tighten the edge "
    f"brackets (hold point {hp('square and level')}). Every top purlin web then lines up with its punched holes.",
    f"Edge brackets {mk('ecl')} ({n('ecl')}): one in each corner where a cross purlin meets a base edge purlin, on the outer faces of both webs. "
    f"{ECB_LEG} M16 × {BOLT_L} through each leg and both punched holes, nuts inside the cross purlin and on the base edge purlin's open side. All tight: "
    f"the base frame stays cold. The cross purlin ends stop {sp(BEP_W - CP_HALF)} short of the base edge purlin web.",
    f"Crossing cleats: one at every crossing of a cross purlin with a rail or wall purlin ({n('xcf') + n('xcs')}), in the corner on the outer faces of "
    f"the two webs. Leg A bolts to the cross purlin's upper punched hole in phase {PH['cb']}. Leg B bolts to the top purlin's lower punched hole "
    f"({LEGB_UP} up the cleat) in phase {PH['pb']}, after the strips, {CB_PER} M16 each leg. Fixed cleats {mk('xcf')} ({n('xcf')}, round holes, "
    f"bolts tight): {FIX_AT}. Sliding cleats {mk('xcs')} ({n('xcs')}): {SLIDE}, with a {CL_SLIDE['slot_w']} slot in leg B, bolt centres "
    f"{CL_SLIDE['c0']} to {CL_SLIDE['c1']} from the heel. {NOCLEAT} has no cleats: the top purlins just rest on it.",
    f"Top purlins sit straight on the cross purlins, with nothing between. {PHU('lp')}: set each rail purlin {mk('lp')} "
    f"({ln(ROLE_LINES['rail'])}) and wall purlin {mk('wp')} ({ln(ROLE_LINES['wall'])}) with its web against leg B of every cleat; no bolts "
    f"yet: the strips go in first. Edge purlins {mk('ep')} ({EDGE_L}) sit web over web on the base edge purlins with no cleats: {EPS_N} {mk('eps')} "
    f"screws each, down through the bottom flange into the base edge purlin's top flange, {sp(PB / 2)} out from the web, every "
    f"{sp(_parts.EPS_X[1] - _parts.EPS_X[0])} from x = {sp(_parts.EPS_X[0])} to {sp(_parts.EPS_X[-1])}. Drive them from outside, through the "
    "open side, with a right-angle drill or a stubby driver, before the flashing. Then set the rail rivnuts (see Rail bolts).",
    f"Bearing stiffeners {mk('bsc')} ({n('bsc') + n('bsl')}, {BEAR['leg']} × {BEAR['leg']}, {BEAR['t']} folded): the rail purlins end "
    f"{sp(CPX[0] - X0)} past C1's web, so a wheel on the apron loads the web beside its cut end. {PHU('bsc')}: one inside C1 under each rail "
    f"purlin web, turned upright through its open side and tapped tight, {n('bscs') // n('bsc')} {mk('bscs')} through C1's web from behind. "
    f"{PHU('bsl')}: one inside the front end of each rail purlin, over C1's web, slid in on the bench, {n('bsls') // n('bsl')} {mk('bsls')} "
    f"through the purlin web from outside. Cut each to the measured clear height (Section B-B, sheet 09).",
    f"Strips {mk('strip')} ({n('strip')}, {SHEET_T:g} galv) go down in {ph_name('strip')}, in the {len(STRIPS)} bays between the top purlins, on the "
    f"cross purlin flanges, before the top purlins are bolted down: a bolt head would stop a strip going in. No holes, no notches. Edges: {STRIP_GAP} from a purlin's lips, {sp(WEB_GAP)} from a web with cleats, and at the cross purlin "
    f"ends beside {EDGE_L}. They run from x = {sp(STRIP_X0)} ({sp(C2_BEAR)} on the C2 flange) to {sp(X1)}; end joints butt on the middle of the "
    f"{seq([f'C{k + 1}' for k in STRIP_JOINT_CPS])} flanges. Screws {mk('ss')} ({n('ss')}) into the cross purlin flanges on {cn(SS_CPS)}, at most "
    f"{SS_PITCH} apart across each strip ({SS_PITCH_FIX} or closer on {SS_FIX_CP}) and a row {SS_ROW} each side of every joint. The flush noggins at "
    f"x = {seq([sp(x) for x in NOG_PRESS])} press the strip down {SHEET_T:g} where they cross it: no screws there. The rear closer sits on the "
    f"strips over C{len(CPX)}, {SHEET_T:g} proud of the purlin tops.",
    f"Bolting the top purlins down, {ph_name('pb')}, once the strips are in: every top purlin to leg B of its cleats ({n('pb') + n('pbw')} M16); "
    f"the bolt pulls the web onto leg B. At the {n('xcf')} fixed crossings also drive {FXS_N} {mk('fxs')} screws each ({n('fxs')}) down through the top purlin's "
    f"bottom flange into the cross purlin's top flange, {FXS_AT}, with a right-angle drill from the open side.",
    f"Setting a sliding bolt (sheet 08): drop the sleeve {mk('slv')} ({SLEEVE_X['L']:g} long) into the slot so it stands on the purlin web. Bolt "
    f"through it with the {2 * M16['hw_r']} OD washer under the head, and a {2 * M16['w_r']} OD washer and a normal nut inside the C. Set the sleeve "
    f"{CL_SLIDE['cold']} from the heel ({CL_SLIDE['cold'] - CL_SLIDE['c0']} from the heel end of the slot) at {COLD_RANGE}, then do the nut up tight. "
    f"The nut clamps the sleeve, not the cleat: the sleeve is {SLEEVE_X['L'] - CL['t']:g} longer than the cleat is thick, so the cleat slides between "
    f"the web and the washer: a {FEELER} feeler passes under the washer (hold point {hp('closing up')}).",
    f"Noggins {mk('nog')} ({n('nog')} pieces) in rows at x = {seq([sp(x) for x in NOG_X])}, between the top purlin webs, tops flush with the purlins "
    f"(the rear closer {SHEET_T:g} higher, on the strips). Measure web to web on site and cut {2 * NOG_END:g} short. Cope the end that meets the open side "
    f"of a purlin (sheet 08). Noggin cleats {mk('ncl')}: {NCL_SCR} F3c per leg. Where two cleats sit back to back on one web, {BTB_HOLD} and drive {NS3_N} F3e "
    f"through all three from one side, {BTB_FROM}. On outside faces the cleat screws go in from outside (F3a). The apron front noggin is screwed down into C1. Door-post stiffeners "
    f"{mk('stf')} go inside the x = 0 noggins on the bench, before the noggin goes in.",
    f"Insulation: fill the inside of every C with soft stone-wool roll ({mk('soft')}) first, folded double and pushed in past the lips, cut round the "
    f"nuts and stiffeners. Then rockwool slab on the strips between the top purlins, cut square, tight to the web on the closed side and to the lips on "
    f"the open side: layer 1 {mk('wool1')} {SLAB['T']} thick, notched round each cleat, then layer 2 {mk('wool2')} {SLAB2['T']} thick, joints staggered "
    f"{sp(WOOL_STAG)}. Layer 2 stands about {sp(WOOL_PROUD, 0)} proud: rasp it flush with the purlin tops with a board run along the purlins "
    f"({RASP} is fine, never proud). The floor pans lie on the wool. No {SLAB2['T']} slabs? Lay two of {SLAB['T']} and a third layer of {THIRD}, "
    "rasped flush.",
    f"Expansion: the top purlins are held at {FIXED}, in front of the door line, and slide on their sleeves everywhere else. When the oven is hot they "
    f"grow toward the rear: about {GROW_C20:.0f} at C{SLIDE_K[-1] + 1} (the slot allows {CL_SLIDE['c1'] - CL_SLIDE['cold']}) and about "
    f"{GROW_REAR:.0f} at x = {sp(X1)}. Keep everything at least {REAR_FREE} clear behind x = {sp(X1)}: the purlin ends, the rear closer and the rear "
    f"flashing move. The cross purlins, base edge purlins and edge purlins stay cold. The rear closer has no cleats at the edge purlins: it slides past them.",
    f"Rails: two lane rails and four cross rails. The lane rails are on the right-hand side, looking in through the oven door, in line with the booth's oven lane; the booth's and the car's packs count y the other way (their +{V_LANE} is −{V_LANE} here). V rail at y = {sp(V_LINE)}: {VR_ANG} angle stitch welded to a {BASE_W} × {BASE_T} base bar on two loose packer "
    f"strips, top about {Z_V:.0f} (measure the first one), in {len(V_SEGS)} hot pieces with a {2 * V_GAP} gap at each cross rail. Flat rail at y = {sp(F_LINE)}: {FRW} × {FRT} flat on a folded "
    f"channel, top {sp(Z_F)}, in {len(F_SEGS)} pieces. Both rail lines sit {RAIL_IN} in from the purlin web's outer face, on the flat of the flange. End stops {mk('stop')} "
    f"stand behind each rail, bolted to the purlin web (detail 6, sheet 14), top {STOP_TOP:.0f}, with a buffer on each face (hold point {hp('engineer')}).",
    f"Rail bolts (sheet 07): V rail, {F5_BOLT} into steel rivnuts ({mk('rn')}), {BASE_BOLT_Y} off the rail line; hot bars have the middle bolt in a round "
    f"{FIX_HOLE} hole (fixed), the rest in {HOT_SLOT[1]} × {HOT_SLOT[0]} slots, each on a sleeve F5s {SLEEVE['L']:g} long standing on the rivnut head, {sp(SLEEVE_FLOAT)} proud of the bar: "
    f"the bolt is tight and the bar slides; every sleeve within {SLEEVE_TOL} of its slot centre, about {F5_NM} Nm. Flat rail, M10 × 50 countersunk ({mk('frb')}), {F_BOLT_Y} off the line, heads flush: middle one tight, "
    f"slotted ones nipped up and backed off a quarter turn. Cross rails, M6 countersunk ({mk('xrs')}), heads flush: the one at y = 0 tight, the slotted ones the same quarter turn back. High-temperature threadlocker on all "
    f"(hold point {hp('ordering')}). Mark the rivnuts from the finished rails, clamped on the bare purlins on their line; set them at the end of phase {PH['lp']}, before the strips and the soft roll.",
    f"Transfer car and the V rail gaps (sheet 14): the car runs on the four cross rails {mk('xr')}, through the {2 * V_GAP} gaps in the V rail. It carries its own hinged fillers, which drop into the gaps when it is "
    f"right across and stand on the cross rails on two 3 mm edges 47 apart. {_parts.GAP_RULE} If the car is out of the oven, no rack goes past the first gap. Order of work: the car's pack, rev D.",
    f"Floor pans ({PAN_T:g} sheet) lie loose on the wool: never screw or seal them down. Their long edges lie on the rail purlin flanges: under the base bar both sides of the V rail, 4 clear of the flat "
    f"rail's channel, and butted with a {PAN_BUTT} gap over {ln(ROLE_LINES['rail'][2:])}. They start at x = {sp(PANX0)}: lay each run's front "
    f"piece to a line. Runs 2 to 4 stop {33 - XR['w'] // 2} clear of each cross rail. The two outer runs lap {PAN_LAP}, door-end piece on top; the first piece is notched at the front wall ({mk('pann')}) and each upper "
    f"piece's last {PAN_LAP} is notched {PAN_LAP_TRIM} in from the upstand face. Threshold covers {mk('tcv')} ({n('tcv')}, {_tc['t']:g} chequer "
    f"plate) close the wool beside the doors: {n('tcs') // n('tcv')} {mk('tcs')} each, {TCS_NOG} into the front closer "
    f"and {TCS_WP} into the wall purlin (sheet 09).",
    f"Walls: the side walls stand loose in a {TRACK['t']:g} galv base track ({mk('trk')}) on the wall purlins, screwed at y = {pm(SIDE_TSF_Y[-1])} (wafer "
    f"heads), on a glass-fibre gasket (N3). The side tracks and gasket run {sp(TRACK['side_x1'] - WALL['rear'][1])} past the rear wall, to x = "
    f"{sp(TRACK['side_x1'])}, in two {sp(TRACK['joint'])} lengths butted at x = {sp(TRACK['joint'])}. The front wall beside the doors stands in a "
    f"{TRKF_T:g} galv track {mk('trkf')}, {n('tsfa') // n('trkf')} {mk('tsfa')} into the x = 0 noggin at |y| {seq([sp(y) for y in TRACK_F['sy']])}: "
    f"the oven's fixed point. Its legs bear on the panel and take the side and rear walls' drag ({TSL_FACE} {mk('tsl')} each face only locate it); "
    f"the front wall stands {sp(WALL_F_UP)} higher than the side walls (hold point {hp('RDM doors')}). The rear track is screwed to the rear panel only, loose on its noggin. Keep the "
    f"rear outer cladding {REAR_FREE} clear of the floor's rear end.",
    f"Flashings ({FLASH['t']:g} galv): the side flashing {mk('fls')} runs {FLASH['up']} up behind the cladding (loose), {FLASH['top']} over the edge purlin "
    f"and down over the open sides of the edge purlin and the base edge purlin to {sp(FLS_BOT)} (about {sp(FLS_BOT + SHIM)} above the slab at the "
    f"{sp(SHIM)} mm pack), with a {FLASH['hem']} hem. Screw it to the edge purlin's top and bottom lips and the base edge purlin's bottom lip "
    f"({sp(FL_SCREW_Z[0])} up); lap the lengths {FLASH['lap']}. The apron flashing {mk('fla')} covers the base edge purlin from x = {sp(X0)} to {sp(XT)}. "
    f"At the front corners each runs on {FL_RET} and folds round to close an open purlin end: the side flashing the edge purlin's at "
    f"x = {sp(EDGE_X0)}, the apron flashing the base edge purlin's at x = {sp(X0)}. These never move. The rear flashing {mk('flr')} hangs over the rear closer, the purlin ends and C{len(CPX)}, down to {sp(FLR_BOT)} (about "
    f"{sp(FLR_BOT + SHIM)} above the slab at the {sp(SHIM)} mm pack), with {FLASH['ret']} returns lapped loose at the corners. It is screwed to the "
    "rear closer only, so it moves with the purlins and never touches the slab (sheet 06, detail 4).",
    "Heat: every top purlin web crosses the full insulation and sits straight on a cross purlin, so it carries heat from the pans down into the base "
    "frame. The cross purlins, the packs and the slab under them will run warm. That is fine for the steel and the concrete.",
    f"Apron: the rail purlins run {sp(-X0)} in front of the door line in one length, with two rows of noggins (x = {sp(X0)} and "
    f"{sp(sorted(NOG_X)[1])}) and {CHQ_T} mm sheet plates ({mk('chq')}) between and beside the apron rails: put grit in the paint, smooth sheet is slippery. Outside the outer rail purlins, "
    f"corner covers {mk('cpc')} ({n('cpc')}, two layers of 3 sheet) lie {sp(Z_P - Z_C)} lower, on C1's top flange, the base edge purlin's "
    f"and a ledge {mk('cpl')} screwed to the front closer's outer face ({n('cpls') // n('cpl')} {mk('cpls')}): {n('cpcs') // n('cpc')} {mk('cpcs')} "
    f"each, in {ph_name('cpc')}. They go on before the first rack (hold point {hp('first rack')}).",
    f"{_galv[0]} (hold point {hp('ordering')}). The purlins and noggins ({seq(_coil)}) are rolled from your "
    "coil and need nothing.",
    f"Brackets: {mk('xcf')}, {mk('xcs')}, {mk('ncl')}, {mk('stf')}, {mk('ecl')}, {mk('bsc')} and {mk('cpl')} are folded in-house from your 3 mm strip (one 90° fold, inside radius about 3) "
    "to the files in brackets-dxf. Outside sizes as given here. Half of each handed bracket is folded the other way. The end stops are cut from the booth's spare 150 × 75 × 10 angle. "
    "3 mm folded cleats in place of 6: tell the engineer (hold point "
    f"{hp('engineer')}).",
]

# Sheet 01 holds the hold points, the site rules and the rest of the notes; these general notes print beside their drawing instead
# (numbered as in NOTES, and listed on sheet 01 by title). Each: the start of the note, its drawing, its title on sheet 01.
NOTE_AT = [("Top purlins sit straight", "purlins", "Top purlins"), ("Bearing stiffeners", "purlins", "Bearing stiffeners"),
           ("Bolting the top purlins down", "purlins", "Bolting the top purlins down"), ("Noggins", "purlins", "Noggins"),
           ("Setting a sliding bolt", "slide", "Setting a sliding bolt"), ("Floor pans", "pans", "Floor pans"),
           ("Apron:", "pans", "Apron"), ("Rails:", "vrail", "Rails"), ("Rail bolts", "vrail", "Rail bolts"),
           ("Transfer car", "cross", "Transfer car and the V rail gaps")]
NOTE_AT = [[note_no(s) - 1, k, t] for s, k, t in NOTE_AT]

GIRTH = PD + 2 * PB + 2 * PL
COVER = (f"For the RDM electric box oven (RDM drg 36482 rev C), run at {OVEN_C} °C with {OUTER_T} mm outer insulation. Platform {sp(X1 - X0)} × "
         f"{sp(2 * EDGE)}, floor (top of the pans) {sp(Z_PAN)} above the underside of the cross purlins, which sit on steel packs "
         f"({sp(SHIM)} mm at the datum spot).")
BUILDUP = (f"steel packs on the slab ({n('shim')}); the base frame: {n('cp')} cross purlins (webs at x = {sp(CPX[0])}, {sp(CPX[1])}, then {sp(CPX[2])} to {sp(CPX[-2])} at "
           f"{sp(CPX[3] - CPX[2])}, and {sp(CPX[-1])}) and {n('bep')} base edge "
           f"purlins down the outer edges, joined by full-height edge brackets; crossing cleats bolted to the cross purlins; {len(LONG)} top purlins: "
           f"the {len(LONG) - len(ROLE_LINES['edge'])} rail and wall purlins straight on the cross purlins against leg B of the cleats, bolted to them "
           f"once the strips are in (fixed at {FIXED}, with {FXS_N} flange screws at each fixed crossing; sliding on sleeves from C{SLIDE_K[0] + 1}), and the "
           f"{len(ROLE_LINES['edge'])} edge purlins screwed down to the base edge purlins; bearing stiffeners in C1 and the rail purlins' front ends; {SHEET_T:g} strips between the top purlins, on the cross purlins; noggins; soft wool roll inside each C and rockwool slab "
           f"{WOOL_T} on the strips, rasped flush with the purlin tops; loose {PAN_T:g} mm floor pans lying on the wool, with threshold covers beside "
           f"the doors; a V rail and a flat rail bolted to the rail purlins, four cross rails for the transfer car, and end stops; the apron plates and corner covers; and base tracks for the oven walls. Every purlin is {SEC}, "
           f"rolled from the {GIRTH} coil and punched on the roll-former. Every purlin and cleat bolt is M16 with a normal nut; the rails bolt "
           f"down with M10 into rivnuts.")


def conn_rows():
    rows = []
    for c in _parts.CONNS:
        qty = str(_parts.conn_qty(_DB, c))
        plies = " + ".join(f"{n_} {t:g}" for n_, t in c["plies"])
        if "L" in c:
            fit = f'grip {c["grip"]:g}, needs {c["used"]:g} of {c["L"]}, {c["past"]:g} past the nut'
        else:
            fit = f'total {c["grip"]:g}'
        rows.append((fill(c["name"]), fill(c["fastener"]), plies, fit, qty,
                     fill(c["check"]) + ("" if c["access"] in ("", "—") else " Access: " + fill(c["access"]))))
    return rows


def captions():
    """Sheet captions for make_pdf.py, every number from the model."""
    pieces = _pan_pieces()
    return {
        "frame": f"Steel packs {mk('shim')} (dark squares, {n('shim')}): under each cross purlin centred where a top purlin web crosses it (chalk both web "
                 f"lines on the slab), and under the base edge purlins at every cross purlin, on the same web line. C1 to C{len(CPX) - 1} open toward the door; "
                 f"C{len(CPX)} is turned round, flush with the rear end. Heavy line = the web's outer face, the x given. Edge brackets {mk('ecl')} "
                 f"in red. Write the slab levels in the table below (note {note_no('Slab survey')}, hold point {hp('slab')}).",
        "sheet": f"The {n('strip')} strips are cut from {_SCHED['strip_sheets']} sheets of {sp(STRIP_SHEET[0])} × {sp(STRIP_SHEET[1])}, as below. "
                 f"Widths by bay: {strip_bays()}. Front pieces {sp(STRIP_FRONT_L)}, the rest {sp(max(STRIP_LENS))}. They go in before the top "
                 f"purlins are bolted down, laid from the middle bay outward (circled numbers): {ph_name('strip')}.",
        "purlins": f"The top purlins sit straight on the cross purlins (dashed), each web against leg B of its cleats. Fixed crossing cleats solid "
                   f"red, sliding cleats open. Bearing stiffeners {mk('bsl')} at the rail purlins' front ends (Section B-B, sheet 09). Dots = {mk('eps')} screws: edge purlins down to the base edge purlins, and {FXS_N} at each fixed crossing. "
                   f"Lines are web outer faces; the setting table gives every line.",
        "pans": f"Pans are loose and lie on the wool. The two outer runs: {len(pieces) - 1} pieces at {sp(pieces[0][1] - pieces[0][0])} and 1 at "
                f"{sp(pieces[-1][1] - pieces[-1][0])}, lapped {PAN_LAP} with the door-end piece on top. The three inner runs: {len(PAN_X)} pieces each, stopping at the cross rails. The first piece of each outer run is "
                f"notched at the front wall ({mk('pann')}). Threshold covers {mk('tcv')} beside the doors, corner covers {mk('cpc')} beside the apron. "
                f"Sections B-B and C-C: sheet 09.",
        "section": f"Section A-A is cut at x = {sp(CUT_X)}, through a slotted V rail bolt, looking toward the door: C{CUT_K + 1} and its crossing "
                   "cleats are beyond. The rails are on the right going in, so looking back out they show on the left. Cut parts have a heavy outline. The wool fills the bays right up to the pans. Oven wall and outer "
                   "insulation dashed.",
        "rear": f"Detail 4 is cut along the floor in the bay between {ln([i for i in ROLE_LINES['rail'] if LONG[i][1] > 0])}, looking toward the "
                f"left-hand side wall: C{len(CPX)}, the rear closer and the rear flashing cut.",
        "vrail": f"Detail 2 is the V rail on L4 (web at y = {sp(V_LINE + RAIL_IN)}); detail 7 the flat rail on L3 (web at y = {sp(F_LINE + RAIL_IN)}). Both rail lines are {RAIL_IN} in from the web's outer face. Insulation shown see-through.",
        "door": f"The rail purlins run through the door line in one length. Only the rails are cut there: square, with a "
                f"{sp(HOT0 - COLD1)} gap. Section C-C is cut at y = {pm(TH_YC)} through a threshold cover screw and the corner cover, looking toward "
                "the side wall; the other side of the doors is the same, mirrored. Both are marked on sheet 05.",
        "hot": f"Site rule, {ph_name_n(HOT_PH)}. {HOT_RULE}",
        "slide": f"Every sliding crossing ({n('xcs')}) is set the same way in {ph_name('slv')}: nut tight on the sleeve, set "
                 f"{CL_SLIDE['cold']} from the heel when cold; a {FEELER} feeler passes under the {2 * M16['hw_r']} OD washer.",
    }


def csv_out(path):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Mark", "Item", "Cut length / size (mm)", "Qty", "Where / notes", "Stock to order"])
        for m, s_, l, q, wh, st in CUT:
            w.writerow([m, s_, l, q, wh, st])
        for m, s_, sz, q, wh in SHEET:
            w.writerow([m, s_, sz, q, wh, ""])
        for m, s_, q, wh in INSUL:
            w.writerow([m, s_, "", q, wh, ""])
        for m, s_, q, wh in FIX:
            w.writerow([m, s_, "", q, wh, ""])
        w.writerow([])
        w.writerow(["", "Stock to order", "", "Qty", "", ""])
        for item, q in ORDER:
            w.writerow(["", item, "", q, "", ""])
        w.writerow([])
        w.writerow(["", "Tools", "", "How many / what for", "", ""])
        for tool, use in _SCHED["TOOLS"]:
            w.writerow(["", tool, "", use, "", ""])
        w.writerow([])
        w.writerow(SETTING_HEAD)
        for r in setting_table():
            w.writerow(r)
        w.writerow([])
        w.writerow(PUNCH_HEAD)
        for r in punch_table():
            w.writerow(r)


if __name__ == "__main__":
    drawings = {
        "frame": plan_frame(), "sheet": plan_strips(), "nest": strip_nest(), "purlins": plan_purlins(), "pans": plan_pans(),
        "section": section_aa(), "wall": detail_wall(), "vrail": detail_rail("Detail 2 - V rail"),
        "flat": detail_flat(), "cross": detail_cross(), "stop": detail_stop(), "fab2": fab2(),
        "door": detail_door(), "fab": fab(), "slide": detail_slide(), "rear": detail_rear(), "thresh": detail_thresh(),
    }
    ph, pr = pack_table()
    json.dump({"style": STYLE, "print_vars": PRINT_VARS, "drawings": drawings, "setting": setting_table(), "setting_head": SETTING_HEAD,
               "cut": CUT, "sheet": SHEET, "insul": INSUL, "fix": FIX, "notes": NOTES, "holds": [list(h) for h in _HOLDS], "order": ORDER,
               "levels": LEVELS, "conns": conn_rows(), "punch": punch_table(), "punch_head": PUNCH_HEAD, "punch_note": punch_note(),
               "packs": {"head": ph, "rows": pr}, "captions": captions(), "phases": _parts.PHASES, "cover": COVER, "buildup": BUILDUP,
               "tools": _SCHED["TOOLS"], "rules": [list(r) for r in _RULES], "note_at": NOTE_AT},
              open(os.path.join(OUT, "plans.json"), "w"))
    csv_out(os.path.join(OUT, "oven-floor-cutting-list.csv"))
    _nostyle = sorted({k for k in _KEY if k not in STY and k not in BOLTS and k not in SKIP})
    if _nostyle:
        print("WARNING: part types with no drawing style (add them to STY, BOLTS or SKIP):", ", ".join(_nostyle))
    print("parts.js", _parts.export(_DB, os.path.join(OUT, "parts.js"), _SCHED["LISTQ"]), "bytes,", len(_DB.parts), "parts,", len(_parts.clashes(_DB)), "clash groups")
    for k, v in drawings.items():
        print(k, f'1:{v["sc"]}', f'{v["wmm"]:.0f} x {v["hmm"]:.0f} mm')
