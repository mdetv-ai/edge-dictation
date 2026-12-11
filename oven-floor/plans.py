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
import parts as _parts
_DB = _parts.build()
_SCHED = _parts.schedules(_DB)
_HOLDS = _parts.holds(_DB)
_KEY = [T["key"] for T in _DB.types]
RAILS = VR
SEC = f"C{PD} × {PB} × {PL} × {PT:g}"                    # the one purlin section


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
PACK_Y = sorted({round((p["b"][0][2] + p["b"][0][3]) / 2, 1) for p in of("shim")})
PACK_X = {}                                                    # cross purlin index -> pack centre x
for p in of("shim"):
    m = re.search(r"C(\d+)", p["l"])
    PACK_X[int(m.group(1)) - 1] = round((p["b"][0][0] + p["b"][0][1]) / 2, 1)
PACK_YI = [y for y in PACK_Y if abs(y) < BEP_W]                # under the cross purlins
PACK_YE = [y for y in PACK_Y if abs(y) >= BEP_W]               # under the base edge purlins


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
AIR = Z_P - Z_W1                                               # still air between the slab top and the pans
WEB_GAP = CL["t"] + STRIP_GAP                                  # strip edge to a web that carries a cleat
EPS_N = n("eps") // max(1, len(ROLE_LINES["edge"]))
SIDE_TSF_Y = sorted({abs(p["c"][0][2]) for p in of("tsf") if p["l"].startswith("Side")})
STOP_TOP = Z_PLT + STOP["leg"]
DIAG = math.hypot(X1 - X0, 2 * EDGE)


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
.galv{fill:var(--galv);stroke:var(--ink)}.wool{fill:var(--wool);stroke:var(--ink)}.blk{fill:var(--board);stroke:var(--ink)}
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
    def __init__(s, sc):
        s.sc, s.e = sc, []

    def f(s, mm):
        return mm * s.sc

    def rect(s, x0, y0, x1, y1, c):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
        s.e.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1-x0:.1f}" height="{y1-y0:.1f}" class="{c}"/>')

    def poly(s, pts, c, closed=True):
        s.e.append(f'<{"polygon" if closed else "polyline"} points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" class="{c}"/>')

    def line(s, x0, y0, x1, y1, c="o"):
        s.e.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" class="{c}"/>')

    def circ(s, x, y, r, c="o"):
        s.e.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" class="{c}"/>')

    def obround(s, x0, y0, x1, y1, c):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
        r = min(x1 - x0, y1 - y0) / 2
        s.e.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1-x0:.1f}" height="{y1-y0:.1f}" rx="{r:.1f}" class="{c}"/>')

    def text(s, x, y, txt, mm=2.5, c="t", a="start", rot=None):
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
STY = dict(slab="slab", cp="pur", bep="pur", ecl="rail", shim="pk", xcf="rail", xcs="rail", lp="steel", wp="steel", ep="steel",
           strip="galv", nog="pur", ncl="rail", stf="rail", soft="soft", wool1="wool", wool2="wool", pan="galv", pann="galv",
           bp="steel", run="steel", vr="rail", stop="steel", bpc="steel", runc="steel", vrc="rail", chq="pur", trk="galv",
           gsk="blk", fls="galv", fla="galv", flr="galv", panel="gh", outer="gh")
BOLTS = {"ecb", "cb", "pb", "pbw", "slv", "eps", "ss", "ns", "ns3", "nso", "nps", "rn", "rns", "rnc", "cs", "tsf", "tsl"}
SKIP = {"cslot", "pslot", "weld", "rweld"}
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


def proj(d, view, cut, depth, win, keys=None, skip=(), over=None):
    """Draw the model's parts in section, clipped to win = (h0, h1, v0, v1) in model mm.
    'yz': looking toward the door (-x), y to the right: what lies up to `depth` beyond the plane x = cut.
    'xz': looking toward +y, x to the right: what lies up to `depth` beyond the plane y = cut.
    Parts the plane cuts get a heavy outline; nearer parts are drawn over farther ones."""
    h0w, h1w, v0w, v1w = win
    items = []
    for p in _DB.parts:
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
                el = f'<circle cx="{hc:.1f}" cy="{-vc:.1f}" r="{extra[1]:.1f}" class="{c}"/>'
            elif kind == "prism" and view == "yz":
                el = f'<polygon points="{" ".join(f"{y:.1f},{-z:.1f}" for y, z in extra)}" class="{c}"/>'
            else:
                el = f'<rect x="{h0:.1f}" y="{-v1:.1f}" width="{h1 - h0:.1f}" height="{v1 - v0:.1f}" class="{c}"/>'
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
    return [(c - o, zf(h - o)), (c, zf(h)), (c + o, zf(h - o)), (c + i_, zf(0)), (c, zf(h - 6 * 2 ** 0.5)), (c - i_, zf(0))]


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
    br = first("ecl", lambda p: f"C{kb + 1}," in p["l"] and "left" in p["l"])["b"][0]
    kp = 5
    we, de = BEP[0]
    y0 = EDGE + d.f(10)
    band(d, [(CPX[2], 1650,
              f"Cross purlins {mk('cp')}, {SEC} × {sp(2 * CP_HALF)}, {n('cp')} off, all punched the same (sheet 08). "
              f"Heavy line = web (outer face); arrows = the way the flanges point. C{len(CPX)} is turned round, flush with the rear end. "
              f"Ends {sp(BEP_W - CP_HALF)} short of the base edge purlin webs."),
             (PACK_X[kp], -PACK_YI[0],
              f"Steel packs F7, {PACK_SZ} × {PACK_SZ} (dark squares), {n('shim')} off: {len(PACK_YI)} under each cross purlin, "
              f"centred under the top purlin flanges; {PACK_EDGE} under each base edge purlin at every cross purlin, flush with the "
              f"platform edge. Level all {n('shim')} spots on the slab first (table below, note {note_no('Slab survey')})."),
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
           f"Screws F3b {SS_NAME} (dots), {n('ss')}: into the cross purlin|flanges, at most {SS_PITCH} apart across each strip, on "
           f"{cn(SS_CPS)};|none under the noggins", 2.1)
    xd0, xd1 = DIPS[0]
    d.lead((xd0 + xd1) / 2, mid(5) + 150, 250, mid(5) + 60,
           f"Shaded: pressed down {SHEET_T:g} under the|flush noggins (dashed) at x = {seq([sp(x) for x in NOG_PRESS])}", 2.1)
    d.lead(X1 - 40, mid(2), X1 - 380, mid(2) + 120, f"Rear closer (dashed) sits on the|strips over C{len(CPX)}, {SHEET_T:g} proud", 2.1, "end")
    d.lead(7000, mid(1) + 150, 6900, mid(1) - 60,
           f"Strip edges: {STRIP_GAP} from a purlin's lips, {sp(WEB_GAP)} from a web with cleats|"
           f"({CL['t']} cleat + {STRIP_GAP}), and at the cross purlin ends (y = {pm(CP_HALF)}) beside {EDGE_L}", 2.1, "end")
    return d.svg((X0 - d.f(3), -EDGE - d.f(19), (X1 - X0) + d.f(31), 2 * EDGE + d.f(24)), "Strip layout plan")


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
    for p in of("eps"):
        c = p["c"][0]
        d.circ(c[1], -c[2], d.f(0.35), "dot")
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
    d.text(r + d.f(7.5), 0, f"WEB TO WEB (OUTER FACES). RAIL AND WALL LINES: HOLD POINT {hp('punched holes fix')}", 2.0, "ta", "middle", rot=-90)
    rl, wl = ROLE_LINES["rail"], ROLE_LINES["wall"]
    w6 = LONG[rl[-1]]
    d.lead(3000, -(w6[0] + w6[1] * PB / 2), 2700, -1560, f"Rail purlins {mk('lp')} ({ln(rl)}), web on the rail line, {sp(X1 - X0)} long", 2.1)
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
           f"Fixed crossing cleats {mk('xcf')} (solid), {n('xcf')}: {FIX_AT}.|Round holes, bolts tight: the fixed point", 2.1)
    d.lead(30, 700, 600, 880,
           f"Noggins {mk('nog')} at x = {seq([sp(x) for x in nx])}, between the webs,|coped where they meet an open C, cleated each end (sheet 08)", 2.1)
    k1 = SLIDE_K[3]
    p = first("xcs", lambda p: p["meta"]["k"] == k1 and p["meta"]["li"] == rl[2])
    bb = p["b"][1]
    d.lead(bb[1], -(bb[2] + bb[3]) / 2, CPX[k1] + 400, -800,
           f"Sliding crossing cleats {mk('xcs')} (open), {n('xcs')}: {SLIDE} under {ln(_cleat_lines(SLIDE_K[0]))}.|"
           f"Bolt on a sleeve in a slot (sheet 08). {NOCLEAT} has no cleats: the purlins rest on it", 2.1)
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
        else:
            d.rect(PANX0, -y0, PANX1, -y1, "galv")
        for (a, b) in pieces[:-1]:
            d.line(b, -y0, b, -y1, "o"); d.line(b - PAN_LAP, -y0, b - PAN_LAP, -y1, "hid n")
    for ya, yb in CHQ:
        d.rect(CHQ_X[0], -ya, CHQ_X[1], -yb, "pur")
    for c in RAILS:
        h = BASE_W / 2
        for (p0, p1) in ((HOT0, HOT_SPLICE[0]), (HOT_SPLICE[1], HOT1), (COLD0, COLD1)):
            d.rect(p0, -(c - h), p1, -(c + h), "steel")
            d.rect(p0, -(c - 12), HOT_RAIL1 if p1 == HOT1 else p1, -(c + 12), "rail")
        d.rect(STOP["x"], -(c - STOP["L"] / 2), STOP["x"] + STOP["leg"], -(c + STOP["L"] / 2), "o k")
    for p in of("rn", "rnc"):
        c = p["c"][0]; d.circ(c[1], -c[2], d.f(0.45), "dot")
    for p in of("rns"):
        c = p["c"][0]; d.circ(c[1], -c[2], d.f(0.45), "bg")
    top = -EDGE - d.f(6)
    for k, (a, b_) in enumerate(pieces):
        d.hdim(a, b_, top - (d.f(5) if k % 2 else 0), f"{sp(b_ - a)} PIECE", 2.2, ext=-EDGE)
    t2 = top - d.f(12)
    d.hdim(HOT0, HOT_SPLICE[0], t2, f"{sp(HOT_SPLICE[0] - HOT0)} HOT PLATE + RAIL", 2.2)
    d.hdim(HOT_SPLICE[1], HOT1, t2, f"{sp(HOT1 - HOT_SPLICE[1])} HOT PLATE (RAIL {sp(HOT_RAIL1 - HOT_SPLICE[1])})", 2.2)
    d.hdim(COLD0, COLD1, t2, sp(COLD1 - COLD0), 2.2)
    r = X1 + d.f(6)
    for (y0, y1) in PANS:
        w = y1 - y0
        nm = f"{sp(w)} + {PAN_UP} UP" if (y0, y1) in (PANS[0], PANS[-1]) else sp(w)
        d.vdim(r, -y0, -y1, nm, 1.9, ext=PANX1)
    d.lead(-450, 700, -600, 1700, f"{CHQ_T} chequer plate infill on the apron (S9), x = {sp(CHQ_X[0])} to {sp(CHQ_X[1])}", 2.1)
    d.lead(700, 200, 1500, 520, f"{TN['vr']}, on a {BASE_W} × {BASE_T} base plate with a {RUNNER['w']} × {RUNNER['t']}|"
           f"runner under it, on all {len(VR)} rail lines: y = {seq([pm(v) for v in _vr])}", 2.1)
    d.lead(COLD1, 200, 300, 960, f"{sp(HOT0 - COLD1)} gap at the door line between the cold and hot rails", 2.1)
    d.lead(HOT_SPLICE[0] + 6, -1200, HOT_SPLICE[0] + 300, -1560, f"{sp(HOT_SPLICE[1] - HOT_SPLICE[0])} gap in base plate and rail at x = {sp(HOT_SPLICE[0])}", 2.1)
    d.lead(STOP["x"] + 50, 1200, HOT1 - 300, 1620, f"End stop {mk('stop')} welded across the base plate, face at x = {sp(STOP['x'])}", 2.1, "end")
    p = min((p for p in of("rns") if p["c"][0][2] > 0 and abs(p["c"][0][2] - VR[-1]) < BASE_W), key=lambda p: abs(p["c"][0][1] - 7600))
    c = p["c"][0]
    d.lead(c[1], -c[2], 7900, -830, f"Base plate bolts F5 (dots): fixed in a round {FIX_HOLE} hole (solid),|"
           f"sliding in a {HOT_SLOT[1]} × {HOT_SLOT[0]} slot (open)", 2.1)
    a1, b1 = pieces[0]
    d.lead(b1 - 25, -700, b1 + 400, -880, f"End laps {PAN_LAP}, door-end piece on top, loose. Outer runs: the upper piece's|"
           f"last {PAN_LAP} notched {PAN_LAP_TRIM} in from the upstand face, so it lies inside the lower upstand", 2.1)
    tg = PAN_NOTCH["y"] - (VR[-1] + PAN_GAP_B)
    d.lead(PANX0 + 30, -1400, 450, -1720, f"S5a: outer pans notched x < {sp(PAN_NOTCH['x'])} beyond y = {pm(PAN_NOTCH['y'])} ({sp(PAN_NOTCH['x'] - PANX0)} along x,|"
           f"{sp(tg)} tongue), so the front wall stands on the x = 0 noggin. Pans start at x = {sp(PANX0)}", 2.1)
    d.line(-800, -100, 800, -100, "cl k")
    for x, s_ in ((-800, -1), (800, 1)):
        d.text(x + s_ * d.f(2.4), -100 + d.f(1.1), "B", 3.0, "tb", "middle")
        d.arrow(x, -100 - d.f(2.6), 0, -1, 1.5)
        d.line(x, -100, x, -100 - d.f(1.8), "o k")
    return d.svg((X0 - d.f(8), -EDGE - d.f(22), (X1 - X0) + d.f(30), 2 * EDGE + d.f(28)), "Floor pans and rails plan")


# ---------------------------------------------------------------- section across (y right, z up), looking toward the door
LEV = [(-SHIM, f"ABOUT {sp(-SHIM)} SLAB ({sp(SHIM)} PACK, HIGHEST SPOT)"), (0, "0 UNDERSIDE OF THE CROSS PURLINS (DATUM)"),
       (Z_C, f"{sp(Z_C)} TOP OF CROSS PURLINS" + (" = UNDERSIDE OF TOP PURLINS" if Z_S == Z_C else "")),
       (Z_ST, f"{sp(Z_ST)} TOP OF STRIPS"), (Z_W1, f"{sp(Z_W1)} TOP OF INSULATION"), (Z_P, f"{sp(Z_P)} TOP OF PURLINS"),
       (Z_PAN, f"{sp(Z_PAN)} FLOOR (TOP OF PANS)"), (Z_WALL, f"{sp(Z_WALL)} BASE OF THE WALL PANELS"),
       (Z_PLB, f"{sp(Z_PLB)} / {sp(Z_PLT)} BASE PLATE UNDERSIDE / TOP"), (Z_V, f"ABOUT {Z_V:.0f} TOP OF V RAILS (MEASURE)")]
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
        d.lead(v, Zs(Z_V), v + s_ * 260, Zs(640), f"V rail|y = {sp(v)}", 2.2, "start" if s_ > 0 else "end")
    wl = LONG[ROLE_LINES["wall"][0]][0]
    rl = LONG[ROLE_LINES["rail"][0]]
    pk = min(PACK_YI)
    stack(d, [(wl + 25, Zs(700), "Oven side wall in its base track on the gasket; outer insulation (later), dashed"),
              (-1600, Zs(Z_PAN - 1), f"Loose floor pan, {PAN_T:g} galv"),
              (rl[0] + rl[1] * 1.2, Zs(380), f"Top purlins, cut: rail purlins {ln(ROLE_LINES['rail'])}, wall purlins "
                                             f"{ln(ROLE_LINES['wall'])}, edge purlins {EDGE_L}"),
              (-1650, Zs(320), f"Rockwool {WOOL_LAYERS} × {SLAB['T']} on the strips, about {AIR:.0f} still air over it"),
              (-1500, Zs(Z_ST - 0.5), f"{SHEET_T:g} strips between the top purlins, on the cross purlin"),
              (-1450, Zs(120), f"Cross purlin C{CUT_K + 1} beyond, on its packs"),
              (BEP[0][0] - 20, Zs(60), f"Base edge purlin B1 ({mk('bep')}), open side out"),
              (pk, Zs(-3), "Steel packs F7 on the slab")],
          -2450 - d.f(3), 2.2, "end", top=Zs(zt), bottom=Zs(-140), chars=34)
    return d.svg((-2450 - d.f(52), Zs(zt) - d.f(4), 4900 + d.f(52 + 76), zt + 140 + d.f(4) + d.f(7) + d.f(13)),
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
              (trk + 30, Zs(Z_P + 22), f"Wall base track S12 screwed to the wall purlin at y = {pm(SIDE_TSF_Y[-1])}, at most "
                                        f"{TSF_PITCH} apart (wafer heads). The panel stands loose in it on the gasket: floor and wall slide either way"),
              (EDGE + fl["t"], Zs(Z_P - 150), f"Side flashing S10, {fl['t']:g} galv: {fl['up']} up behind the cladding (loose), {fl['top']} "
                                              f"over the edge purlin, down its open side and the base edge purlin's to {sp(Z_P - fl['down'])} "
                                              f"({sp(SHIM + Z_P - fl['down'])} above the slab at the {sp(SHIM)} pack), {fl['hem']} hem. Screwed to "
                                              "both lips of the edge purlin and the bottom lip of the base edge purlin"),
              (w8 + d8 * 40, Zs(Z_P - 40), f"Edge purlin {ln(ROLE_LINES['edge'][-1:])}, no holes, open side out, straight on the base edge purlin"),
              (w7 - 30, Zs(330), f"Wall purlin {ln(ROLE_LINES['wall'][-1:])}, web under the outside face of the wall panel"),
              (w8 + d8 * PB / 2, Zs(Z_C + 3), f"F3c screw down through both flanges every {sp(_parts.EPS_X[1] - xe)} (x = {sp(xe)} to "
                                              f"{sp(_parts.EPS_X[-1])}), from outside"),
              (we + de * 20, Zs(150), f"Base edge purlin B2 ({mk('bep')}), open side out"),
              (EDGE - 30, Zs(-3), "Pack F7 under it at every cross purlin, flush with the platform edge")],
          2265, 2.2, top=Zs(600), bottom=Zs(-40), chars=50)
    p = first("ecl", lambda p: f"C{CUT_K + 1}," in p["l"] and "right" in p["l"])
    L_ = x1 - d.f(9)
    stack(d, [(PAN_OUT - 1, Zs(Z_P + 60), f"Pan upstand {PAN_UP}, {sp(trk - PAN_OUT)} clear of the track"),
              (1760, Zs(Z_PAN - 1), "Loose pan"),
              (w7 - 35, Zs(400), "Soft wool roll inside each C"),
              (1760, Zs(300), f"Rockwool {WOOL_LAYERS} × {SLAB['T']}; about {AIR:.0f} still air over it"),
              (1800, Zs(Z_C + 0.6), f"{SHEET_T:g} strip on the cross purlin flange"),
              (w7 + 30, Zs(CL["z0"] + 25), f"Sliding crossing cleat {mk('xcs')}: leg A bolted to C{CUT_K + 1}, leg B to the wall purlin on a sleeve"),
              (p["b"][0][2] + 10, Zs(110), f"Edge bracket {mk('ecl')} on the outer faces of both webs: {ECB_LEG} × M16 each leg, nuts inside "
                                           "the C and on the open side"),
              (1720, Zs(60), f"Cross purlin C{CUT_K + 1} (beyond)")],
          L_, 2.2, "end", top=Zs(600), bottom=Zs(-40), chars=34)
    return d.svg((1300, Zs(600), 1320, 600 + 60), "Detail 1 - wall base and platform edge")


def detail_rail(name):
    d = D(3)
    li = [i for i in ROLE_LINES["rail"] if LONG[i][1] > 0][0]
    c, dr = LONG[li][0], LONG[li][1]
    win = (c - 330, c + 250, -40, 525)
    proj(d, "yz", CUT_X, CUT_DEPTH, win, over={"wool1": "soft", "wool2": "soft"})
    h = BASE_W / 2
    d.hdim(c - h, c + h, Zs(Z_V + 18), f"{BASE_W} BASE PLATE", 2.2)
    d.hdim(c, c + dr * BASE_BOLT_Y, Zs(Z_V + 5), sp(BASE_BOLT_Y), 2.2)
    d.vdim(c - 290, Zs(Z_S), Zs(Z_P), sp(Z_P - Z_S), 2.2, ext=c - 10)
    d.vdim(c - 290, Zs(0), Zs(Z_C), sp(Z_C), 2.2, ext=c - 10)
    d.lead(c - 150, Zs(Z_PAN), c - 160, Zs(480),
           f"Loose pan: tucked {sp(BASE_W / 2 - PAN_GAP)} under the|plate (web side), {sp(BASE_W / 2 - PAN_GAP_B)} on the bolt|side; slides in the {sp(Z_PLB - Z_P)} slot", 2.3, "end")
    stack(d, [(c + 8, Zs(Z_V - 6), f"{VR_ANG} angle, apex up, standing on its inner toe corners: top {Z_V - Z_PLT:.1f} above the plate"),
              (c + dr * 75, Zs(Z_PLT - 4), f"{BASE_W} × {BASE_T} base plate, centred on the purlin web"),
              (c + dr * BASE_BOLT_Y + 8, Zs(Z_P + RIVNUT_HEAD + SPACER + 6),
               f"{F5_BOLT} into a steel rivnut, {BASE_BOLT_Y} off the rail line, flange side: {SPACER} spacer, sleeve in a "
               f"{HOT_SLOT[1]} × {HOT_SLOT[0]} slot, {F5_WASH} OD washer. Middle bolt of each hot plate in a round {FIX_HOLE} hole, tight. "
               f"{sp(PLATE_END)} from each plate end, then {PLATE_MAX} max"),
              (c + dr * 15, Zs(Z_P + 3), f"{RUNNER['w']} × {RUNNER['t']} runner welded under the plate, right over the purlin web: the wheel load path"),
              (c + dr * 1.2, Zs(380), f"Rail purlin {ln([li])}, {SEC}, straight on the cross purlin: the wheel load goes down its web"),
              (c + dr * 40, Zs(330), "Soft wool roll packed inside the C"),
              (c + 160, Zs(300), f"Rigid rockwool slab {WOOL_LAYERS} × {SLAB['T']} on the strip; about {AIR:.0f} air over it (shown see-through)"),
              (c - dr * 20, Zs(Z_HB + 22), f"Crossing cleat leg B, bolted through the purlin's lower punched hole: M16 on a sleeve in the slot "
                                            f"(sliding, {SLIDE})"),
              (c - dr * 45, Zs(Z_HA), f"Leg A bolted to C{CUT_K + 1} through its upper punched hole"),
              (c + 150, Zs(Z_ST), f"{SHEET_T:g} strip on the cross purlin flange"),
              (c + 200, Zs(110), f"Cross purlin C{CUT_K + 1} (beyond), {SEC}, on its packs")],
          c + 280, 2.3, top=Zs(530), bottom=Zs(-40), chars=52)
    return d.svg((c - 340, Zs(530), 950, 530 + 60), name)


def detail_door():
    d = D(6)
    xa, xb = -740, 640
    li = [i for i in ROLE_LINES["rail"] if LONG[i][1] > 0][0]
    w, dr = LONG[li][0], LONG[li][1]
    yc = w - 100                                               # in the bay beside the rail purlin web, looking at the web
    zt = 600
    win = (xa, xb, -60, zt)
    proj(d, "xz", yc, PB + BASE_W, win, over={"wool1": "soft", "wool2": "soft"})
    d.line(0, Zs(-60), 0, Zs(zt), "cl")
    d.text(d.f(0.9), Zs(zt) - d.f(1.2), f"DOOR LINE x = 0. DOORS AND THEIR BOTTOM SEAL OR SILL: RDM (HOLD POINT {hp('bottom seal')})", 2.1, "ta")
    d.text(xa + 10, Zs(zt - 45), "OUTSIDE (COLD)", 3, "tb"); d.text(120, Zs(zt - 45), "INSIDE THE OVEN (HOT)", 3, "tb")
    d.hdim(COLD1, HOT0, Zs(Z_V + 25), sp(HOT0 - COLD1), 2.2, ext=Zs(Z_V))
    b = Zs(-60) + d.f(6)
    d.chain_h([X0] + [x for x in CPX if xa < x < xb and x < 0] + [0] + [x for x in CPX if 0 < x < xb], b, 2.2, ext=Zs(0), merge=False)
    d.text(X0, b + d.f(4.2), "FRONT END, C1 AND C2 WEBS (OUTER FACES), DOOR LINE, C3 WEB", 2.0, "dt")
    k1, k2 = FIXED_CPS[-1], SLIDE_K[0]
    gn = next(g for g in _parts.nog_pieces() if g["xw"] == NOG_X[1])
    stack(d, [(-560, Zs(330), f"Rail purlin {ln([li])} runs straight through the door line, {sp(X1 - X0)} in one length, straight on the cross purlins"),
              (-300, Zs(Z_V - 12), "Cold V rail and base plate on the apron (A9c, A8c)"),
              (-400, Zs(Z_P + 3), f"Chequer plate S9 on the apron noggins"),
              (XT + 30, Zs(250), f"Front closer noggin, x = {sp(XT)}"),
              (CPX[k1] - CP_DIR[k1] * CL["g"], Zs(Z_HB), f"Fixed cleats at {FIXED}: round holes, bolts tight: the fixed point. "
                                                          "The top purlins grow toward the rear"),
              (STRIP_X0 + 20, Zs(Z_ST), f"Strip from x = {sp(STRIP_X0)}, on the C2 flange"),
              (gn["xw"] + gn["fd"] * PT / 2, Zs(Z_P - 60), f"Apron noggins x = {sp(NOG_X[0])} and {sp(NOG_X[1])}"),
              (PACK_X[0], Zs(-3), "C1 and C2 on their packs F7")],
          xa - d.f(3), 2.3, "end", top=Zs(zt), bottom=Zs(-60), chars=42)
    stack(d, [(320, Zs(Z_PLT + 10), f"Hot rail starts {sp(HOT0)} inside the door line, on its runner"),
              (250, Zs(Z_P + 1.5), f"Loose floor pans from x = {sp(PANX0)}"),
              (300, Zs(330), "Rockwool slab and soft roll, shown see-through"),
              (30, Zs(280), "Noggin under the front wall and doorway, x = 0, with the door-post stiffeners"),
              (CPX[k2] - CP_DIR[k2] * CL_SLIDE["cold"], Zs(Z_HB), f"From C{k2 + 1} back: sliding cleats, bolt on a sleeve in the slot, "
                                                                  f"{CL_SLIDE['cold']} from the heel when cold"),
              (CPX[k2] + CP_DIR[k2] * PT / 2, Zs(110), f"Cross purlin C{k2 + 1} on its packs")],
          xb + d.f(3), 2.3, top=Zs(zt), bottom=Zs(-60), chars=44)
    return d.svg((xa - d.f(62), Zs(zt) - d.f(5), (xb - xa) + d.f(62 + 66), zt + 60 + d.f(5) + d.f(6) + d.f(7)),
                 f"Section B-B at the door line, on rail purlin {ln([li])}")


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
    for src in ([f'{T["n"]}. {T["note"]}' for T in _DB.types if T["key"] == key] + [" ".join(map(str, r)) for k in ("CUT", "FIX", "SHEET", "INSUL")
                                                                        for r in _SCHED[k] if r[0] == key]):
        m = re.search(pat, src)
        if m:
            return conv(m.group(1))
    return None


SNIPE = _model_text("A12", r"sniped (\d+) x")
MAXPL = _model_text("F7", r"[Aa]t most (\d+) plates")
AXLE_CLR = _model_text("stop", r"at least (\d+) above the wheel axle")
SS_PITCH = _model_text("ss", r"at most (\d+) apart")
SS_ROW = _model_text("ss", r"row (\d+) each side")
SLEEVE_TOL = _model_text("rns", r"within (±\d+)", str)
F5_NM = _model_text("F5", r"about (\d+) Nm")
OUTER_T = _model_text("outer", r"[Oo]uter insulation (\d+)")
PACK_MAX = max(s for s in range(1, 100) if all(any(sum(c) == t for c in __import__("itertools").combinations_with_replacement((0,) + PACK_PLATES, MAXPL or 3))
                                                  for t in range(1, s + 1)))
ROOT_MAX = STOP_TOP - (AXLE_CLR or 0) - Z_V                    # largest groove-root radius the stop suits
PACK_SZ = round(of("shim")[0]["b"][0][1] - of("shim")[0]["b"][0][0])
NOG_END = round(min(g["ya"] - g["fa"] for g in _parts.nog_pieces()), 1)   # noggin end clear of the purlin web
PLATE_END = min(round(p["c"][0][1] - HOT0, 1) for p in of("rn", "rns") if abs(p["c"][0][1] - HOT0) < 200)
TN = {}
for _T in _DB.types:
    TN.setdefault(_T["key"], _T["n"])


def _model_any(pat, conv=int):
    """A number quoted anywhere in the model's words: type names and notes, connection notes, hold points."""
    srcs = [f'{T["n"]}. {T["note"]}' for T in _DB.types]
    for c in _parts.CONNS:
        srcs += [str(c.get(k, "")) for k in ("name", "fastener", "check", "access", "note")]
    srcs += [f"{w}. {t}" for _, w, t in _HOLDS]
    for src in srcs:
        m = re.search(pat, src)
        if m:
            return conv(m.group(1))
    return None


def hp(word):
    """The number of the hold point that talks about `word` (parts.holds)."""
    return next(h for h, w, t in _HOLDS if word in f"{w}. {t}")


def note_no(start):
    """The number of the note that starts with `start` (hold points come first)."""
    return next(i + 1 for i, t in enumerate(NOTES) if t.startswith(start))


F5_BOLT = _model_text("rn", r"^(M\d+ × \d+) bolt", str)             # base plate bolt, from the model's name
F5_WASH = _model_text("rn", r"(\d+) OD washer")
VR_ANG = _model_text("vr", r"(\d+ × \d+ × \d+) angle", str)
CHQ_T = _model_text("chq", r"(\d+) mm chequer")
SS_NAME = _model_text("ss", r"^(\S+ × \d+ wafer)", str)
TSF_PITCH = _model_text("tsf", r"at most (\d+) apart")
PLATE_MAX = _model_any(r"(\d+) max apart")
NCL_SCR = _model_text("ns", r"(\d+) into the noggin web")
NS3_N = _model_text("ns3", r"(\d+) screws through")
WOOL_LAYERS = len({k for k in _KEY if k.startswith("wool")})
WOOL_STAG = _model_text("wool2", r"staggered (\d+)")
OVEN_C = _model_any(r"rated for (\d+) °C")
GROW_C20 = _model_any(r"about (\d+) at C%d" % (SLIDE_K[-1] + 1))   # the model's words for the growth when hot
GROW_REAR = _model_any(r"up to about (\d+) when hot")
ECB_LEG = n("ecb") // n("ecl") // 2                                 # bolts through each leg of an edge bracket
CB_PER = n("cb") // (n("xcf") + n("xcs"))                           # bolts through each leg of a crossing cleat
PACK_EDGE = sum(1 for p in of("shim") if "base edge" in p["l"]) // (len(BEP) * len(CPX))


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
          f"{CL['a']} × {CL_FIX['b']} × {CL['t']} angle, {CL['H']} long, opened out (outside faces). Leg A goes on the cross purlin web: "
          f"cut it away above {ha}. Round {HOLE} holes {CL['g']} from the heel: leg A {za} up, leg B {zb} up. {FIXED} only: bolts tight.", 52)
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
          f"{CL['a']} × {cs['b']} × {CL['t']} angle, {CL['H']} long. Leg A as A2. Leg B ({cs['b']}): a {cs['slot_w']} slot {zb} up, bolt centres "
          f"{cs['c0']} to {cs['c1']} from the heel. The sleeve (dashed) is set {cs['cold']} from the heel when cold and moves away from the heel "
          f"as the purlin grows. {SLIDE}.", 52)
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
          f"{e['a']} × {e['a']} × {e['t']} angle, {e['L']} long ({e['z0']} clear of the purlin top and bottom). Two round {HOLE} holes in each leg, "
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
          f"{nc['leg']} × {nc['leg']} × {nc['t']} angle, {nc['L']} long. No holes: {NCL_SCR} F3c per leg, {nc['gauge']} from the heel. "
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
    _item(d, 1310, T1, f"A12 DOOR-POST STIFFENER · {n('stf')} off",
          f"{lg} × {lg} × {STIFF['t']} angle, {L12} long: cut to the measured clear height" + (f", heel sniped {SNIPE} × {SNIPE} both ends" if SNIPE else "") +
          f". {len(z12)} F3c through leg A into the noggin web, {' / '.join(str(z) for z in z12)} up.", 42)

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
    # base plate end (plan)
    x, y0 = 470, 560
    Lp = 420
    mid = y0 + BASE_W / 2
    d.rect(x, y0, x + Lp, y0 + BASE_W, "steel")
    d.rect(x, mid - V_TOE_OUT, x + Lp, mid + V_TOE_OUT, "rail")
    d.rect(x + RUNNER["end"], mid, x + Lp, mid + RUNNER["w"], "hid")
    d.line(x - 20, mid, x + Lp + 30, mid, "cl")
    yb_ = mid + BASE_BOLT_Y
    d.obround(x + PLATE_END - HOT_SLOT[0] / 2, yb_ - HOT_SLOT[1] / 2, x + PLATE_END + HOT_SLOT[0] / 2, yb_ + HOT_SLOT[1] / 2, "bg k")
    d.circ(x + PLATE_END, yb_, SLEEVE["od"] / 2, "o n")
    d.line(x + Lp - 22, y0 - 10, x + Lp - 2, y0 + BASE_W + 10, "o"); d.line(x + Lp - 10, y0 - 10, x + Lp + 10, y0 + BASE_W + 10, "o")
    d.hdim(x, x + PLATE_END, y0 - d.f(2.4), None, 1.8, ext=y0)
    d.vdim(x + Lp + d.f(5.6), mid, yb_, None, 1.8, ext=x + Lp - 10)
    d.vdim(x - d.f(2.6), y0, y0 + BASE_W, None, 1.8, ext=x)
    d.text(x + PLATE_END + 30, yb_ + 5, f"{HOT_SLOT[1]} × {HOT_SLOT[0]} SLOT", 1.8, "t")
    d.text(x + 150, mid - 12, "V RAIL ON TOP", 1.8, "tb")
    d.lead(x + 260, mid + RUNNER["w"], x + 300, y0 + BASE_W + d.f(3.2), "RUNNER UNDER (DASHED)", 1.7)
    _item(d, 420, T2, f"A8 RAIL BASE PLATE · {n('bp')} off, A8c {n('bpc')} off",
          f"{BASE_W} × {BASE_T} flat on a {RUNNER['w']} × {RUNNER['t']} runner (A13, dashed), runner {RUNNER['end']} short of each plate end. {F5_BOLT.split(" × ")[0]} bolts "
          f"{BASE_BOLT_Y} off the rail line on the flange side, {sp(PLATE_END)} from each plate end, at most {PLATE_MAX} apart. Hot plates: the middle hole "
          f"round {FIX_HOLE}, the rest {HOT_SLOT[1]} × {HOT_SLOT[0]} slots with a sleeve. Cold plates: all round {FIX_HOLE}. Mark the rivnuts from the finished plate.", 76)
    # runner and V rail welds (section)
    x = 980
    cx, pt = x + 140, 640
    d.rect(cx - BASE_W / 2, pt, cx + BASE_W / 2, pt + BASE_T, "steel")
    d.rect(cx, pt + BASE_T, cx + RUNNER["w"], pt + BASE_T + RUNNER["t"], "steel")
    for yy, s_ in ((cx, -1), (cx + RUNNER["w"], 1)):
        d.poly([(yy, pt + BASE_T), (yy + s_ * 4, pt + BASE_T), (yy, pt + BASE_T + 4)], "steel k")
    d.poly(vrail(cx, pt, lambda h: pt - h), "rail")
    for s_ in (-1, 1):
        d.poly([(cx + s_ * V_TOE_IN, pt), (cx + s_ * (V_TOE_OUT + 5), pt), (cx + s_ * V_TOE_OUT, pt - (Z_V - Z_PLT - V_TOE_OUT))], "steel k")
    d.hdim(cx - BASE_W / 2, cx + BASE_W / 2, pt + d.f(5.6), None, 1.8)
    d.vdim(cx - BASE_W / 2 - d.f(2), pt - (Z_V - Z_PLT), pt, f"{Z_V - Z_PLT:.1f}", 1.8, ext=cx)
    d.lead(cx + V_TOE_OUT + 3, pt - 2, cx + 110, pt - 60, "toe weld", 1.8)
    d.lead(cx + RUNNER["w"] + 2, pt + BASE_T + 2, cx + 110, pt + 36, "runner weld", 1.8)
    _item(d, 980, T2, "A9 V RAIL AND A13 RUNNER · shop welds",
          f"Runner first, {RUNNER['end']} short of each plate end, both edges; check the plate is straight. Then the rail, centred on the plate: "
          f"it stands on its inner toe corners, apex {Z_V - Z_PLT:.1f} above the plate (measure the first one). Stitch welds filling the groove at both toes. "
          "Zinc-rich paint after.", 50)
    # end stop (side view)
    x, pt = 1328, 690
    hv = Z_V - Z_PLT
    gap = STOP["x"] - HOT_RAIL1
    Lr = 140
    d.rect(x, pt, x + Lr + gap + STOP["leg"] + 40, pt + BASE_T, "steel")
    d.rect(x, pt - hv, x + Lr, pt, "rail")
    xs = x + Lr + gap
    d.rect(xs, pt - STOP["leg"], xs + STOP["t"], pt, "pur"); d.rect(xs, pt - STOP["t"], xs + STOP["leg"], pt, "pur")
    ax_ = pt - hv - ROOT_MAX
    d.circ(x + Lr - ROOT_MAX - 10, ax_, ROOT_MAX, "gh"); d.circ(x + Lr - ROOT_MAX - 10, ax_, 4, "gh")
    d.line(x + Lr - ROOT_MAX - 10, ax_, xs + STOP["leg"] + 30, ax_, "dim n")
    d.vdim(xs + STOP["leg"] + d.f(2), pt - STOP["leg"], pt, None, 1.8, ext=xs + STOP["t"])
    d.vdim(xs + STOP["leg"] + d.f(5.4), pt - STOP["leg"], ax_, f"{AXLE_CLR} MIN", 1.8, ext=xs + STOP["t"])
    d.hdim(x + Lr, xs, pt - hv - d.f(2), None, 1.8, ext=pt - hv)
    d.text(x + 4, ax_ - ROOT_MAX - 8, "WHEEL (GROOVE ROOT)", 1.6, "t")
    _item(d, 1310, T2, f"A10 REAR END STOP · {n('stop')} off",
          f"{STOP['leg']} × {STOP['leg']} × {STOP['t']} angle, {STOP['L']} long, face at x = {sp(STOP['x'])}, welded across the base plate. "
          f"Top {STOP_TOP:.0f}: at least {AXLE_CLR} above the wheel axle (rail top + groove-root radius), so wheels up to about "
          f"{ROOT_MAX:.0f} groove-root radius. Bigger wheels: hold point {hp('end stops')}.", 46)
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
           (hw[2], Z_HB + hw[4] - 2, f"{2 * M16['hw_r']} OD washer under the head:|it spans the {cs['slot_w']} slot"),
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
    role = {"edge": "edge purlin, on {b}", "wall": "wall purlin, under the side wall", "rail": "rail purlin, V rail on top"}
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
        (mk("nog"), "Noggins (all rows)", "to suit", n("nog"), "No holes", "Cleats are screwed (F3c)"),
    ]


def punch_note():
    return (f"The roll-former punches every hole: pairs of {HOLE} holes in the web, {HOLE_IN} in from the top and the bottom ({HOLE_CC} apart). "
            f"The hole pairs are the same both sides of the oven: turn a purlin over (top to bottom) to use it on the other side, never end for end. "
            f"Punch one of each mark and check it on the frame before you run the rest.")


def pack_table():
    """Slab survey sheet: one column per cross purlin, one row per pack line; blanks for the levels."""
    head = ["Pack line, y"] + [f"C{k + 1}" for k in range(len(CPX))]
    rows = [["pack x"] + [sp(PACK_X[k]) for k in range(len(CPX))]]
    for y in PACK_Y:
        rows.append([sp(y)] + [""] * len(CPX))
    return head, rows


CUT = _SCHED["CUT"]
SHEET = _SCHED["SHEET"]
INSUL = _SCHED["INSUL"]
FIX = _SCHED["FIX"]
ORDER = _SCHED["ORDER"]
LEVELS = [(f"Slab top at the highest pack spot (the {sp(SHIM)} mm pack)", f"about {sp(-SHIM)}"),
          ("Underside of the cross purlins and the base edge purlins (top of the packs): the datum", "0"),
          ("Top of the cross purlins" + (" = underside of the top purlins (straight on them)" if Z_S == Z_C else ""), sp(Z_C))]
if Z_S != Z_C:
    LEVELS.append(("Underside of the top purlins", sp(Z_S)))
LEVELS += [("Top of the strips", sp(Z_ST)), (f"Top of the insulation ({Z_W1 - Z_W0:.0f} of rockwool slab)", sp(Z_W1)),
           ("Top of the top purlins", sp(Z_P)), ("Floor (top of the pans)", sp(Z_PAN)),
           (f"Base of the oven wall panels (track {TRACK['t']:g} + gasket {GASKET:g})", sp(Z_WALL)),
           ("Underside / top of the rail base plates", f"{sp(Z_PLB)} / {sp(Z_PLT)}"),
           ("Top of the V rails (measure the first one)", f"about {Z_V:.0f}")]

NOG_X = sorted({r[0] for r in NOG})
HOLDS = [f"Hold point {h} · {when}. {text}" for h, when, text in _HOLDS]
_v = sorted({abs(v) for v in VR})
NOTES = HOLDS + [
    f"x is measured from the door line: the outside face of the oven's front wall panel, positive into the oven. The frame runs from x = {sp(X0)} "
    f"to {sp(X1)}. y is measured from the oven centreline: the platform is {sp(2 * EDGE)} wide. Levels are measured up from the underside of the "
    f"cross purlins on their packs (0).",
    f"Slab survey and packs: before anything goes down, mark out the cross purlin lines and take a level at all {n('shim')} pack spots (table on sheet 02): "
    f"{len(PACK_YI)} under each cross purlin, centred under the top purlin flanges (y = {seq([pm(y) for y in PACK_YI if y > 0])}), and 1 under each base "
    f"edge purlin at every cross purlin (y = {pm(PACK_YE[-1])}, flush with the platform edge). Pack x is the middle of the cross purlin's bottom flange. "
    f"The {sp(SHIM)} mm pack goes on the highest spot and every other pack makes up the difference. Packs are {PACK_SZ} × {PACK_SZ} steel plates of "
    f"{seq([f'{v:g}' for v in PACK_PLATES])}, at most {MAXPL} to a pack (any size up to {PACK_MAX}), thickest on top. No grout.",
    f"Setting out: mark the door line and the two base edge purlin webs ({pm(BEP_W)}, outer faces). Lay the base edge purlins B1 and B2 on their packs, "
    f"open side out, then the cross purlins C1 to C{len(CPX)} with their webs at the x on sheet 02, flanges toward the door except C{len(CPX)}. "
    f"Square the frame before you tighten the edge brackets: the two diagonals of the {sp(X1 - X0)} × {sp(2 * EDGE)} rectangle must be equal "
    f"(about {sp(round(DIAG))} each). Every top purlin web then lines up with its punched holes.",
    "Punching: " + punch_note() + " Positions are in the punching table on sheet 08.",
    f"Edge brackets {mk('ecl')} ({n('ecl')}): one in each corner where a cross purlin meets a base edge purlin, on the outer faces of both webs. "
    f"{ECB_LEG} M16 × {BOLT_L} through each leg and both punched holes, nuts inside the cross purlin and on the base edge purlin's open side. All tight: "
    f"the base frame stays cold. The cross purlin ends stop {sp(BEP_W - CP_HALF)} short of the base edge purlin web.",
    f"Crossing cleats: one at every crossing of a cross purlin with a rail or wall purlin ({n('xcf') + n('xcs')}), in the corner on the outer faces of "
    f"the two webs. Leg A bolts to the cross purlin's upper punched hole in phase 2, leg B to the top purlin's lower punched hole in phase 3, {CB_PER} M16 "
    f"each leg. Fixed cleats {mk('xcf')} ({n('xcf')}, round holes, bolts tight): {FIX_AT}. Sliding cleats {mk('xcs')} ({n('xcs')}): {SLIDE}, "
    f"with a {CL_SLIDE['slot_w']} slot in leg B. {NOCLEAT} has no cleats: the top purlins just rest on it.",
    f"Setting a sliding bolt (sheet 08): push the sleeve ({mk('slv')}) into the slot from outside so it stands on the purlin web. Bolt through it with the "
    f"{2 * M16['hw_r']} OD washer under the head, and a {2 * M16['w_r']} OD washer and a normal nut inside the C. Set the sleeve {CL_SLIDE['cold']} from "
    f"the heel ({CL_SLIDE['cold'] - CL_SLIDE['c0']} from the heel end of the slot) while the steel is cold, then do the nut up tight. The nut clamps the "
    f"sleeve, not the cleat: the sleeve is {SLEEVE_X['L'] - CL['t']:g} longer than the cleat is thick, so the cleat slides between the web and the washer. "
    "Check each one slides.",
    f"Top purlins sit straight on the cross purlins, with nothing between. Rail purlins {mk('lp')} ({ln(ROLE_LINES['rail'])}) and wall purlins "
    f"{mk('wp')} ({ln(ROLE_LINES['wall'])}) bolt to their cleats. Edge purlins {mk('ep')} ({EDGE_L}) sit web over web on the base edge purlins with "
    f"no cleats: {EPS_N} F3c screws each, down through the bottom flange into the base edge purlin's top flange, {sp(PB / 2)} out from the web, every "
    f"{sp(_parts.EPS_X[1] - _parts.EPS_X[0])} from x = {sp(_parts.EPS_X[0])} to {sp(_parts.EPS_X[-1])}. Drive them from outside, through the open side, "
    "with a right-angle drill or a stubby driver, before the flashing.",
    f"Strips {mk('strip')} ({n('strip')}, {SHEET_T:g} galv) go down after the top purlins (phase 4), in the {len(STRIPS)} bays between them, on the cross purlin "
    f"flanges. No holes, no notches. Edges: {STRIP_GAP} from a purlin's lips, {sp(WEB_GAP)} from a web with cleats, and at the cross purlin ends beside "
    f"{EDGE_L}. They run from x = {sp(STRIP_X0)} ({sp(C2_BEAR)} on the C2 flange) to {sp(X1)}; end joints butt on the middle of the "
    f"{seq([f'C{k + 1}' for k in STRIP_JOINT_CPS])} flanges. Screws F3b ({n('ss')}) into the cross purlin flanges, at most {SS_PITCH} apart across "
    f"each strip and a row {SS_ROW} each side of every joint, on {cn(SS_CPS)}. The flush noggins at x = {seq([sp(x) for x in NOG_PRESS])} press the "
    f"strip down {SHEET_T:g} where they cross it: no screws there. The rear closer sits on the strips over C{len(CPX)}, {SHEET_T:g} proud of the "
    "purlin tops.",
    f"Noggins {mk('nog')} ({n('nog')} pieces) in rows at x = {seq([sp(x) for x in NOG_X])}, between the top purlin webs, tops flush with the purlins "
    f"(the rear closer {SHEET_T:g} higher, on the strips). Measure web to web on site and cut {2 * NOG_END:g} short. Cope the end that meets the open side "
    f"of a purlin (sheet 08). Noggin cleats {mk('ncl')}: {NCL_SCR} F3c per leg. Where two cleats sit back to back on one web, drive {NS3_N} F3e through both from one "
    f"side. On outside faces the cleat screws go in from outside (F3a). The apron front noggin is screwed down into C1. Door-post stiffeners "
    f"{mk('stf')} go inside the x = 0 noggins on the bench, before the noggin goes in.",
    f"Insulation: fill the inside of every C with soft stone-wool roll (N2) first, folded double and pushed in past the lips, cut round the nuts and "
    f"stiffeners. Then {WOOL_LAYERS} layers of {SLAB['T']} rockwool slab (N1) on the strips between the top purlins: cut square, tight to the web on the closed "
    f"side and to the lips on the open side, joints staggered {sp(WOOL_STAG)}, layer 1 notched round each cleat. That leaves about {AIR:.0f} of "
    "still air under the pans. Never proud of the purlin tops.",
    f"Expansion: the top purlins are held at {FIXED}, in front of the door line, and slide on their sleeves everywhere else. When the oven is hot they "
    f"grow toward the rear: about {GROW_C20:.0f} at C{SLIDE_K[-1] + 1} (the slot allows {CL_SLIDE['c1'] - CL_SLIDE['cold']}) and about "
    f"{GROW_REAR:.0f} at x = {sp(X1)}. Keep everything at least {REAR_FREE} clear behind x = {sp(X1)}: the purlin ends, the rear closer and the rear "
    f"flashing move. The cross purlins, base edge purlins and edge purlins stay cold. The rear closer has no cleats at the edge purlins: it slides past them.",
    f"Rails: all {len(VR)} are V rails, on the rail purlin webs (y = {seq([pm(v) for v in _v])}). Each sits on a {BASE_W} × {BASE_T} "
    f"base plate with a {RUNNER['w']} × {RUNNER['t']} runner welded under it, right over the purlin web. The square-cut angle stands on its inner "
    f"toe corners: rail top about {Z_V:.0f} (measure the first one). Shop welds: runner, then rail, then the end stops (sheet 08). End stop top "
    f"{STOP_TOP:.0f}, at least {AXLE_CLR} above the wheel axle.",
    f"Base plates: {F5_BOLT} bolts into steel rivnuts in the purlin top flange (F5), on a {SPACER} spacer with a {F5_WASH} OD washer, {BASE_BOLT_Y} off "
    f"the rail line on the flange side, {sp(PLATE_END)} from each plate end and at most {PLATE_MAX} apart. Hot plates: middle bolt in a round "
    f"{FIX_HOLE} hole (fixed), the rest in {HOT_SLOT[1]} × {HOT_SLOT[0]} slots on a sleeve. Gaps: {sp(HOT_SPLICE[1] - HOT_SPLICE[0])} at x = "
    f"{sp(HOT_SPLICE[0])}, {sp(HOT0 - COLD1)} at the door line. Mark the rivnuts from the finished plate, set on {RUNNER['t']} packers and clamped: "
    f"a {FIX_HOLE} transfer punch in the round holes, a centring slug in the slots. Set the rivnuts before the soft roll. At bolting, every sleeve "
    f"within {SLEEVE_TOL} of its slot centre; threadlocker (hold point {hp('threadlocker')}), about {F5_NM} Nm.",
    f"Floor pans ({PAN_T:g} galv) are loose: never screw or seal them down. Their long edges tuck under the base plates beside the runner "
    f"({BASE_W / 2 - PAN_GAP:g} on the web side, {BASE_W / 2 - PAN_GAP_B:g} on the bolt side). They start at x = {sp(PANX0)}: lay each run's front "
    f"piece to a line. End laps {PAN_LAP}, door-end piece on top. Outer runs: the first piece is notched at the front wall (S5a) and each upper "
    f"piece's last {PAN_LAP} is notched {PAN_LAP_TRIM} in from the upstand face. Do not walk on the strips or the rockwool.",
    f"Walls: the side walls stand loose in a {TRACK['t']:g} galv base track (S12) on the wall purlins, screwed at y = {pm(SIDE_TSF_Y[-1])} (wafer "
    f"heads), on a glass-fibre gasket (N3). The side tracks and gasket run {sp(TRACK['side_x1'] - WALL['rear'][1])} past the rear wall, to x = "
    f"{sp(TRACK['side_x1'])}, in two {sp(TRACK['joint'])} lengths butted at x = {sp(TRACK['joint'])}. The front wall beside the doors is screwed to "
    f"the x = 0 noggin through its track: the oven's fixed point. The rear track is screwed to the rear panel only, loose on its noggin. Keep the "
    f"rear outer cladding {REAR_FREE} clear of the floor's rear end.",
    f"Flashings ({FLASH['t']:g} galv): the side flashing S10 runs {FLASH['up']} up behind the cladding (loose), {FLASH['top']} over the edge purlin "
    f"and down over the open sides of the edge purlin and the base edge purlin to {sp(Z_P - FLASH['down'])} (about {sp(Z_P - FLASH['down'] + SHIM)} "
    f"above the slab at the {sp(SHIM)} mm pack), with a {FLASH['hem']} hem. Screw it to the edge purlin's top and bottom lips and the base edge purlin's "
    f"bottom lip; lap the lengths {FLASH['lap']}. The apron flashing S10a covers the base edge purlin from x = {sp(X0)} to {sp(XT)}. The rear "
    f"flashing S11 hangs over the rear closer, the purlin ends and C{len(CPX)}: screwed to the rear closer only, so it moves with it, with "
    f"{FLASH['ret']} returns lapped loose at the corners.",
    "Heat: every top purlin web crosses the full insulation and sits straight on a cross purlin, so it carries heat from the pans down into the base "
    "frame. The cross purlins, the packs and the slab under them will run warm. That is fine for the steel and the concrete.",
    f"Apron: the rail purlins run {sp(-X0)} in front of the door line in one length, with two rows of noggins (x = {sp(X0)} and "
    f"{sp(sorted(NOG_X)[1])}) and {CHQ_T} mm chequer plate (S9) between the cold rail base plates. Outside the outer rail purlins the apron drops "
    f"{sp(Z_P - Z_C)} to the tops of C1 and the base edge purlins: your runway or a guard goes there. Touch up cut and welded galvanising with "
    "zinc-rich paint.",
]


GIRTH = PD + 2 * PB + 2 * PL
COVER = (f"For the RDM electric box oven (RDM drg 36482 rev C), run at {OVEN_C} °C with {OUTER_T} mm outer insulation. Platform {sp(X1 - X0)} × "
         f"{sp(2 * EDGE)}, floor (top of the pans) {sp(Z_PAN)} above the underside of the cross purlins, which sit on steel packs "
         f"({sp(SHIM)} mm at the highest spot).")
BUILDUP = (f"steel packs on the slab ({n('shim')}); the base frame: {n('cp')} cross purlins at {sp(CPX[3] - CPX[2])} centres and {n('bep')} base edge "
           f"purlins down the outer edges, joined by full-height edge brackets; crossing cleats bolted to the cross purlins; {len(LONG)} top purlins "
           f"straight on the cross purlins, bolted to the cleats (fixed at {FIXED}, sliding on sleeves from C{SLIDE_K[0] + 1}), the {len(ROLE_LINES['edge'])} "
           f"edge purlins screwed down to the base edge purlins; {SHEET_T:g} strips between the top purlins, on the cross purlins; noggins; soft wool "
           f"roll inside each C and {SLAB['T']} rockwool slab in two layers on the strips; loose {PAN_T:.1f} floor pans; V rails on base plates and "
           f"runners bolted to the rail purlins; and a base track for the oven walls. Every purlin is {SEC}, rolled from the {GIRTH} coil and punched "
           f"on the roll-former. Every bolt is M16 with a normal nut.")


def conn_rows():
    rows = []
    for c in _parts.CONNS:
        qty = _parts.conn_qty(_DB, c)
        plies = " + ".join(f"{n_} {t:g}" for n_, t in c["plies"])
        if "L" in c:
            fit = f'grip {c["grip"]:g}, needs {c["used"]:g} of {c["L"]}, {c["past"]:g} past the nut'
        else:
            fit = f'total {c["grip"]:g}'
        rows.append((c["name"], c["fastener"], plies, fit, qty, c["check"] + ("" if c["access"] in ("", "—") else " Access: " + c["access"])))
    return rows


def captions():
    """Sheet captions for make_pdf.py, every number from the model."""
    pieces = _pan_pieces()
    return {
        "frame": f"Steel packs F7 (dark squares, {n('shim')}) under the cross purlins at every top purlin line and under the base edge purlins at every "
                 f"cross purlin. C1 to C{len(CPX) - 1} open toward the door; C{len(CPX)} is turned round, flush with the rear end. Heavy line = the web's "
                 f"outer face, the x given. Edge brackets {mk('ecl')} in red. Write the slab levels in the table below (note {note_no('Slab survey')}).",
        "sheet": f"The {n('strip')} strips are cut from {_SCHED['strip_sheets']} sheets of {sp(STRIP_SHEET[0])} × {sp(STRIP_SHEET[1])}, as below. "
                 f"Widths by bay: {strip_bays()}. Front pieces {sp(STRIP_FRONT_L)}, the rest {sp(max(STRIP_LENS))}.",
        "purlins": f"The top purlins sit straight on the cross purlins (dashed). Fixed crossing cleats solid red, sliding cleats open. "
                   f"Lines are web outer faces; the setting table gives every line.",
        "pans": f"Pans are loose. Pan pieces per run: {len(pieces) - 1} at {sp(pieces[0][1] - pieces[0][0])} and 1 at {sp(pieces[-1][1] - pieces[-1][0])}, "
                f"lapped {PAN_LAP} with the door-end piece on top. The first piece of each outer run is notched at the front wall (S5a).",
        "section": f"Section A-A is cut at x = {sp(CUT_X)}, through a slotted base-plate bolt, looking toward the door: C{CUT_K + 1} and its crossing "
                   "cleats are beyond. Cut parts have a heavy outline. Oven wall and outer insulation dashed.",
        "vrail": f"All {len(VR)} rails are the same: rail purlin webs at y = {seq([sp(v) for v in sorted(VR)])}. The base plate is centred on the purlin web, "
                 f"sits on a {RUNNER['w']} × {RUNNER['t']} runner right over the web and is bolted on the flange side only. Insulation shown see-through.",
        "door": f"The rail purlins run through the door line in one length. Only the rails and base plates are cut there: square, with a "
                f"{sp(HOT0 - COLD1)} gap.",
        "slide": f"Every sliding crossing ({n('xcs')}) is set the same way, nut tight. Cold position {CL_SLIDE['cold']} from the heel.",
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
        "section": section_aa(), "wall": detail_wall(), "vrail": detail_rail(f"Detail 2 - V rail (all {len(VR)} rails)"),
        "door": detail_door(), "fab": fab(), "slide": detail_slide(),
    }
    ph, pr = pack_table()
    json.dump({"style": STYLE, "print_vars": PRINT_VARS, "drawings": drawings, "setting": setting_table(), "setting_head": SETTING_HEAD,
               "cut": CUT, "sheet": SHEET, "insul": INSUL, "fix": FIX, "notes": NOTES, "holds": [list(h) for h in _HOLDS], "order": ORDER,
               "levels": LEVELS, "conns": conn_rows(), "punch": punch_table(), "punch_head": PUNCH_HEAD, "punch_note": punch_note(),
               "packs": {"head": ph, "rows": pr}, "captions": captions(), "phases": _parts.PHASES, "cover": COVER, "buildup": BUILDUP},
              open(os.path.join(OUT, "plans.json"), "w"))
    csv_out(os.path.join(OUT, "oven-floor-cutting-list.csv"))
    print("parts.js", _parts.export(_DB, os.path.join(OUT, "parts.js"), _SCHED["LISTQ"]), "bytes,", len(_DB.parts), "parts,", len(_parts.clashes(_DB)), "clash groups")
    for k, v in drawings.items():
        print(k, f'1:{v["sc"]}', f'{v["wmm"]:.0f} x {v["hmm"]:.0f} mm')
