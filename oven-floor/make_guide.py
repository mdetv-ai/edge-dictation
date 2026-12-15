#!/usr/bin/env python3
"""Build guide: the floor built step by step, a picture for every step.

Reads the step files in guide/ (JSON, in file order), renders every picture from the 3D model with
tools/guide/gshot.js (new parts orange, finished parts grey), places the labels clear of the steel, lays out
A4 landscape pages and prints oven-floor-build-guide.pdf, made easy for home and Wi-Fi printers (tools/printsafe.js),
and the same pages in parts of whole phases in oven-floor-build-guide-parts/ (for a printer that chokes on one long job).

usage: python3 make_guide.py [--only REGEX] [--out DIR] [--no-pdf] | --parts KEY[:regex] | --parts types | --coverage
  --only      build only the steps whose id matches (a preview; the front pages are left out)
  --out       where guide.html / the PDF go (default: this folder, oven-floor-build-guide.pdf)
  --no-pdf    stop after the HTML and the checks
  --parts     list the part labels an entry picks out ('types': every part type)
  --coverage  which parts no step (or two steps) adds
Pictures are cached by their view (GUIDE_CACHE, default a folder in the system temp dir), so a rebuild only renders what changed.
"""
import base64, collections, hashlib, html, io, json, math, os, re, subprocess, sys, tempfile
import numpy as np
from PIL import Image

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import parts  # noqa: E402
from geom import *  # noqa: E402,F401,F403

TOOLS = os.path.join(here, "tools", "guide")
GDIR = os.path.join(here, "guide")
CACHE = os.environ.get("GUIDE_CACHE", os.path.join(tempfile.gettempdir(), "oven-floor-guide-cache"))
DATE = "12 Dec 2026"
REV = "H"

args = sys.argv[1:]
if "--help" in args or "-h" in args:
    print(__doc__.strip())
    sys.exit(0)
def opt(name, default=None):
    if name in args:
        i = args.index(name)
        return args[i + 1] if i + 1 < len(args) and not args[i + 1].startswith("--") else True
    return default
ONLY = opt("--only")
PARTS_Q = opt("--parts")
COVER = "--coverage" in args
OUT = opt("--out", here)
NOPDF = "--no-pdf" in args

DB = parts.build()
TY = {T["key"]: T for T in DB.types}
TIX = {T["key"]: i for i, T in enumerate(DB.types)}
MKKEY = {}
for T in DB.types:
    if T["mk"]:
        MKKEY.setdefault(T["mk"], T["key"])
HOLDS = {k: (when, text) for k, when, text in parts.holds(DB)}
PHASES = parts.PHASES
PLANS = json.load(open(os.path.join(here, "plans.json")))
DWG = PLANS.get("drawings") or {}
_tkey = lambda p: DB.types[p["t"]]["key"] if isinstance(p["t"], int) else p["t"]
CONN_V = {c["id"]: c["view"] for c in parts.conns()}     # the 3D page's close-up of every kind of joint
PARTS_BY = collections.defaultdict(list)
for p in DB.parts:
    PARTS_BY[_tkey(p)].append(p)


def sp(v):
    """Thousands with a thin space, as on the drawings: 12 000, −2 105."""
    s = f"{v:g}" if isinstance(v, float) else str(v)
    m = re.match(r"^(-?)(\d+)(\.\d+)?$", s)
    if not m:
        return s
    a, b, c = m.groups()
    b = re.sub(r"(?<=\d)(?=(\d{3})+$)", " ", b) if len(b) > 4 else b
    return ("−" if a else "") + b + (c or "")


# ------------------------------------------------------------------ steps
def entry(e):
    """'key' or 'key:regex' -> (key, compiled regex or None)."""
    k, _, r = e.partition(":")
    if k not in TY:
        raise SystemExit(f"unknown part type '{k}' in '{e}'")
    return k, (re.compile(r) if r else None)


def match(entries):
    """The parts a list of entries picks out."""
    out = []
    for e in entries or []:
        k, rx = entry(e)
        got = [p for p in PARTS_BY[k] if rx is None or rx.search(p.get("l") or "")]
        if not got:
            raise SystemExit(f"'{e}' matches no part")
        out += got
    return out


def load_steps():
    files = sorted(f for f in os.listdir(GDIR) if f.endswith(".json"))
    secs = []
    for f in files:
        try:
            d = json.load(open(os.path.join(GDIR, f), encoding="utf-8"))
        except (ValueError, OSError) as e:
            if "--only" in sys.argv or "--parts" in sys.argv or "--coverage" in sys.argv:
                print(f"  skipping {f}: {e}")     # someone else's file, half written: don't block a preview
                continue
            raise SystemExit(f"{f}: {e}")
        d["file"] = f
        secs.append(d)
    return secs


SECS = load_steps()
STEPS = [dict(st, sec=s) for s in SECS for st in s["steps"]]
IDS = [s["id"] for s in STEPS]
dup = [i for i, c in collections.Counter(IDS).items() if c > 1]
if dup:
    raise SystemExit(f"step ids used twice: {dup}")

# the build state: which parts each site step adds
ADDED = collections.Counter()
STATE = []                    # entries added so far, in order
for st in STEPS:
    st["before"] = list(STATE)
    if st.get("where", "site") == "site":
        for e in st.get("adds", []):
            for p in match([e]):
                ADDED[id(p)] += 1
        STATE += st.get("adds", [])
    st["after"] = list(STATE)
_unadded = [T["key"] for T in DB.types if T["ph"] > 0 and not any(ADDED[id(p)] for p in PARTS_BY[T["key"]])]
for st in STEPS:
    if st.get("where", "site") == "site" and st["sec"]["section"] == "stage":
        fill = [k for k in _unadded if TY[k]["ph"] < st["sec"]["stage"] and k not in ("panel", "outer")]
        st["before"] = st["before"] + fill
        st["after"] = st["after"] + fill


def coverage():
    """Every part in the model is added by exactly one site step (context the guide never builds is listed)."""
    never, twice = collections.Counter(), collections.Counter()
    for p in DB.parts:
        k = _tkey(p)
        if TY[k]["ph"] == 0:
            continue
        n = ADDED[id(p)]
        if n == 0:
            never[k] += 1
        elif n > 1:
            twice[k] += 1
    return never, twice


# ------------------------------------------------------------------ pictures
PXMM = 7.0                     # picture pixels per mm on the page (about 180 dpi)
RENDER_K = 1.25                # render this much bigger, then scale down: smoother edges


def view_for(st, pic, vid, wmm, hmm):
    """A renderer view for a picture spec: the build up to this step, this step's parts orange."""
    w, h = round(wmm * PXMM * RENDER_K), round(hmm * PXMM * RENDER_K)
    v = dict(id=vid, w=w, h=h, fade=pic.get("fade", 0.3))
    if pic.get("iso"):                                   # a part on its own (shop pictures)
        v["show"] = pic["iso"] + pic.get("extra", [])
        v["newT"] = pic.get("new", pic["iso"])
        v["hideT"] = ["slab"] + pic.get("hide", [])
    else:
        v["show"] = (st["after"] if st.get("where", "site") == "site" else st["before"]) + pic.get("extra", [])
        v["newT"] = pic.get("new", st.get("adds", []) if st.get("where", "site") == "site" else [])
    if pic.get("new2"):
        v["new2"] = pic["new2"]
    if pic.get("hide") and not pic.get("iso"):
        v["hideT"] = pic["hide"]
    for k in ("cx", "cy", "cz", "cxf", "cyf"):
        if k in (pic.get("cut") or {}):
            v[k] = pic["cut"][k]
    cam = pic.get("cam") or {}
    if "conn" in cam:                                    # a close-up from the 3D page's joint catalogue
        cv = CONN_V[cam["conn"]]
        z = cam.get("zoom", 1.0)
        v["t"] = cv["t"]
        v["p"] = [cv["t"][i] + (cv["p"][i] - cv["t"][i]) * z for i in range(3)]
        for k in ("cx", "cy", "cz", "cxf", "cyf"):
            if k in cv and not (pic.get("cut") or {}):
                v[k] = cv[k]
    elif "target" in cam:
        p_, t_ = parts.cam(*cam["target"], cam.get("az", 215), cam.get("el", 30), cam["d"])
        v["p"], v["t"] = p_, t_
    else:
        fit = cam.get("fit") or v["newT"] or v["show"]
        v["fit"] = dict(keys=fit, az=cam.get("az", 235) or 360, el=cam.get("el", 34), pad=cam.get("pad", 1.08))   # the renderer reads az 0 as "not given"
        if cam.get("box"):
            v["fit"]["box"] = cam["box"]
        if cam.get("clip"):
            v["fit"]["clip"] = cam["clip"]
    if cam.get("fov"):
        v["fov"] = cam["fov"]
    v["labels"] = []
    if pic.get("lines"):
        pic["lines"] = expand_lines(pic["lines"])
    for j, ln in enumerate(pic.get("lines") or []):
        v["labels"] += [dict(id=f"Ka{j}", at=ln["a"]), dict(id=f"Kb{j}", at=ln["b"])]
    for i, L in enumerate(pic.get("labels") or []):
        q = dict(id=f"L{i}")
        if L.get("at"):
            q["at"] = L["at"]
        else:
            q["keys"] = L.get("keys") or v["newT"]
            if L.get("l"):
                q["l"] = L["l"]
            q["per"] = 2
        v["labels"].append(q)
    return v


def expand_lines(lines):
    """Line presets drawn from the model: "cps" (cross purlin web lines), "longs" (top purlin web lines), "door",
    "centre", "outline"; "@z" sets the height (default 0, the slab). Anything else is a line spec as it is."""
    out = []
    for ln in lines or []:
        if not isinstance(ln, str):
            out.append(ln)
            continue
        name, _, z = ln.partition("@")
        z = float(z) if z else 0.0
        if name == "cps":
            out += [dict(a=[x, -CP_HALF, z], b=[x, CP_HALF, z], text=f"C{j + 1}  {sp(x)}", style="chalk", along=True) for j, x in enumerate(CPX)]
        elif name == "longs":
            out += [dict(a=[x0, y, z], b=[x1, y, z], text=f"L{i + 1}  {sp(y)}", at="b", style="rail" if role == "rail" else "chalk") for i, (y, d_, x0, x1, role, t_) in enumerate(LONG)]
        elif name == "door":
            out.append(dict(a=[0, -EDGE - 350, z], b=[0, EDGE + 350, z], text="door line x = 0", at="b", style="door"))
        elif name == "centre":
            out.append(dict(a=[X0 - 300, 0, z], b=[X1 + 300, 0, z], text="centreline", at="b", style="centre"))
        elif name == "outline":
            out += [dict(a=[X0, -EDGE, z], b=[X1, -EDGE, z], style="edge"), dict(a=[X1, -EDGE, z], b=[X1, EDGE, z], style="edge"),
                    dict(a=[X1, EDGE, z], b=[X0, EDGE, z], style="edge"), dict(a=[X0, EDGE, z], b=[X0, -EDGE, z], style="edge")]
        else:
            raise SystemExit(f"unknown line preset '{ln}'")
    return out


def vkey(v):
    return hashlib.sha1(json.dumps({k: v[k] for k in sorted(v) if k != "id"}, sort_keys=True).encode()).hexdigest()[:16]


def render_all(views):
    """Render the views not in the cache yet; returns {id: (png path, json)}.
    The cache folder is named by the model and renderer contents, so a rebuilt model never mixes with old pictures."""
    import shutil
    mh = hashlib.sha1(open(os.path.join(here, "parts.js"), "rb").read() + open(os.path.join(TOOLS, "g3d.js"), "rb").read() + open(os.path.join(TOOLS, "mkg3d.py"), "rb").read()).hexdigest()[:12]
    cdir = os.path.join(CACHE, "m" + mh)
    os.makedirs(cdir, exist_ok=True)
    page = os.path.join(cdir, "g3d.html")
    if not os.path.exists(page):
        tmpd = os.path.join(cdir, f"tmp-{os.getpid()}")
        os.makedirs(tmpd, exist_ok=True)
        subprocess.run([sys.executable, os.path.join(TOOLS, "mkg3d.py"), tmpd], check=True)
        os.replace(os.path.join(tmpd, "g3d.html"), page)
        shutil.rmtree(tmpd, ignore_errors=True)
    todo = []
    for v in views:
        v["_h"] = vkey(v)
        if not os.path.exists(os.path.join(cdir, v["_h"] + ".json")):
            todo.append(dict(v, id=v["_h"]))
    if todo:
        vf = os.path.join(cdir, f"todo-{os.getpid()}.json")
        json.dump([{k: x for k, x in v.items() if k != "_h"} for v in todo], open(vf, "w"))
        r = subprocess.run(["node", os.path.join(TOOLS, "gshot.js"), page, vf, cdir], capture_output=True, text=True)
        print("render:", r.stdout.strip()[:600], r.stderr.strip()[:600])
        if r.returncode:
            raise SystemExit("rendering failed")
    out = {}
    for v in views:
        out[v["id"]] = (os.path.join(cdir, v["_h"] + ".png"), json.load(open(os.path.join(cdir, v["_h"] + ".json"))))
    return out


# ------------------------------------------------------------------ labels: placed clear of the steel
LAB_MM = 3.3                   # label text height on the page, mm


def occupancy(png, scale):
    im = Image.open(png).convert("RGB")
    if scale != 1:
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.BILINEAR)
    a = np.asarray(im).astype(np.float32) / 255
    lum = a.mean(axis=2)
    sat = a.max(axis=2) - a.min(axis=2)
    return (lum < 0.83) | (sat > 0.12)                   # steel, wool, orange: occupied; white and the pale slab: free


def text_w(s, size):
    """Rough width of Barlow semibold text in the same units as size."""
    wide = sum(1 for c in s if c in "MWmw@%")
    narrow = sum(1 for c in s if c in "il1.,:;|' ()")
    return size * (0.53 * (len(s) - wide - narrow) + 0.8 * wide + 0.3 * narrow)


def place_labels(occ, specs, cands, pxmm, near=False):
    """Greedy: each label goes where its box covers the least steel and crosses nothing, with the shortest leader.
    near=True (a busy picture with no clear space): short leaders count for more than keeping off the steel."""
    w_steel, w_r = (1.2, 5.0) if near else (6, 1.6)
    H, W = occ.shape
    integ = occ.astype(np.int32).cumsum(0).cumsum(1)
    def area(x0, y0, x1, y1):
        x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(W - 1, int(x1)), min(H - 1, int(y1))
        if x1 <= x0 or y1 <= y0:
            return 0
        return int(integ[y1, x1] - integ[y0, x1] - integ[y1, x0] + integ[y0, x0])
    fs = LAB_MM * pxmm
    pad = 0.45 * fs
    placed = []
    def seg_x(a, b, c, d):
        def ccw(p, q, r):
            return (r[1] - p[1]) * (q[0] - p[0]) > (q[1] - p[1]) * (r[0] - p[0])
        return ccw(a, c, d) != ccw(b, c, d) and ccw(a, b, c) != ccw(a, b, d)
    def box_hit(b1, b2, m=0):
        return not (b1[2] + m < b2[0] or b2[2] + m < b1[0] or b1[3] + m < b2[1] or b2[3] + m < b1[1])
    def seg_box(a, b, bx):
        x0, y0, x1, y1 = bx
        if x0 <= a[0] <= x1 and y0 <= a[1] <= y1:
            return True
        edges = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
        return any(seg_x(a, b, c, d) for c, d in edges)
    order = sorted(range(len(specs)), key=lambda i: (len(cands[i]) or 99))
    for i in order:
        txt = specs[i]["text"]
        bw, bh = text_w(txt, fs) + 2 * pad, fs + 2 * pad
        best = None
        pool = cands[i][:24] if cands[i] else []
        if specs[i].get("pref") and pool:
            fx, fy = specs[i]["pref"]
            pool = sorted(pool, key=lambda c: (c["x"] / W - fx) ** 2 + (c["y"] / H - fy) ** 2)[:8]
        for c in pool:
            ax, ay = c["x"], c["y"]
            for r in (0.06, 0.09, 0.13, 0.18, 0.24, 0.31, 0.4):
                R = r * min(W, H)
                for k in range(16):
                    t = 2 * math.pi * k / 16
                    ex, ey = ax + R * math.cos(t), ay + R * math.sin(t)
                    # box attached at the leader end by its nearest side
                    bx0 = ex - (0 if math.cos(t) > 0.3 else bw if math.cos(t) < -0.3 else bw / 2)
                    by0 = ey - (0 if math.sin(t) > 0.3 else bh if math.sin(t) < -0.3 else bh / 2)
                    bx = (bx0, by0, bx0 + bw, by0 + bh)
                    if bx[0] < 4 or bx[1] < 4 or bx[2] > W - 4 or bx[3] > H - 4:
                        continue
                    if any(box_hit(bx, q["box"], fs * 0.4) for q in placed):
                        continue
                    lead = ((ax, ay), (ex, ey))
                    if any(seg_x(lead[0], lead[1], q["lead"][0], q["lead"][1]) for q in placed):
                        continue
                    if any(seg_box(lead[0], lead[1], q["box"]) for q in placed):
                        continue
                    if any(seg_box(q["lead"][0], q["lead"][1], bx) for q in placed):     # nor may an earlier leader cross this box
                        continue
                    if any(box_hit(bx, (q["lead"][0][0] - 6, q["lead"][0][1] - 6, q["lead"][0][0] + 6, q["lead"][0][1] + 6)) for q in placed):
                        continue
                    steel = area(*bx) / (bw * bh)
                    score = steel * w_steel + r * w_r
                    if best is None or score < best[0]:
                        best = (score, dict(box=bx, lead=lead, text=txt, anchor=(ax, ay), mark=specs[i].get("mark")))
            if best and best[0] < 0.25:
                break
        if best:
            placed.append(best[1])
        else:
            print(f"  label '{txt}' could not be placed" + (" (no part of it is in view)" if not cands[i] else f" (no room near its {len(cands[i])} anchor points)"))
    return placed, fs, pad


LINE_ST = {   # stroke, width mm, dash (mm), text colour
    "chalk": ("#1971c2", .32, None, "#155d9c"), "rail": ("#e8590c", .38, None, "#b4440a"), "door": ("#c92a2a", .4, (2.4, 1.2), "#a51d1d"),
    "centre": ("#5b6873", .25, (4, 1, .8, 1), "#5b6873"), "dim": ("#1d2730", .25, None, "#1d2730"), "diag": ("#e8590c", .45, (3, 1.4), "#b4440a"),
    "edge": ("#5b6873", .32, None, "#5b6873")}


def line_svg(lines, pts, k):
    """Chalk lines, dimension lines and the like, drawn over a picture from their projected end points."""
    out = []
    fs = LAB_MM * 0.82 * PXMM
    for j, ln in enumerate(lines):
        a, b = pts.get(f"Ka{j}"), pts.get(f"Kb{j}")
        if not a or not b:
            continue
        ax, ay, bx, by = a["x"] * k, a["y"] * k, b["x"] * k, b["y"] * k
        col, wmm, dash, tcol = LINE_ST.get(ln.get("style", "chalk"), LINE_ST["chalk"])
        da = f' stroke-dasharray="{" ".join(f"{d * PXMM:.1f}" for d in dash)}"' if dash else ""
        out.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{col}" stroke-width="{wmm * PXMM:.1f}"{da} stroke-linecap="round"/>')
        if ln.get("style") == "dim":
            for (x, y), (ox, oy) in (((ax, ay), (bx, by)), ((bx, by), (ax, ay))):
                L = math.hypot(ox - x, oy - y) or 1
                ux, uy = (ox - x) / L, (oy - y) / L
                s_ = 1.6 * PXMM
                out.append(f'<path d="M{x:.1f} {y:.1f} L{x + ux * s_ - uy * s_ * .35:.1f} {y + uy * s_ + ux * s_ * .35:.1f} L{x + ux * s_ + uy * s_ * .35:.1f} {y + uy * s_ - ux * s_ * .35:.1f}Z" fill="{col}"/>')
        t = ln.get("text")
        if not t:
            continue
        where = ln.get("at", "mid" if ln.get("style") in ("dim", "diag") else "a")
        L = math.hypot(bx - ax, by - ay) or 1
        ux, uy = (bx - ax) / L, (by - ay) / L
        if where == "mid":
            f_ = ln.get("t", 0.5)
            tx, ty = ax + (bx - ax) * f_, ay + (by - ay) * f_
            ang = math.degrees(math.atan2(uy, ux))
            if ang > 90 or ang < -90:
                ang += 180
            if ln.get("flat"):
                ang = 0
            out.append(f'<text x="{tx:.1f}" y="{ty - fs * .35:.1f}" font-size="{fs:.1f}" text-anchor="middle" class="lx" fill="{tcol}" transform="rotate({ang:.1f} {tx:.1f} {ty:.1f})">{html.escape(t)}</text>')
        elif ln.get("along"):                             # along the line, running outward from its end
            (x, y), (dx, dy) = ((ax, ay), (-ux, -uy)) if where == "a" else ((bx, by), (ux, uy))
            off = 1.2 * PXMM
            tx, ty = x + dx * off, y + dy * off
            ang = math.degrees(math.atan2(dy, dx))
            anc = "start"
            if ang > 90 or ang <= -90:
                ang += 180
                anc = "end"
            out.append(f'<text x="{tx:.1f}" y="{ty + fs * .35:.1f}" font-size="{fs:.1f}" text-anchor="{anc}" class="lx" fill="{tcol}" transform="rotate({ang:.1f} {tx:.1f} {ty:.1f})">{html.escape(t)}</text>')
        else:
            (x, y), (dx, dy) = ((ax, ay), (-ux, -uy)) if where == "a" else ((bx, by), (ux, uy))
            off = 1.4 * PXMM
            tx, ty = x + dx * off, y + dy * off
            anc = "end" if dx < -0.35 else ("start" if dx > 0.35 else "middle")
            ty += fs * (0.35 if abs(dy) < 0.6 else (0.85 if dy > 0 else -0.1))
            out.append(f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="{fs:.1f}" text-anchor="{anc}" class="lx" fill="{tcol}">{html.escape(t)}</text>')
    return "".join(out)


def overlay(placed, fs, pad, W, H, pre=""):
    out = [f'<svg class="ov" viewBox="0 0 {W} {H}" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">{pre}']
    for q in placed:
        (ax, ay), (ex, ey) = q["lead"]
        x0, y0, x1, y1 = q["box"]
        cx, cy = min(max(ex, x0), x1), min(max(ey, y0), y1)
        out.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{cx:.1f}" y2="{cy:.1f}" class="ld" stroke-width="{fs * .11:.1f}"/>')
        out.append(f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="{fs * .22:.1f}" class="dt" stroke-width="{fs * .08:.1f}"/>')
        out.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" rx="{fs * .25:.1f}" class="lb" stroke-width="{fs * .07:.1f}"/>')
        t = html.escape(q["text"])
        m = re.match(r"^([A-Z]\d+[a-z]?|[A-Z]{1,2}\d*[a-z]?|F\d+[a-z]?|S\d+[a-z]?|N\d+[a-z]?)\s+(.*)$", q["text"])
        if m and re.match(r"^[A-Z]", m.group(1)) and any(ch.isdigit() for ch in m.group(1)):
            t = f'<tspan class="lm">{html.escape(m.group(1))}</tspan> {html.escape(m.group(2))}'
        out.append(f'<text x="{x0 + pad:.1f}" y="{y0 + pad + fs * .8:.1f}" font-size="{fs:.1f}" class="lt">{t}</text>')
    out.append("</svg>")
    return "".join(out)


def figure(pic_res, spec, wmm, hmm, cls="", caption=None):
    """The picture with its labels, as HTML: a JPEG plus an SVG overlay in the same pixel frame."""
    png, meta = pic_res
    im = Image.open(png).convert("RGB")
    tw, th = round(wmm * PXMM), round(hmm * PXMM)
    k = tw / im.width
    im = im.resize((tw, th), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=82, optimize=True)
    ov = ""
    labels = spec.get("labels") or []
    lines = spec.get("lines") or []
    lsvg = ""
    if lines:
        pts = {x["id"]: x["cands"][0] for x in meta["labels"] if x["id"].startswith("K")}
        lsvg = line_svg(lines, pts, k)
    if labels or lines:
        occ = occupancy(png, k)
        cands = []
        for i, L in enumerate(labels):
            got = next((x for x in meta["labels"] if x["id"] == f"L{i}"), None)
            cs = [dict(c, x=c["x"] * k, y=c["y"] * k) for c in (got["cands"] if got else []) if c.get("vis", True)]
            if not cs:
                print(f"  label '{L['text']}': nothing visible to point at")
            cands.append(cs)
        placed, fs, pad = place_labels(occ, labels, cands, PXMM, near=bool(spec.get("lab_near"))) if labels else ([], LAB_MM * PXMM, 0)
        ov = overlay(placed, fs, pad, tw, th, lsvg)
    cap = f'<figcaption>{caption}</figcaption>' if caption else ""
    return (f'<figure class="pic {cls}" style="width:{wmm:.1f}mm"><div class="frame" style="width:{wmm:.1f}mm;height:{hmm:.1f}mm">'
            f'<img src="data:image/jpeg;base64,{base64.b64encode(b.getvalue()).decode()}" alt="">{ov}</div>{cap}</figure>')


# ------------------------------------------------------------------ diagrams (SVG, drawn here or taken from the plan set)
DSTYLE = re.sub(r"([^{}]+)\{", lambda m: ",".join("svg.pl " + x.strip() for x in m.group(1).split(",")) + "{",
                PLANS.get("style", ""))          # the plan set's classes (.t, .sl, .n ...) only inside its drawings
DVARS = PLANS.get("print_vars", "")
INK, MUT, NEWC, RULE = "#1d2730", "#5b6873", "#e8590c", "#c9d1d7"


def svg(vb, body, cls="dg"):
    x, y, w, h = vb
    return f'<svg class="{cls}" viewBox="{x:.1f} {y:.1f} {w:.1f} {h:.1f}" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">{body}</svg>'


def T(x, y, s, size, anchor="start", weight=500, fill=INK, rot=None, extra=""):
    tr = f' transform="rotate({rot} {x:.1f} {y:.1f})"' if rot is not None else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size:.2f}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}"{tr}{extra}>'
            f'{html.escape(str(s))}</text>')


def setout_svg(W_=277, H_=128):
    """Plan: where every cross purlin (C1–C21) and top purlin (L1–L8) goes, with the door line and the numbers to chalk."""
    k = min((W_ - 46) / (X1 - X0), (H_ - 50) / (2 * EDGE))   # mm on the page per mm of floor
    ox = (W_ - (X1 - X0) * k) / 2 - 2
    X = lambda x: ox + (x - X0) * k
    Y = lambda y: 21 + (EDGE - y) * k
    b = []
    b.append(f'<rect x="{X(X0):.1f}" y="{Y(EDGE):.1f}" width="{(X1 - X0) * k:.1f}" height="{2 * EDGE * k:.1f}" fill="#f4f6f7" stroke="{RULE}" stroke-width=".3"/>')
    # top purlin lines
    for i, (y, dirn, x0, x1, role, t) in enumerate(LONG):
        col = {"rail": NEWC, "wall": "#1971c2", "edge": MUT}[role]
        nudge = {"edge": -1.9 if y > 0 else 1.9, "wall": 1.6 if y > 0 else -1.6}.get(role, 0)   # edge and wall lines are 155 apart
        b.append(f'<line x1="{X(x0):.1f}" y1="{Y(y):.1f}" x2="{X(x1):.1f}" y2="{Y(y):.1f}" stroke="{col}" stroke-width=".9"/>')
        b.append(T(X(X1) + 2, Y(y) + 1.2 + nudge, f"L{i + 1}", 3.4, weight=700, fill=col))
        b.append(T(X(X0) - 2, Y(y) + 1.0 + nudge, f"{sp(y)}", 2.7, anchor="end", fill=col))
    # cross purlins
    for j, x in enumerate(CPX):
        fixed = j in FIXED_CPS
        b.append(f'<line x1="{X(x):.1f}" y1="{Y(CP_HALF):.1f}" x2="{X(x):.1f}" y2="{Y(-CP_HALF):.1f}" stroke="{INK}" stroke-width="{.7 if not fixed else 1.1}"/>')
        d = CP_DIR[j]
        b.append(f'<path d="M{X(x):.1f} {Y(0) - 3:.1f} l{d * 2.2:.1f} 1.2 l{-d * 2.2:.1f} 1.2" fill="none" stroke="{INK}" stroke-width=".35"/>')
        b.append(T(X(x), Y(EDGE) - 2.2, f"C{j + 1}", 2.9, anchor="middle", weight=700))
        b.append(T(X(x) + 1.0, Y(-EDGE) + 2.2, sp(x), 2.6, anchor="end", rot=-90, fill=INK))
    # base edge purlins
    for s in (-1, 1):
        b.append(f'<line x1="{X(X0):.1f}" y1="{Y(s * BEP_W):.1f}" x2="{X(X1):.1f}" y2="{Y(s * BEP_W):.1f}" stroke="{INK}" stroke-width="1.3"/>')
    # door line, centreline, front closer
    b.append(f'<line x1="{X(0):.1f}" y1="{Y(EDGE) - 6:.1f}" x2="{X(0):.1f}" y2="{Y(-EDGE) + 15:.1f}" stroke="#c92a2a" stroke-width=".6" stroke-dasharray="3 1.5"/>'.replace(f'y2="{Y(-EDGE) + 15:.1f}"', f'y2="{Y(-EDGE) + 1:.1f}"'))
    b.append(T(X(0) + 1.2, Y(EDGE) - 7.4, "DOOR LINE x = 0", 2.9, weight=700, fill="#c92a2a"))
    b.append(f'<line x1="{X(X0) - 4:.1f}" y1="{Y(0):.1f}" x2="{X(X1) + 4:.1f}" y2="{Y(0):.1f}" stroke="{MUT}" stroke-width=".3" stroke-dasharray="6 1.5 1 1.5"/>')
    b.append(T(X(X0), Y(-EDGE) + 14, f"front x = {sp(X0)}", 2.7, fill=MUT))
    b.append(T(X(X1), Y(-EDGE) + 14, f"rear x = {sp(X1)}", 2.7, anchor="end", fill=MUT))
    # dimension chain
    yd = Y(-EDGE) + 21
    xs = [X0] + list(CPX[:3]) + [CPX[-2], CPX[-1], X1]
    for a in xs:
        b.append(f'<line x1="{X(a):.1f}" y1="{yd - 1.5:.1f}" x2="{X(a):.1f}" y2="{yd + 1.5:.1f}" stroke="{INK}" stroke-width=".3"/>')
    b.append(f'<line x1="{X(X0):.1f}" y1="{yd:.1f}" x2="{X(X1):.1f}" y2="{yd:.1f}" stroke="{INK}" stroke-width=".3"/>')
    segs = list(zip(xs[:-1], xs[1:]))
    for n_, (a, c) in enumerate(segs):
        lab = sp(c - a) if not (a == CPX[2] and c == CPX[-2]) else f"{len(CPX) - 4} × 600 = {sp(CPX[-2] - CPX[2])}"
        narrow = (c - a) * k < len(lab) * 1.5
        b.append(T((X(a) + X(c)) / 2, yd + 3.4 if narrow else yd - 1.0, lab, 2.6, anchor="middle"))
    # flange arrows key and fixed point
    b.append(T(X(CPX[0]) - 1, Y(EDGE) - 11.2, "C1 and C2: the fixed point", 2.7, fill=INK, weight=600))
    b.append(T(X(X1), Y(EDGE) - 11.2, "arrows: the way the flanges point · C21 turned round · dash-dot: the centreline", 2.5, anchor="end", fill=MUT))
    return svg((0, 0, W_, H_), "".join(b))


def packs_svg(W_=180, H_=113):
    """The pack rule: the purlin underside is the same height everywhere, so the pack fills whatever the slab leaves."""
    lo, hi = PACK_MIN, PACK_MAX
    b = []
    cw = (W_ - 8) / 5
    fs = min(3.6, cw / 11)
    sc = min(3.2, (H_ - 38 - 5 * fs) / (hi + 8))        # drawing mm per mm of pack (exaggerated)
    top = 15 + 3 * fs
    b.append(T(4, 4 + fs * 1.2, "How thick is each pack? Compare its spot with the datum spot.", fs * 1.15, weight=700))
    b.append(T(4, 4 + fs * 2.6, "The underside of the cross purlins is the same height everywhere: the pack fills the gap.", fs * .9, fill=MUT))
    rows = [(f"more than {SHIM - lo} higher", "grind the bump down", None, SHIM - lo + 2, "#c92a2a"),
            (f"up to {SHIM - lo} higher", f"thinner pack, down to {lo}", lo, SHIM - lo, INK),
            ("the datum spot", f"a {SHIM} pack", SHIM, 0, NEWC),
            (f"up to {hi - SHIM} lower", f"thicker pack, up to {hi}", hi, -(hi - SHIM), INK),
            (f"more than {hi - SHIM} lower", "stop and ask", None, -(hi - SHIM) - 3, "#c92a2a")]
    datum = top + (SHIM + 6) * sc
    for i, (a, c, t, rise, col) in enumerate(rows):
        x = 4 + i * cw
        sl = datum - rise * sc + SHIM * sc               # slab surface here
        b.append(f'<rect x="{x + 2:.1f}" y="{sl:.1f}" width="{cw - 4:.1f}" height="{H_ - 4 * fs - 8 - sl:.1f}" fill="#e4e4df" stroke="#b8b8b0" stroke-width=".25"/>')
        b.append(f'<rect x="{x + 2:.1f}" y="{top:.1f}" width="{cw - 4:.1f}" height="{datum - top:.1f}" fill="#bcc5cc" stroke="{INK}" stroke-width=".25"/>')
        if t:
            b.append(f'<rect x="{x + cw / 2 - cw * .22:.1f}" y="{datum:.1f}" width="{cw * .44:.1f}" height="{t * sc:.1f}" fill="{NEWC if t == SHIM else "#9a6440"}" stroke="{INK}" stroke-width=".25"/>')
            b.append(T(x + cw / 2, datum + t * sc / 2 + fs * .35, f"{t}", fs * .95, anchor="middle", weight=700, fill="#fff"))
        else:
            b.append(T(x + cw / 2, (datum + sl) / 2 + fs * .35, "✕", fs * 1.3, anchor="middle", weight=700, fill="#c92a2a"))
        yb = H_ - 4 * fs - 4
        b.append(T(x + cw / 2, yb + fs * 1.3, a, fs, anchor="middle", weight=700, fill=col))
        b.append(T(x + cw / 2, yb + fs * 2.6, c, fs * .92, anchor="middle", fill=col))
    b.append(f'<line x1="2" y1="{datum:.1f}" x2="{W_ - 2:.1f}" y2="{datum:.1f}" stroke="{INK}" stroke-width=".3" stroke-dasharray="1.6 1"/>')
    b.append(T(W_ - 3, top - 1.2, "cross purlin (or base edge purlin)", fs * .8, anchor="end", fill=MUT))
    b.append(T(W_ - 3, H_ - 1.5, f"At most {PACK_MAX_PLATES} plates ({', '.join(str(p) for p in PACK_PLATES)}), thickest on top, a dab of adhesive under it. No grout.", fs * .8, anchor="end", fill=MUT))
    return svg((0, 0, W_, H_), "".join(b))


def punch_svg(mark, W_=180, H_=60):
    """A purlin's web with its punched hole pairs, positions from the end named (sized to its box, in mm)."""
    row = next((r for r in PLANS["punch"] if r[0] == mark), None)
    if not row or ":" not in row[4]:
        raise SystemExit(f"no punch pattern for {mark}")
    L = float(row[2].replace(" ", "").replace("\u2009", "").replace("\u202f", ""))
    nums = re.findall(r"\d{1,2}(?:[ \u2009\u202f]\d{3})+|\d+", row[4].split(":", 1)[1])
    pos = [float(re.sub(r"\D", "", v)) for v in nums]
    fs = min(3.2, H_ / 15)
    x0, x1 = 4, W_ - 4
    k = (x1 - x0) / L
    yt = 4 + fs * 2.6
    hh = min(14, H_ * .26)
    b = [T(x0, 4 + fs, f"{row[0]} {row[1]}: {row[2]} long, {row[3]} off", fs * 1.1, weight=700),
         T(x1, 4 + fs, row[4].split(":", 1)[0], fs * .85, anchor="end", fill=MUT),
         f'<rect x="{x0}" y="{yt:.1f}" width="{L * k:.1f}" height="{hh:.1f}" fill="#dde3e7" stroke="{INK}" stroke-width=".3"/>']
    lower_only = "lower hole" in row[5]
    upper_only = "upper hole" in row[5]
    groups = []
    for p_ in pos:
        if groups and (p_ - groups[-1][-1]) * k < fs * 1.1:
            groups[-1].append(p_)
        else:
            groups.append([p_])
    for g in groups:
        x = x0 + sum(g) / len(g) * k
        b.append(T(x + fs * .35, yt + hh + 1.4, " / ".join(sp(int(v)) for v in g), fs * .85, anchor="end", rot=-90))
    r_ = max(.7, hh * .09)
    for p_ in pos:                    # every pair is punched (a right-hand piece is the same part turned upside down);
        x = x0 + p_ * k               # filled: the hole a bolt goes through on this part, as it lies
        both = not (lower_only or upper_only) or "Both holes at" in row[5] and (p_ in (pos[0], pos[-1]))
        for yy, used in ((yt + hh * .22, both or upper_only), (yt + hh * .78, both or lower_only)):
            b.append(f'<circle cx="{x:.2f}" cy="{yy:.1f}" r="{r_:.2f}" fill="{INK if used else "#fff"}" stroke="{INK}" stroke-width=".25"/>')
    ly = H_ - 2 - fs * 1.15
    b.append(f'<circle cx="{x0 + r_:.2f}" cy="{ly - fs * .3:.2f}" r="{r_ * .8:.2f}" fill="{INK}" stroke="{INK}" stroke-width=".25"/>'
             f'<circle cx="{x0 + r_ * 4.2:.2f}" cy="{ly - fs * .3:.2f}" r="{r_ * .8:.2f}" fill="#fff" stroke="{INK}" stroke-width=".25"/>')
    b.append(T(x0 + r_ * 6, ly, "Punch both holes of every pair: 18 round, 43 in from the top and the bottom of the web, 134 apart. "
               "Filled: the hole the bolt goes through.", fs * .85, fill=MUT))
    b.append(T(x0, H_ - 2, row[5] + ".", fs * .85, fill=MUT))
    return svg((0, 0, W_, H_), "".join(b))


DRILL_PLATES = [   # (plate type, its screws, which plate to draw, name)
    ("chq", "cs", lambda b: b[3] < -200, "apron infill"),
    ("chq", "cs", lambda b: abs(b[2] + b[3]) < 1, "apron infill, middle"),
    ("cpc", "cpcs", lambda b: b[3] < 0, "corner cover"),
    ("tcv", "tcs", lambda b: b[3] < 0, "threshold cover")]


def drill_svg(W_=176, H_=98):
    """The chequer plates' drill plan, from the model: each plate seen from above, front edge (door end) at the top,
    the B1 side on the left; every hole centre in from the B1-side edge (below the plate) and back from the front edge
    (beside it). Two plates a row, one scale for all."""
    items = []
    for key, sk, pick, name in DRILL_PLATES:
        pl = next(p for p in PARTS_BY[key] if pick(p["b"][0]))
        x0, x1, y0, y1 = pl["b"][0][:4]
        size = (round(y1 - y0), round(x1 - x0))                       # across × along
        n = sum(1 for q in PARTS_BY[key] if (round(q["b"][0][3] - q["b"][0][2]), round(q["b"][0][1] - q["b"][0][0])) == size)
        holes = sorted({(round(c[0][2] - y0), round(c[0][1] - x0)) for q in PARTS_BY[sk] for c in [q["c"]]
                        if x0 < c[0][1] < x1 and y0 < c[0][2] < y1})
        items.append(dict(mk=TY[key]["mk"], name=name, size=size, n=n, holes=holes, hand=key in ("cpc", "tcv")))
    fs = 2.5
    note_h = fs * 2.9
    title_h, below, beside = fs * 1.9, fs * 3.4, fs * 4.2
    rows = [items[:2], items[2:]]
    sc = min((H_ - note_h - 2 * (title_h + below) - 4) / sum(max(it["size"][1] for it in r) for r in rows),
             min((W_ - 2 * beside - 12) / sum(it["size"][0] for it in r) for r in rows))
    b = []
    y = 1
    for r in rows:
        x = 2
        rh = max(it["size"][1] for it in r) * sc
        for it in r:
            a_, l_ = it["size"]
            w, h = a_ * sc, l_ * sc
            t = f'{it["mk"]} {it["name"]}: {sp(a_)} × {sp(l_)}, {it["n"]} off' + (", B1 side (B2: mirror image)" if it["hand"] else "")
            b.append(T(x, y + fs, t, fs * 1.02, weight=700))
            oy = y + title_h
            b.append(f'<rect x="{x:.2f}" y="{oy:.2f}" width="{w:.2f}" height="{h:.2f}" fill="#eef1f3" stroke="{INK}" stroke-width=".3"/>')
            b.append(T(x + w / 2, oy - .5, "front edge", fs * .72, anchor="middle", fill=MUT))
            b.append(T(x - .6, oy + h / 2, "B1 side", fs * .72, anchor="middle", fill=MUT, rot=-90))
            for u in sorted({hx for hx, hy in it["holes"]}):
                xx = x + u * sc
                b.append(f'<line x1="{xx:.2f}" y1="{oy + h:.2f}" x2="{xx:.2f}" y2="{oy + h + 1.4:.2f}" stroke="{INK}" stroke-width=".2"/>')
                b.append(T(xx + fs * .3, oy + h + 1.8, sp(u), fs * .82, anchor="end", rot=-90))
            for v in sorted({hy for hx, hy in it["holes"]}):
                yy = oy + v * sc
                b.append(f'<line x1="{x + w:.2f}" y1="{yy:.2f}" x2="{x + w + 1.4:.2f}" y2="{yy:.2f}" stroke="{INK}" stroke-width=".2"/>')
                b.append(T(x + w + 1.9, yy + fs * .3, sp(v), fs * .82))
            for hx, hy in it["holes"]:
                cx, cy = x + hx * sc, oy + hy * sc
                b.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r=".85" fill="#fff" stroke="{INK}" stroke-width=".3"/>'
                         f'<path d="M{cx - 1.3:.2f} {cy:.2f}h2.6M{cx:.2f} {cy - 1.3:.2f}v2.6" stroke="{INK}" stroke-width=".15"/>')
            x += w + beside + 8
        y += title_h + rh + below
    b.append(T(2, H_ - fs * 1.6, "Holes 6.5, drilled before galvanising. Hole centres: the numbers under a plate are in from its B1-side edge, "
               "the numbers beside it back from its front edge.", fs * .82, fill=MUT))
    b.append(T(2, H_ - .4, "Seen from above, front edge (door end) at the top. The B2-side corner and threshold covers are mirror images: "
               "measure them from their B2-side edge.", fs * .82, fill=MUT))
    return svg((0, 0, W_, H_), "".join(b))


def nogmap_svg(W_=175, H_=45):
    """Where every noggin goes, from the model: one strip per noggin row (front at the top), the B1 side on the left.
    Each top purlin is drawn as a C (its open side the way it points); each noggin orange with its cutting-list mark,
    its coped ends darker (a coped end slides into the open side of the purlin)."""
    cut = {}
    for r in csv.reader(open(os.path.join(here, "oven-floor-cutting-list.csv"), encoding="utf-8")):
        if r and re.fullmatch(r"A6[a-z]", r[0].strip()):
            cut[int(float(r[2]))] = (r[0].strip(), int(r[3]), r[4].split(".")[0].replace("Noggin, ", ""))
    rows = {}
    for p in PARTS_BY["nog"]:
        name, xs = re.match(r"Noggin (.+?), x = ([^,]+),", p["l"]).groups()
        x = float(re.sub(r"[^\d.]", "", xs)) * (-1 if xs.strip()[0] in "-\u2212" else 1)
        bb = p["b"]
        y0, y1 = min(b[2] for b in bb), max(b[3] for b in bb)
        cope = [(b[2] + b[3]) / 2 for b in bb if round(b[5] - b[4]) == 170]      # a coped end's web is 170 high
        mk = cut[min(cut, key=lambda L: abs(L - (y1 - y0)))][0]
        rows.setdefault((x, name), []).append((y0, y1, cope, mk))
    keys = sorted(rows)
    span = max(abs(t[0]) for t in LONG) + 70
    fs = 2.3
    lab_w = 34
    xl, xr = lab_w, W_ - 1.5
    k = (xr - xl) / (2 * span)
    Y = lambda y: xl + (y + span) * k
    title_h, hdr_h, leg_h, gap = fs * 1.5, fs * 1.6, fs * 2.9, fs * 1.6
    rh = (H_ - title_h - hdr_h - leg_h - gap) / len(keys)
    b = [T(0, fs * 1.05, "Noggin map, from the 3D model: front rows at the top, B1 side on the left. "
           "Each C is a top purlin, open the way it points.", fs * 1.02, weight=700)]
    for i, (y, dirn, x0, x1, role, t) in enumerate(LONG):
        b.append(T(Y(y + dirn * 35), title_h + hdr_h - .7, f"L{i + 1}", fs * .82, anchor="middle", weight=700, fill=MUT))
    yy = title_h + hdr_h
    for n, key in enumerate(keys):
        x, name = key
        if n and key[0] > 5000 > keys[n - 1][0]:          # the long gap: the main floor
            b.append(T((xl + xr) / 2, yy + gap * .68, f"x = {sp(int(keys[n - 1][0]))} to {sp(int(x))}: the main floor, no noggins",
                       fs * .8, anchor="middle", fill=MUT))
            yy += gap
        top, bot = yy + rh * .12, yy + rh * .88
        b.append(T(0, yy + rh / 2 + fs * .36, f"x = {sp(int(x))}", fs, weight=700))
        b.append(T(fs * 5.6, yy + rh / 2 + fs * .33, name, fs * .82, fill=MUT))
        b.append(f'<rect x="{xl:.2f}" y="{top:.2f}" width="{xr - xl:.2f}" height="{bot - top:.2f}" fill="#f4f6f7"/>')
        hb = (bot - top) * .62
        for y0, y1, cope, mk in sorted(rows[key]):
            b.append(f'<rect x="{Y(y0):.2f}" y="{(top + bot - hb) / 2:.2f}" width="{(y1 - y0) * k:.2f}" height="{hb:.2f}" fill="{NEWC}"/>')
            for c in cope:
                e0 = y0 if abs(c - y0) < abs(c - y1) else y1 - 80
                b.append(f'<rect x="{Y(e0):.2f}" y="{(top + bot - hb) / 2:.2f}" width="{80 * k:.2f}" height="{hb:.2f}" fill="#8f2d00"/>')
            b.append(T(Y((y0 + y1) / 2), (top + bot) / 2 + fs * .3, mk, fs * .78, anchor="middle", weight=700, fill="#fff"))
        for y, dirn, x0, x1, role, t in LONG:                 # the purlins there: web, flanges the way they point
            if x0 - 1 <= x <= x1 + 1:
                f_ = y + dirn * 70
                b.append(f'<path d="M{Y(f_):.2f} {top:.2f}H{Y(y):.2f}V{bot:.2f}H{Y(f_):.2f}" fill="none" stroke="{INK}" stroke-width=".45"/>')
        yy += rh
    leg = " · ".join(f"{mk} {sp(L)}, {how}, {q} off" for L, (mk, q, how) in sorted(cut.items(), key=lambda kv: kv[1][0]))
    b.append(T(0, H_ - fs * 1.45, leg + ".", fs * .82))
    b.append(f'<rect x="0" y="{H_ - fs * 1.05:.2f}" width="{fs * 1.6:.2f}" height="{fs * .75:.2f}" fill="#8f2d00"/>')
    b.append(T(fs * 2.0, H_ - .35, "coped end: flanges and lips cut 80 back, so it slides into the purlin's open side. "
               "Lengths are nominal: measure every spot.", fs * .82, fill=MUT))
    return svg((0, 0, W_, H_), "".join(b))


FAB_CROP = {   # blocks of the plan set's fab drawing (sheet 08), in its own units: x, y, w, h (the drawing only; add + for its notes)
    "A2": (-24, -22, 364, 304), "A3": (344, -22, 380, 304), "A15": (720, -22, 316, 304), "A7": (1030, -22, 276, 304),
    "A12": (1300, -22, 196, 304), "A18": (1490, -22, 146, 304), "A6": (-24, 470, 440, 310), "A8": (410, 470, 566, 310),
    "A9": (970, 470, 336, 310), "A10": (1312, 522, 324, 260)}
_CLIP = [0]


def plan_dwg(key, crop=None):
    d = DWG.get(key)
    if not d:
        raise SystemExit(f"drawing '{key}' is not in plans.json")
    vb = crop or d["vb"]
    _CLIP[0] += 1
    cid = f"gc{_CLIP[0]}"
    return (f'<svg class="pl dg" viewBox="{vb[0]} {vb[1]} {vb[2]} {vb[3]}" preserveAspectRatio="xMidYMid meet" '
            f'xmlns="http://www.w3.org/2000/svg"><clipPath id="{cid}"><rect x="{vb[0]}" y="{vb[1]}" width="{vb[2]}" height="{vb[3]}"/></clipPath>'
            f'<g clip-path="url(#{cid})">{d["body"]}</g></svg>')


def diagram(name, w=180, h=113):
    if name == "setout":
        return setout_svg(w, h)
    if name == "packs":
        return packs_svg(w, h)
    if name.startswith("punch:"):
        return punch_svg(name[6:], w, h)
    if name == "drill:chq":
        return drill_svg(w, h)
    if name == "nogmap":
        return nogmap_svg(w, h)
    if name.startswith("fab:"):
        mk, plus = name[4:].rstrip("+"), name.endswith("+")
        x, y, cw, ch = FAB_CROP[mk]
        return plan_dwg("fab", (x, y, cw, ch + (110 if plus else 0)))
    if name.startswith("dwg:"):
        k, _, c = name[4:].partition("@")
        return plan_dwg(k, [float(v) for v in c.split(",")] if c else None)
    raise SystemExit(f"unknown diagram '{name}'")


# ------------------------------------------------------------------ text helpers
def para(s):
    """Spec text: plain text with <b>..</b> allowed; numbers keep their thin spaces together."""
    s = html.escape(s, quote=False).replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>")
    s = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", " ", s)
    s = re.sub(r"(?<=\d) (?=°C)", "&nbsp;", s)
    return s


def need_rows(st):
    if st.get("need") is not None:
        rows = [list(r) for r in st["need"]]
    else:
        rows = []
        src = st.get("adds", []) if st.get("where", "site") == "site" else []
        got = collections.OrderedDict()
        for p in match(src):
            k = _tkey(p)
            T_ = TY[k]
            if not T_["mk"]:
                continue
            got.setdefault((T_["mk"], T_["n"]), 0)
            got[(T_["mk"], T_["n"])] += 1
        rows = [[m, n, q] for (m, n), q in got.items()]
    rows += [list(r) for r in st.get("need_extra", [])]
    return rows


SEC_NAME = {"make": "Make the parts"}
for i, ph in enumerate(PHASES):
    SEC_NAME[f"stage{i + 1}"] = ph
HAS0 = any(s["section"] == "stage" and s["stage"] == 0 for s in SECS)      # phase 0: mark out and survey, before you order
SEC_NAME["stage0"] = next((s.get("name") for s in SECS if s["section"] == "stage" and s["stage"] == 0), None) or "Mark out and survey"


def phase_foot(n):
    if n == 0:
        return f"Phase 0 · {html.escape(SEC_NAME['stage0'])}, before you order"
    return f"Phase {n} of {len(PHASES)} · {html.escape(SEC_NAME[f'stage{n}'])}"


import csv  # noqa: E402
PART_MARKS = {T["mk"] for T in DB.types if T["mk"]} | {r[0].strip() for r in csv.reader(open(os.path.join(here, "oven-floor-cutting-list.csv"), encoding="utf-8")) if r}


def sec_key(s):
    return s["section"] if s["section"] != "stage" else f"stage{s['stage']}"


# ------------------------------------------------------------------ page layout
def font_face():
    fd = os.path.join(TOOLS, "fonts")
    out = []
    for fam, pre in (("Barlow", "barlow-latin"), ("BarlowSC", "barlow-semi-condensed-latin")):
        for w in (400, 500, 600, 700):
            f = os.path.join(fd, f"{pre}-{w}-normal.woff2")
            if os.path.exists(f):
                out.append(f"@font-face{{font-family:'{fam}';font-weight:{w};src:url(data:font/woff2;base64,{base64.b64encode(open(f, 'rb').read()).decode()}) format('woff2')}}")
    return "\n".join(out)


CSS = """
@page{size:297mm 210mm;margin:0}
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:#fff;color:#1d2730;font-family:'Barlow','DejaVu Sans',sans-serif;font-size:10pt;line-height:1.3}
b{font-weight:700}
.pg{width:297mm;height:210mm;padding:8mm 10mm 6mm;position:relative;overflow:hidden;page-break-after:always;break-after:page;display:flex;flex-direction:column}
.pg:last-child{page-break-after:auto}
.top{display:flex;justify-content:space-between;align-items:center;height:6mm;font:600 7.6pt 'BarlowSC','Barlow','DejaVu Sans',sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#5b6873}
.prog{display:flex;gap:1.2mm}
.prog span{display:inline-block;min-width:5.6mm;height:5mm;line-height:5mm;padding:0 1.4mm;border-radius:1.2mm;background:#eef1f3;color:#7b8791;text-align:center;font-weight:700;letter-spacing:0}
.prog span.done{background:#d9dfe3;color:#4a5661}
.prog span.on{background:#e8590c;color:#fff}
.prog span.on.mk{background:#1971c2}
.head{display:flex;align-items:center;gap:4.5mm;height:17mm;margin-top:1.5mm}
.badge{flex:none;height:15mm;min-width:15mm;padding:0 2.6mm;border-radius:2.6mm;background:#e8590c;color:#fff;font:700 21pt/15mm 'BarlowSC','Barlow','DejaVu Sans',sans-serif;text-align:center}
.badge.mk{background:#1971c2}
.ttl h1{margin:0;font:600 21pt/1.05 'BarlowSC','Barlow','DejaVu Sans',sans-serif}
.ttl .sub{margin-top:1mm;font-size:10pt;color:#5b6873}
.tag{display:inline-block;padding:.2mm 1.6mm;border-radius:1mm;font-weight:700;font-size:8pt;letter-spacing:.05em;text-transform:uppercase;vertical-align:1px}
.tag.site{background:#fff0e6;color:#b4440a}.tag.shop{background:#e7f1fb;color:#155d9c}
.stop{margin-top:3mm;display:flex;gap:4mm;align-items:stretch;border-radius:2mm;background:#fff1f1;border:.5mm solid #c92a2a;padding:2mm 3mm;overflow:hidden}
.stop .sg{flex:none;width:17mm;border-radius:1.5mm;background:#c92a2a;color:#fff;font:700 13pt/1 'BarlowSC','Barlow','DejaVu Sans',sans-serif;display:flex;align-items:center;justify-content:center;text-align:center}
.stop .st{flex:1;font-size:9.2pt;line-height:1.25;overflow:hidden}
.stop .st b{color:#a51d1d}
.stop .sn{flex:none;width:52mm;font-size:8pt;color:#5b6873;display:flex;flex-direction:column;justify-content:space-around}
.stop .sn span{border-bottom:.25mm solid #b9a1a1;padding-bottom:.6mm}
.body{flex:1;display:flex;gap:6mm;margin-top:3mm;min-height:0}
.left{flex:none;width:180mm;display:flex;flex-direction:column;gap:3mm}
.right{flex:1;display:flex;flex-direction:column;gap:2.6mm;overflow:hidden;min-height:0}
figure.pic{margin:0;flex:none}
figure.pic .frame{position:relative;border:.3mm solid #d3d9de;border-radius:2mm;overflow:hidden;background:#fff}
figure.pic img{display:block;width:100%;height:100%}
figure.pic svg.ov{position:absolute;left:0;top:0;width:100%;height:100%}
figure.pic figcaption,.dgw figcaption{font-size:8.2pt;line-height:1.2;color:#5b6873;margin-top:1mm}
.ins{display:flex;gap:4mm}
.dgw{margin:0;flex:none}
.dgw .frame{border:.3mm solid #d3d9de;border-radius:2mm;background:#fff;padding:2mm;display:flex;align-items:center;justify-content:center}
.dgw svg{width:100%;height:100%;display:block}
svg.ov .ld{stroke:#1d2730;fill:none}
svg.ov .dt{fill:#fff;stroke:#1d2730}
svg.ov .lb{fill:#fff;stroke:#1d2730;fill-opacity:.94}
svg.ov .lt{font-family:'Barlow','DejaVu Sans',sans-serif;font-weight:600;fill:#1d2730}
svg.ov .lm{font-weight:700;fill:#c4470b}
.box{border-radius:2mm;padding:2mm 2.6mm}
.box h4{margin:0 0 1.2mm;font:700 9pt 'BarlowSC','Barlow','DejaVu Sans',sans-serif;letter-spacing:.07em;text-transform:uppercase;color:#5b6873}
.need{background:#f3f5f7}
.need table{width:100%;border-collapse:collapse;font-size:9pt;line-height:1.18}
.need td{padding:.7mm .8mm;border-top:.25mm solid #dde2e6;vertical-align:top}
.need tr:first-child td{border-top:0}
.need td.m{font-weight:700;white-space:nowrap;width:1%}
.need td.q{font-weight:700;text-align:right;white-space:nowrap;width:1%;font-size:10pt}
.do ol{margin:0;padding:0;list-style:none;counter-reset:d}
.do li{position:relative;padding-left:7.2mm;margin:0 0 1.5mm;font-size:10.4pt;line-height:1.27;counter-increment:d}
.do li::before{content:counter(d);position:absolute;left:0;top:.2mm;width:5.2mm;height:5.2mm;border-radius:50%;background:#1d2730;color:#fff;font:700 8.6pt/5.2mm 'Barlow','DejaVu Sans',sans-serif;text-align:center}
.check{border:.4mm solid #2b8a3e;background:#f1f9f3}
.check h4{color:#2b8a3e}
.check ul,.watch ul{margin:0;padding:0;list-style:none}
.check li{position:relative;padding-left:6.4mm;margin:0 0 1.1mm;font-size:9.6pt;line-height:1.24}
.check li::before{content:'';position:absolute;left:0;top:.6mm;width:3.6mm;height:3.6mm;border:.35mm solid #2b8a3e;border-radius:.6mm;background:#fff}
.watch{background:#fff4e6;border-left:1.2mm solid #e8590c}
.watch h4{color:#b4440a}
.watch li{font-size:9.4pt;line-height:1.24;margin:0 0 1mm;padding-left:3mm;position:relative}
.watch li::before{content:'!';position:absolute;left:0;font-weight:800;color:#e8590c}
.tip{font-size:9.2pt;color:#2f3d48;background:#eef5fb;border-left:1.2mm solid #1971c2}
.foot{height:5mm;display:flex;justify-content:space-between;align-items:flex-end;font-size:7.8pt;color:#7b8791;border-top:.25mm solid #e1e6ea;padding-top:1mm;margin-top:2.5mm}
.foot b{color:#5b6873}
/* front pages */
.cover h1{font:700 44pt/1 'BarlowSC','Barlow','DejaVu Sans',sans-serif;margin:0}
.cover .k{font:600 16pt 'BarlowSC','Barlow','DejaVu Sans',sans-serif;color:#e8590c;margin-top:2mm}
.cover .s{font-size:11pt;color:#5b6873;margin-top:2mm;max-width:120mm}
.how{display:grid;grid-template-columns:1fr 1fr;gap:3mm 6mm;margin-top:4mm}
.how div{display:flex;gap:3mm;align-items:flex-start;font-size:10.4pt;line-height:1.25}
.how i{flex:none;width:9mm;height:9mm;border-radius:2mm;display:flex;align-items:center;justify-content:center;font:700 12pt 'BarlowSC','DejaVu Sans',sans-serif;color:#fff;font-style:normal}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:3.5mm}
.card{border:.3mm solid #d3d9de;border-radius:2mm;overflow:hidden;display:flex;flex-direction:column}
.card .cap{padding:1.4mm 2.2mm;font-size:9pt;line-height:1.2;display:flex;gap:2mm;align-items:baseline}
.card .cap b.n{font:700 13pt 'BarlowSC','DejaVu Sans',sans-serif;color:#e8590c}
.card .cap .pp{margin-left:auto;color:#7b8791;white-space:nowrap}
.card figure.pic .frame{border:0;border-radius:0}
.flow{display:flex;gap:1.6mm;align-items:stretch;margin:2mm 0 3.5mm}
.flow div{flex:1;border-radius:1.6mm;background:#eef1f3;padding:1.4mm 1.8mm;font-size:8.4pt;line-height:1.15}
.flow div b{display:block;font:700 10pt 'BarlowSC','DejaVu Sans',sans-serif}
.flow div.mk{background:#e7f1fb}.flow div.st{background:#fff0e6}
table.t{border-collapse:collapse;width:100%;font-size:9.2pt;line-height:1.22}
table.t th{text-align:left;font:700 8.4pt 'BarlowSC','DejaVu Sans',sans-serif;letter-spacing:.05em;text-transform:uppercase;color:#5b6873;border-bottom:.35mm solid #1d2730;padding:1mm}
table.t td{border-bottom:.25mm solid #dde2e6;padding:1.1mm 1mm;vertical-align:top}
table.t td.n{font-weight:700;white-space:nowrap}
.hp{display:inline-block;min-width:7mm;padding:.2mm 1.2mm;border-radius:1mm;background:#c92a2a;color:#fff;font-weight:700;text-align:center}
.cols2{display:grid;grid-template-columns:1fr 1fr;gap:6mm}
.sl{list-style:none;margin:0;padding:0}
.sl li{display:flex;gap:2mm;align-items:baseline;padding:1.1mm 0;border-bottom:.25mm solid #e1e6ea;font-size:10pt}
.sl li b.n{flex:none;width:10mm;font:700 11pt 'BarlowSC','DejaVu Sans',sans-serif;color:#e8590c}
.sl li .pp{margin-left:auto;color:#7b8791}
.sl li.hold b.n{color:#c92a2a}
.big{font:700 64pt/1 'BarlowSC','DejaVu Sans',sans-serif;color:#e8590c}
.sign td{height:9.5mm}
.sign.ph td{height:11mm}
"""


def prog(cur):
    keys = ["start"] + (["stage0"] if HAS0 else []) + ["make"] + [f"stage{i}" for i in range(1, len(PHASES) + 1)] + ["done"]
    lab = {"start": "Start", "make": "Make", "done": "Done"}
    out, seen = [], False
    for k in keys:
        on = k == cur
        cls = "on" + (" mk" if k == "make" else "") if on else ("" if seen or cur is None else "done")
        if on:
            seen = True
        out.append(f'<span class="{cls}">{lab.get(k, k[5:])}</span>')
    if cur is None:
        out = [o.replace('class="done"', 'class=""') for o in out]
    return '<div class="prog">' + "".join(out) + "</div>"


PAGES = []      # (id, html)


def page(pid, cur, inner, foot_l="", foot_c=""):
    PAGES.append([pid, cur, inner, foot_l, foot_c])


def render_pages():
    n = len(PAGES)
    out = []
    for i, (pid, cur, inner, fl, fc) in enumerate(PAGES):
        out.append(f'<div class="pg" id="{pid}"><div class="top"><span>Oven floor · build guide · rev {REV}</span>{prog(cur)}</div>{inner}'
                   f'<div class="foot"><span>{fl}</span><span>{fc}</span><span>page <b>{i + 1}</b> of {n}</span></div></div>')
    return out


# ------------------------------------------------------------------ hold points, short form (the full text is in the manual)
HP_SHORT = {
    1: "Your rack data first: wheel gauge and loads, wheel size, rack mass and push speed, and RDM's side wall line. The punched holes fix the rail lines for good.",
    10: "An engineer signs the design off with your rack data, the slab survey and the bend radius from the first pieces. This is a concept design with rough hand checks only.",
    8: "Order to the spec in the manual: 550 °C gasket, 230 °C threadlocker, M16 × 35 galv bolts, F3c screws with a #5 point, pack plates plus 15 %. Every cut, drilled or welded steel part hot-dip galvanised after.",
    3: "First pieces: one A4 and one A14 side by side, their hole pairs checked against each other (an A5 too). Measure the clear height inside the A4 for the stiffeners, and the bend radius for the engineer.",
    2: "The slab survey from phase 0 (cores, joints and cracks, a level and a pack size at every pack spot) is done and the engineer has accepted it before any pack goes down.",
    5: "Frame square and level before any strip goes down: diagonals equal within 5, cross purlin tops ±2, rail purlin tops ±1.5, every pack bearing, all bracket and leg A bolts tight and paint-marked.",
    4: "RDM confirms the door posts, the door clearance and seals, the front wall and the wall lines before the pans and tracks are cut and the noggins go in.",
    6: "Before the wool: every leg B bolt tight and marked, a 0.3 feeler under every 50 OD washer, every sliding bolt 42 to 65 from its heel, all fixed-crossing screws and rivnuts in.",
    9: "No rack on the rails until your runway is joined and has its end stop, the corner covers and buffers are on and there is a step to the apron. Paint witness marks at the four corners.",
    7: "RDM confirms the oven is rated for 180 °C (their drawing says 30 to 80 °C) and the exhaust bleed rate before the first heat-up.",
}
HP_TITLE = {1: "Your rack data", 2: "Slab survey", 3: "First pieces off the roll-former", 4: "RDM doors and walls",
            5: "Square and level", 6: "Closing up", 7: "Rated for 180\u00a0°C", 8: "Ordering", 9: "First rack", 10: "Engineer"}
HP_ORDER = [1, 8, 3, 10, 4, 2, 5, 6, 9, 7]          # the order you meet them in the build
assert sorted(HP_ORDER) == sorted(HOLDS) == sorted(HP_SHORT) == sorted(HP_TITLE)
# when each one is cleared, as the guide orders the work (the manual's timing without the subject the title already
# names; 2 and 4 move earlier because the guide surveys in phase 0 and cuts the pans and tracks in the shop)
HP_WHEN = {1: "before anything is rolled and punched",
           2: "surveyed in phase 0, accepted before any pack goes down",
           3: "before you roll the rest",
           4: "before the pans and tracks are cut (and before phase 5)",
           5: "before phase 4",
           6: "before phase 6",
           7: "RDM confirms it before the first heat-up",
           8: "when ordering",
           9: "before the roll test in phase 8",
           10: "signs off before you roll the rest and before any rack goes on"}
assert sorted(HP_WHEN) == sorted(HOLDS)


def stop_h(n):
    return STOP_H + 11 * (n - 1)


def stop_html(nums):
    blocks = []
    for k in nums:
        blocks.append(f'<b>HOLD POINT {k} · {html.escape(HP_TITLE[k])}.</b> {para(HP_SHORT[k])}')
    return (f'<div class="stop" style="height:{stop_h(len(nums)) - 3:.0f}mm"><div class="sg">STOP</div><div class="st fit" data-n="stop {",".join(str(k) for k in nums)}">{"<br>".join(blocks)} '
            f'<span style="color:#7b8791">Full text: manual, hold point{"s" if len(nums) > 1 else ""} {" and ".join(str(k) for k in nums)}.</span></div>'
            f'<div class="sn"><span>Cleared by</span><span>Date</span></div></div>')


# ------------------------------------------------------------------ pages
BODY_H, STOP_H, INS_H, CAP_H, LEFT_W = 161.0, 23.0, 37.0, 4.8, 180.0
PICS = {}       # view id -> render result
VIEWS = []


def add_view(v):
    VIEWS.append(v)
    return v["id"]


def pic_box(st, pic, vid, wmm, hmm):
    """Register a picture (3D or diagram) for a box; returns a function that makes its HTML once rendered."""
    cap = pic.get("caption")
    if pic.get("diagram"):
        def mk():
            return (f'<figure class="dgw" style="width:{wmm:.1f}mm"><div class="frame" style="width:{wmm:.1f}mm;height:{hmm:.1f}mm">'
                    f'{diagram(pic["diagram"], wmm - 4.6, hmm - 4.6)}</div>' + (f"<figcaption>{para(cap)}</figcaption>" if cap else "") + "</figure>")
        return mk
    v = view_for(st, pic, vid, wmm, hmm)
    add_view(v)
    return lambda: figure(PICS[vid], pic, wmm, hmm, caption=para(cap) if cap else None)


def step_page(st):
    sid = st["id"]
    shop = st.get("where", "site") == "shop"
    sec = st["sec"]
    body_h = BODY_H - (stop_h(len(st["stop"])) if st.get("stop") else 0)
    ins = st.get("insets") or []
    main = st.get("pic")
    main_cap = bool(main and main.get("caption"))
    main_h = body_h - ((st.get("ins_h", INS_H) + 3 + CAP_H) if ins else 0) - (CAP_H if main_cap else 0)
    wide = st.get("layout") == "wide"
    if wide:                                            # the picture across the page, the boxes in a row below
        main_h = st.get("pic_h", body_h - 54) - (CAP_H if main_cap else 0)
    makers = [pic_box(st, main, f"{sid}-m", 277 if wide else LEFT_W, main_h)] if main else []
    ins_h = st.get("ins_h", INS_H)
    if ins:
        n = len(ins)
        wts = [p.get("w", 1) for p in ins]
        free = LEFT_W - 4 * (n - 1)
        imk = [pic_box(st, p, f"{sid}-i{j}", free * wts[j] / sum(wts), ins_h) for j, p in enumerate(ins)]
    else:
        imk = []

    def inner():
        left = "".join(m() for m in makers)
        if imk:
            left += '<div class="ins">' + "".join(m() for m in imk) + "</div>"
        right = []
        rows = need_rows(st)
        if rows:
            right.append('<div class="box need"><h4>You need</h4><table>' + "".join(
                f'<tr><td class="m">{html.escape(str(m))}</td><td>{para(str(t))}</td><td class="q">{html.escape(str(q))}</td></tr>' for m, t, q in rows) + "</table></div>")
        if st.get("do"):
            right.append('<div class="box do"><h4>Do this</h4><ol>' + "".join(f"<li>{para(x)}</li>" for x in st["do"]) + "</ol></div>")
        if st.get("check"):
            right.append('<div class="box check"><h4>Check before you move on</h4><ul>' + "".join(f"<li>{para(x)}</li>" for x in st["check"]) + "</ul></div>")
        if st.get("watch"):
            right.append('<div class="box watch"><h4>Watch out</h4><ul>' + "".join(f"<li>{para(x)}</li>" for x in st["watch"]) + "</ul></div>")
        if st.get("tip"):
            right.append(f'<div class="box tip"><b>Tip:</b> {para(st["tip"])}</div>')
        where = '<span class="tag shop">In the shop</span>' if shop else '<span class="tag site">On site</span>'
        secname = SEC_NAME.get(sec_key(sec), "")
        sub = f'{where} &nbsp;{"Make the parts" if shop else f"Phase {sec.get("stage")} · {html.escape(secname)}"}' + (f' · {html.escape(st["people"])}' if st.get("people") else "")
        h = (f'<div class="head"><div class="badge{" mk" if shop else ""}">{html.escape(sid)}</div><div class="ttl"><h1>{para(st["title"])}</h1>'
             f'<div class="sub">{sub}</div></div></div>')
        if st.get("stop"):
            h += stop_html(st["stop"])
        if wide:
            cols = [[x for x in right if 'class="box need"' in x] + [x for x in right if 'class="box tip"' in x],
                    [x for x in right if 'class="box do"' in x],
                    [x for x in right if 'class="box check"' in x or 'class="box watch"' in x]]
            h += (f'<div class="wide">{left}<div class="row3 fit" data-n="{html.escape(sid)}">'
                  + "".join(f'<div class="col">{"".join(c)}</div>' for c in cols) + "</div></div>")
            return h
        h += f'<div class="body"><div class="left">{left}</div><div class="right fit" data-n="{html.escape(sid)}">{"".join(right)}</div></div>'
        return h
    ref = st.get("ref") or {}
    fc = " · ".join(x for x in [f"More detail: manual, {ref['manual']}" if ref.get("manual") else "",
                                f"plan sheet{'s' if len(ref['sheets']) > 1 else ''} {', '.join(ref['sheets'])}" if ref.get("sheets") else ""] if x)
    fl = "Make the parts" if sec["section"] == "make" else phase_foot(sec.get("stage"))
    return (f"step-{sid}", sec_key(sec), inner, fl, fc)


# ------------------------------------------------------------------ phase openers, front pages, sign-off
PAGENO = {}     # page id -> page number, filled when the pages are laid out


def phase_steps(n):
    return [s for s in STEPS if s["sec"]["section"] == "stage" and s["sec"]["stage"] == n]


def phase_state(n):
    """(everything built by the end of phase n, what phase n adds)."""
    ss = phase_steps(n)
    if not ss:
        return None, None
    adds = [e for s in ss if s.get("where", "site") == "site" for e in s.get("adds", [])]
    return ss[-1]["after"], adds


def state_box(vid, show, newT, wmm, hmm, pic=None, cap=None):
    pic = dict(pic or {})
    pic.setdefault("new", newT)
    v = view_for(dict(after=show, adds=newT, where="site"), pic, vid, wmm, hmm)
    add_view(v)
    return lambda: figure(PICS[vid], pic, wmm, hmm, caption=cap)


def need_total(entries):
    got = collections.OrderedDict()
    for p in match(entries):
        T_ = TY[_tkey(p)]
        if T_["mk"]:
            got.setdefault((T_["mk"], T_["n"]), 0)
            got[(T_["mk"], T_["n"])] += 1
    return [[m, n, q] for (m, n), q in got.items()]


def head_plain(title, sub="", badge=None, mk=False):
    b = f'<div class="badge{" mk" if mk else ""}">{badge}</div>' if badge else ""
    return f'<div class="head">{b}<div class="ttl"><h1>{title}</h1><div class="sub">{sub}</div></div></div>'


def covered(mark, have):
    """True when a model mark is a range (S3–S8) and the step already lists pieces inside it (S3, S5a ...)."""
    if any(re.fullmatch(re.escape(str(mark)) + r"[a-z]", x) for x in have):
        return True
    m = re.fullmatch(r"([A-Z]+)(\d+)[\u2013-]\1?(\d+)", str(mark))
    if not m:
        return False
    pre, a, b = m.group(1), int(m.group(2)), int(m.group(3))
    return any((h := re.fullmatch(rf"{pre}(\d+)[a-z]?", x)) and a <= int(h.group(1)) <= b for x in have)


def crew(ss):
    """'2 to 4 people' from the steps' people notes; anything that isn't a head count (RDM) is kept as it is."""
    nums, other = [], []
    for s_ in ss:
        v = s_.get("people")
        if not v:
            continue
        m = re.match(r"(\d+) (?:people|person)\b", v)
        if m:
            nums.append(int(m.group(1)))
        elif v not in other:
            other.append(v)
    out = []
    if nums:
        a, b = min(nums), max(nums)
        out.append(f"{a} {'person' if b == 1 else 'people'}" if a == b else f"{a} to {b} people")
    return ", ".join(out + other)


def phase_parts(ss):
    """The parts a phase puts in, as its steps' 'You need' lists give them (so a phase's wool is 69 slabs, not the
    model's cut pieces); a part a step adds but leaves off its list comes from the model."""
    rows = collections.OrderedDict()
    for st in ss:
        if st.get("where", "site") != "site" or not st.get("adds"):     # a step that puts nothing in (measuring, cutting) lists no parts here
            continue
        model = need_total(st["adds"])
        if st.get("need") is not None:
            src = [list(r) for r in st["need"]]
            have = {str(r[0]) for r in src}
            have |= {m for r in src for m in re.findall(r"\bA\d+[a-z]?\b", str(r[1]))}     # welded on: plate A8a, runner A13a, rail A9a
            src += [r for r in model if r[0] not in have and not covered(r[0], have)]
        else:
            src = model
        for m, t, q in src + [list(r) for r in st.get("need_extra", [])]:
            m = str(m)
            if m not in PART_MARKS:
                continue
            rows.setdefault(m, [t, []])[1].append(q)
    out = []
    for m, (t, qs) in rows.items():
        q = sum(qs) if all(isinstance(x, int) for x in qs) else " + ".join(str(x) for x in qs)
        out.append([m, str(t), q])
    return out


def phase0_opener():
    ss = phase_steps(0)
    intro = ss[0]["sec"].get("intro") or []

    def inner():
        lis = "".join(f'<li><b class="n">{html.escape(s["id"])}</b><span>{para(s["title"])}</span>'
                      f'<span class="pp">page {PAGENO.get("step-" + s["id"], "?")}</span></li>' for s in ss)
        why = "".join(f"<li>{para(t)}</li>" for t in intro)
        return (head_plain(html.escape(SEC_NAME["stage0"]), f"Phase 0 · on site, before you order anything · {len(ss)} steps", badge="0")
                + '<div style="display:flex;flex-direction:column;gap:4mm;margin-top:3mm;flex:1;min-height:0">'
                + f'<div style="display:flex;gap:6mm"><div class="box" style="width:150mm"><h4>The steps</h4><ul class="sl">{lis}</ul></div>'
                + (f'<div class="box need fit" data-n="open0" style="flex:1"><h4>Why this comes first</h4><ul class="why">{why}</ul></div>' if why else "")
                + '</div>'
                + f'<div class="dgw" style="width:277mm"><div class="frame" style="width:277mm;height:104mm">{setout_svg(272, 99)}</div>'
                + '<figcaption>What you chalk in step 0.1: the set-out lines, named as every step names them.</figcaption></div>'
                + "</div>")
    page("open-stage0", "stage0", inner, phase_foot(0), "More detail: manual, slab survey and hold points 2 and 10")


def phase_opener(n):
    if n == 0:
        return phase0_opener()
    show, adds = phase_state(n)
    if show is None:
        return
    ss = phase_steps(n)
    holds = [k for s in ss for k in s.get("stop", [])]
    mk = state_box(f"open{n}", show, adds, 182, 150, pic=dict(cam=dict(fit=adds, az=215, el=32, pad=1.04)))
    rows = phase_parts(ss)
    people = crew(ss)

    def inner():
        lis = "".join(f'<li class="{"hold" if s.get("stop") else ""}"><b class="n">{html.escape(s["id"])}</b><span>{para(s["title"])}'
                      + ("".join(f' <span class="hp">HP {k}</span>' for k in s.get("stop", []))) + f'</span><span class="pp">page {PAGENO.get("step-" + s["id"], "?")}</span></li>' for s in ss)
        tab = "".join(f'<span class="pc"><b>{html.escape(m)}</b> {html.escape(str(q))}</span>' for m, t, q in rows)
        hp = "".join(f'<div class="hpb"><span class="hp">HP {k}</span> <b>{html.escape(HP_TITLE[k])}</b> · {para(HP_SHORT[k])}</div>' for k in holds)
        return (head_plain(f"{html.escape(PHASES[n - 1])}", f"Phase {n} of {len(PHASES)} · {len(ss)} steps" + (f" · {html.escape(people)}" if people else ""), badge=str(n))
                + f'<div class="body"><div class="left">{mk()}<div class="cap2">Orange: what this phase puts in. Grey: done before it.</div></div>'
                + f'<div class="right fit" data-n="open{n}"><div class="box"><h4>The steps</h4><ul class="sl">{lis}</ul></div>'
                + (f'<div class="box stopx"><h4>Hold points in this phase</h4>{hp}</div>' if hp else "")
                + (f'<div class="box need"><h4>Parts that go in: mark and how many</h4><div class="pcs">{tab}</div>'
                    '<div class="small">Names and sizes: each step’s You need list, and the cutting list.</div></div>' if tab else "")
                + "</div></div>")
    page(f"open-stage{n}", f"stage{n}", inner, phase_foot(n), f"More detail: manual, phase {n}")


def make_opener():
    ss = [s for s in STEPS if s["sec"]["section"] == "make"]
    if not ss:
        return
    holds = [k for s in ss for k in s.get("stop", [])]

    def inner():
        lis = "".join(f'<li class="{"hold" if s.get("stop") else ""}"><b class="n" style="color:#1971c2">{html.escape(s["id"])}</b><span>{para(s["title"])}'
                      + ("".join(f' <span class="hp">HP {k}</span>' for k in s.get("stop", []))) + f'</span><span class="pp">page {PAGENO.get("step-" + s["id"], "?")}</span></li>' for s in ss)
        hp = "".join(f'<div class="hpb"><span class="hp">HP {k}</span> <b>{html.escape(HP_TITLE[k])}</b> · {para(HP_SHORT[k])}</div>' for k in holds)
        return (head_plain("Make the parts", f"In the shop, before anything goes to site · {len(ss)} steps", badge="M", mk=True)
                + f'<div class="body"><div class="left" style="width:150mm"><div class="box"><h4>The steps</h4><ul class="sl">{lis}</ul></div></div>'
                + f'<div class="right fit" data-n="open-make">' + (f'<div class="box stopx"><h4>Hold points before and during the shop work</h4>{hp}</div>' if hp else "")
                + "</div></div>")
    page("open-make", "make", inner, "Make the parts", "More detail: manual, what to order and each phase's Shop steps; plan sheets")


def cover_page():
    final = STEPS[-1]["after"]
    hero = state_box("hero", final, [], 172, 128, pic=dict(cam=dict(fit=["cp", "bep", "ep", "lp", "wp", "pan", "vr"], az=212, el=30, pad=1.03), hide=["panel", "outer"], fade=0))
    keys = [("#e8590c", "NEW", "Orange in a picture: the parts you fit in that step. Grey: already done."),
            ("#1971c2", "FIX", "Blue in a picture: the part the new one fixes to, where that needs showing."),
            ("#e8590c", "1.3", "An orange step number is a site step. A blue one (M2) is a shop step: making parts."),
            ("#c92a2a", "STOP", "A red STOP box is a hold point. Don't go past it until it is cleared and signed."),
            ("#2b8a3e", "✓", "The green box is what to check before you move on. Tick each one."),
            ("#1d2730", "A4", "Part marks (A4, F1, S3...) are on the cutting list and the plan sheets."),
            ("#5b6873", "mm", "All sizes in mm. Heights are from the underside of the cross purlins.")]

    def inner():
        k = "".join(f'<div><i style="background:{c};{"font-size:9pt;" if len(b) > 2 else ""}">{b}</i><span>{t}</span></div>' for c, b, t in keys)
        return ('<div class="cover" style="display:flex;gap:7mm;margin-top:4mm;flex:1;min-height:0">'
                f'<div style="width:96mm;display:flex;flex-direction:column"><h1>Oven floor<br>build guide</h1>'
                f'<div class="k">Step by step, a picture for every step</div><div class="s">{para(PLANS["cover"])}</div>'
                f'<div class="how1">{k}</div>'
                f'<div class="warnb"><b>Concept design.</b> An engineer signs it off (hold point 10) before you roll the purlins (only the first pieces come sooner) and before any rack goes on. '
                f'The construction manual and the plan sheets are the full reference; this guide is the build order.</div></div>'
                f'<div style="flex:1;display:flex;flex-direction:column;gap:2mm">{hero()}'
                f'<div class="cap2">The finished floor without the oven walls. Rev {REV}, {DATE}.</div></div></div>')
    page("cover", None, inner, f"Rev {REV} · {DATE}", "")


def overview_page():
    cards = []
    for n in range(1, len(PHASES) + 1):
        show, adds = phase_state(n)
        if show is None:
            continue
        cards.append((n, state_box(f"card{n}", show, adds, 89.5, 38, pic=dict(cam=dict(fit=["cp", "bep"] if n == 1 else adds, az=215, el=34, pad=1.05)))))
    hp_at = collections.defaultdict(list)
    for s in STEPS:
        for k in s.get("stop", []):
            hp_at[sec_key(s["sec"])].append(k)

    def inner():
        fl = [f'<div class="st"><b>0</b>{html.escape(SEC_NAME["stage0"])}{"".join(f" <span class=hp>HP {k}</span>" for k in hp_at["stage0"])}</div>'] if HAS0 else []
        fl += [f'<div class="mk"><b>Make</b>the parts in the shop{"".join(f" <span class=hp>HP {k}</span>" for k in hp_at["make"])}</div>']
        fl += [f'<div class="st"><b>{n}</b>{html.escape(PHASES[n - 1])}{"".join(f" <span class=hp>HP {k}</span>" for k in hp_at[f"stage{n}"])}</div>' for n in range(1, len(PHASES) + 1)]
        cs = "".join(f'<div class="card">{mk()}<div class="cap"><b class="n">{n}</b><span>{html.escape(PHASES[n - 1])}</span>'
                     f'<span class="pp">page {PAGENO.get(f"open-stage{n}", "?")}</span></div></div>' for n, mk in cards)
        return (head_plain("The whole build at a glance", ("Mark out and survey the slab, make" if HAS0 else "Make") + " the parts, then nine phases on site. Each picture: the floor at the end of that phase, its new parts orange.")
                + f'<div class="flow">{"".join(fl)}</div><div class="cards">{cs}</div>')
    page("overview", "start", inner, "Overview", "")


def names_page():
    def inner():
        key = [("C1 to C21", "Cross purlins: the bottom layer, across the floor, on packs. C1 at the front."),
               ("L1 to L8", "Top purlins: along the floor, straight on the cross purlins. L3 to L6 carry the rails."),
               ("B1, B2", "Base edge purlins: down the two outer edges, under the edge purlins L1 and L8."),
               ("x, y, height", "x along the floor from the door line, y across from the centreline, height up from the underside of the cross purlins.")]
        k = "".join(f'<div class="kb"><b>{html.escape(a)}</b><span>{html.escape(b)}</span></div>' for a, b in key)
        return (head_plain("Names and set-out lines", ("Chalk these on the slab in step 0.1, before the survey." if HAS0 else "Chalk these on the slab before the first pack goes down.") + " Every step uses these names.")
                + f'<div class="dgw" style="width:277mm;margin-top:2mm"><div class="frame" style="width:277mm;height:128mm">{setout_svg(272, 123)}</div></div>'
                + f'<div class="kbs">{k}</div>')
    page("names", "start", inner, "Names and set-out", "Plan sheets: frame plan")


def layers_page():
    final = [T["key"] for T in DB.types if T["ph"] >= 1]          # the finished floor, whatever the steps have reached
    X = 2201                                                   # just behind the cut face
    lab = [dict(text="A1 cross purlin", at=[2332, -1560, 110]), dict(text="A14 base edge purlin", at=[X, -2106, 110]),
           dict(text="S1 strip", at=[X, -1575, 220.6]), dict(text="N1 rockwool, 2 layers", at=[X, -1575, 330]),
           dict(text="A5 wall purlin L2", at=[X, -1949, 330]), dict(text="A4 rail purlin L3", at=[X, -1201, 330]),
           dict(text="S3 floor pan", at=[3300, -1480, 443]), dict(text="A9 V rail on A8 base plate", at=[2600, -1200, 496])]
    sec = state_box("layers", final, [], 182, 146,
                    pic=dict(cam=dict(box=[2200, -2300, -10, 2300, -950, 800], az=197, el=10, pad=1.03),
                             cut=dict(cx=2200, cy=-950), hide=["outer", "panel"], fade=0, labels=lab, lab_near=True))

    def inner():
        rows = "".join(f'<tr><td class="n" style="text-align:right;width:20mm">{html.escape(h)}</td><td>{para(w)}</td></tr>' for w, h in reversed(PLANS["levels"]))
        return (head_plain("The layers, bottom to top", "A slice through the finished floor, and the height of every layer")
                + f'<div class="body" style="margin-top:2mm"><div class="left" style="width:182mm">{sec()}'
                + '<div class="cap2">Cut across the floor 2.2 m in from the door, looking in, B1 side. Drawn to scale, so the strips (1.2) and pans (3) are thin lines. '
                  'The wall panels are left off: the next page shows them.</div></div>'
                + f'<div class="right fit" data-n="layers"><table class="t"><tr><th style="text-align:right">Height</th><th>What is there</th></tr>{rows}</table></div></div>')
    page("layers", "start", inner, "The layers", "Plan sheet 06: section A-A")


def section_page():
    def dg(key, wmm, hmm, cap):
        return (f'<figure class="dgw" style="width:{wmm}mm"><div class="frame" style="width:{wmm}mm;height:{hmm}mm">{plan_dwg(key)}</div>'
                f'<figcaption>{para(cap)}</figcaption></figure>')

    def inner():
        return (head_plain("The same layers, drawn", "Cut across the whole floor, then the wall base and a V rail close up. From the plan set.")
                + '<div style="display:flex;flex-direction:column;gap:2.5mm;margin-top:2mm">'
                + dg("section", 277, 60, "Section A-A across the floor at x = 6 062, looking toward the door (plan sheet 06, 1:20 there). "
                     "The heights on the right are the same as on the layers page.")
                + '<div style="display:flex;gap:6mm">'
                + dg("wall", 168, 84, "Detail 1: the wall base and the platform edge (plan sheet 06, 1:5 there).")
                + '<div class="box" style="flex:1"><h4>How to read these drawings</h4><ul>'
                + "".join(f"<li>{para(t)}</li>" for t in (
                    "A section is the floor sawn through and looked at end on. Section A-A is cut 6 m in from the door, looking back toward it.",
                    "Parts the cut goes through have a <b>heavy outline</b>. Parts beyond the cut are drawn thin.",
                    "<b>Dashed</b>: the RDM wall panels and the outer insulation. They go on at the end, in phase 9.",
                    "Heights are above the <b>datum</b>: the underside of the cross purlins, on top of the packs.",
                    "Here the drawings are shrunk to fit the page. Read the numbers; don't measure off the paper."))
                + "</ul></div></div></div>")
    page("section", "start", inner, "The layers, drawn", "Plan sheet 06")


def before_page():
    first = {}
    for s in STEPS:
        for k in s.get("stop", []):
            first.setdefault(k, s["id"])

    def inner():
        hl = "".join(f'<li class="hold"><b class="n"><span class="hp">{k}</span></b><span><b>{html.escape(HP_TITLE[k])}</b> · {html.escape(HP_WHEN[k])}</span>'
                     f'<span class="pp">{("step " + first[k] + ", page " + str(PAGENO.get("step-" + first[k], "?"))) if k in first else ""}</span></li>' for k in HP_ORDER)
        tl = "".join(f'<tr><td>{para(a)}</td><td>{para(b)}</td></tr>' for a, b in PLANS["tools"])
        tol = [f"Cross purlin tops level within ±{LEVEL_TOL:g} over the whole floor", f"Rail purlin tops within ±{RAIL_LEVEL_TOL:g}",
               f"Diagonals equal within {SQUARE_TOL:g}", f"Packs {PACK_MIN} to {PACK_MAX} thick, at most {PACK_MAX_PLATES} plates"]
        rules = "".join(f'<li><b>Phase {n}:</b> {para(t)}</li>' for n, t in PLANS["rules"])
        return (head_plain("Before you start", "The hold points, the tools and the numbers to work to")
                + '<div class="cols3">'
                + f'<div class="box"><h4>The hold points, in the order you meet them</h4><ul class="sl">{hl}</ul><div class="small">Full text of each: the construction manual, hold points.</div></div>'
                + f'<div class="box need"><h4>Tools beyond the usual kit</h4><table>{tl}</table></div>'
                + f'<div><div class="box check"><h4>Numbers to work to</h4><ul>{"".join(f"<li>{para(t)}</li>" for t in tol)}</ul></div>'
                + f'<div class="box watch" style="margin-top:3mm"><h4>Site rules</h4><ul>{rules}</ul></div></div>'
                + "</div>")
    page("before", "start", inner, "Before you start", "")


def signoff_page():
    def inner():
        rows = "".join(f'<tr><td class="n"><span class="hp">{k}</span></td><td><b>{html.escape(HP_TITLE[k])}</b><br><span class="small">{html.escape(HP_WHEN[k])}</span></td>'
                       f'<td></td><td></td><td></td></tr>' for k in HP_ORDER)
        return (head_plain("Sign-off sheet: hold points", "Every hold point cleared before the work goes past it. Keep this page with the job.")
                + '<div style="flex:1;min-height:0">'
                + f'<table class="t sign"><tr><th style="width:10mm">HP</th><th style="width:90mm">What</th><th>Cleared by</th><th style="width:30mm">Date</th><th>Notes</th></tr>{rows}</table>'
                + '</div>')

    def inner2():
        names = ([("0", SEC_NAME["stage0"])] if HAS0 else []) + [("M", "Make the parts")] \
            + [(str(n), SEC_NAME["stage" + str(n)]) for n in range(1, len(PHASES) + 1)]
        rows = "".join(f'<tr><td class="n"><b>{k}</b></td><td><b>{html.escape(t)}</b></td><td></td><td></td><td></td></tr>' for k, t in names)
        return (head_plain("Sign-off sheet: phases", "Each phase checked before the next one starts. Write the levels you measure in the last column. Keep this page with the job.")
                + '<div style="flex:1;min-height:0">'
                + f'<table class="t sign ph"><tr><th style="width:14mm">Phase</th><th style="width:90mm">Work</th><th>Checked by</th><th style="width:30mm">Date</th>'
                  f'<th style="width:70mm">Notes, levels</th></tr>{rows}</table>'
                + '</div>')
    page("signoff", "done", inner, "Sign-off", "")
    page("signoff2", "done", inner2, "Sign-off", "")


CSS += """
.cap2{font-size:8.4pt;color:#5b6873;margin-top:1mm}
.wide{flex:1;display:flex;flex-direction:column;gap:3mm;margin-top:3mm;min-height:0}
.row3{flex:1;display:grid;grid-template-columns:.9fr 1.25fr 1fr;gap:5mm;min-height:0;overflow:hidden}
.row3 .col{display:flex;flex-direction:column;gap:2.6mm;min-height:0}
svg.ov .lx{font-family:'Barlow','DejaVu Sans',sans-serif;font-weight:700;paint-order:stroke;stroke:#fff;stroke-width:3.2px;stroke-linejoin:round}
.hpb{font-size:9pt;line-height:1.22;margin:0 0 1.4mm}
.stopx{background:#fff1f1;border:.4mm solid #c92a2a}
.stopx h4{color:#a51d1d}
.how1{display:flex;flex-direction:column;gap:2.2mm;margin-top:5mm}
.how1 div{display:flex;gap:3mm;align-items:center;font-size:9.6pt;line-height:1.2}
.how1 i{flex:none;width:11mm;height:8mm;border-radius:1.6mm;display:flex;align-items:center;justify-content:center;font:700 11pt 'BarlowSC','DejaVu Sans',sans-serif;color:#fff;font-style:normal}
.warnb{margin-top:auto;font-size:9pt;line-height:1.25;background:#fff4e6;border-left:1.2mm solid #e8590c;padding:2mm 2.6mm;border-radius:1mm}
.kbs{display:grid;grid-template-columns:repeat(4,1fr);gap:4mm;margin-top:4mm}
.kb{border-top:.6mm solid #1d2730;padding-top:1.4mm;font-size:9.4pt;line-height:1.22}
.kb b{display:block;font:700 12pt 'BarlowSC','DejaVu Sans',sans-serif;margin-bottom:.6mm}
.cols3{display:grid;grid-template-columns:1.15fr 1fr .95fr;gap:5mm;margin-top:3mm;flex:1;min-height:0}
.small{font-size:8.2pt;color:#5b6873;margin-top:1.4mm}
.sl li span:nth-child(2){flex:1}
.flow .hp{font-size:7pt;padding:0 .8mm;margin-top:.6mm}
ul.why{margin:0;padding-left:4.5mm;font-size:10pt;line-height:1.3}
.pcs{display:flex;flex-wrap:wrap;gap:1.2mm 1.4mm}
.pc{display:inline-block;background:#fff;border:.25mm solid #d3d9de;border-radius:1mm;padding:.3mm 1.4mm;font-size:9pt;white-space:nowrap}
.pc b{color:#1d2730}
ul.why li{margin:0 0 1.4mm}
"""


# ------------------------------------------------------------------ checks
def checks(full):
    probs, warns = [], []
    never, twice = coverage()
    if twice:
        probs.append("parts added twice: " + ", ".join(f"{k} ×{n}" for k, n in twice.items()))
    if full and never:
        warns.append("parts no step adds: " + ", ".join(f"{k} ({TY[k]['mk'] or '-'}) ×{n}" for k, n in never.items()))
    marks = PART_MARKS
    for s in STEPS:
        for r in (s.get("need") or []) + (s.get("need_extra") or []):
            m = str(r[0])
            if m and m not in marks and not m.startswith(("—", "-")) and m[0].isupper() and re.match(r"^[A-Z]\d", m):
                probs.append(f"step {s['id']}: mark '{m}' is not a part mark")
        if s.get("where", "site") == "shop" and s.get("adds"):
            probs.append(f"step {s['id']}: a shop step can't add parts to the build")
    if full:
        seen = [k for s in STEPS for k in s.get("stop", [])]
        for k in HOLDS:
            if seen.count(k) != 1:
                probs.append(f"hold point {k} is in {seen.count(k)} steps (should be 1)")
        want = {2: "stage1", 5: "stage4", 4: "make", 6: "stage6", 9: "stage8", 7: "stage9", 1: "make", 10: "make", 8: "make", 3: "make"}
        for s in STEPS:
            for k in s.get("stop", []):
                if want.get(k) != sec_key(s["sec"]):
                    probs.append(f"hold point {k} is in step {s['id']} ({sec_key(s['sec'])}), expected {want.get(k)}")
    # numbers in the text that are nowhere in the manual, the plan data or the parts list
    corpus = ""
    for f in ("manual.html", "plans.json", "oven-floor-cutting-list.csv", "parts.js"):
        fp = os.path.join(here, f)
        if os.path.exists(fp):
            corpus += re.sub(r"<[^>]+>", " ", open(fp, encoding="utf-8").read())
    norm = lambda t: t.replace(" ", "").replace(" ", "").replace(" ", "").replace(" ", "").replace("−", "-")
    have = set(re.findall(r"\d+(?:\.\d+)?", norm(corpus)))
    for s in STEPS:
        txt = " ".join(str(x) for k in ("title", "do", "check", "watch", "tip") for x in ([s.get(k)] if isinstance(s.get(k), str) else (s.get(k) or [])))
        for p in (s.get("pic") or {}, *(s.get("insets") or [])):
            txt += " " + str(p.get("caption") or "") + " " + " ".join(str(L.get("text", "")) for L in p.get("labels") or [])
        # a number: thousands with a space ("12 000") or plain ("39.6"); digits straight after a letter are a mark (S1, F3c, C21)
        nums = re.findall(r"(?<![A-Za-z\d.])(\d{1,3}(?:[ \u2009\u202f\u00a0]\d{3})+(?:\.\d+)?(?!\d)|\d+(?:\.\d+)?)", txt)
        odd = sorted({norm(n).rstrip(".") for n in nums if norm(n).rstrip(".") not in have and float(norm(n).rstrip(".") or 0) > 12})
        if odd:
            warns.append(f"step {s['id']}: numbers not found in the manual/plans/parts: {', '.join(odd)}")
    return probs, warns


# ------------------------------------------------------------------ build
def main():
    global STEPS
    full = not ONLY
    if ONLY:
        STEPS = [s for s in STEPS if re.search(ONLY, s["id"])]
        if not STEPS:
            raise SystemExit(f"no step id matches {ONLY}")
    if full:
        cover_page()
        overview_page()
        names_page()
        layers_page()
        section_page()
        before_page()
    cur = None
    for s in STEPS:
        k = sec_key(s["sec"])
        if full and k != cur:
            if k == "make":
                make_opener()
            elif k.startswith("stage"):
                phase_opener(s["sec"]["stage"])
            cur = k
        page(*step_page(s))
    if full:
        signoff_page()
    print(f"{len(PAGES)} pages, {len(VIEWS)} pictures")
    PICS.update(render_all(VIEWS))
    for i, pg in enumerate(PAGES):
        PAGENO[pg[0]] = i + 1
    for pg in PAGES:
        if callable(pg[2]):
            pg[2] = pg[2]()
    body = "\n".join(render_pages())
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Oven floor build guide, rev {REV}</title>'
           f"<style>{font_face()}\n{CSS}\n{DVARS}\n{DSTYLE}</style></head><body>{body}</body></html>")
    name = "oven-floor-build-guide" if full else "guide-preview"
    os.makedirs(OUT, exist_ok=True)
    hp = os.path.join(OUT if not full else os.environ.get("GUIDE_HTML_DIR", CACHE), name + ".html")
    open(hp, "w", encoding="utf-8").write(doc)
    print("html:", hp, f"{len(doc) / 1e6:.1f} MB")
    probs, warns = checks(full)
    for w in warns:
        print("  warn:", w)
    for p in probs:
        print("  PROBLEM:", p)
    if not NOPDF:
        pdf = os.path.join(OUT, name + ".pdf")
        cmd = ["node", os.path.join(TOOLS, "gpdf.js"), hp, pdf]
        if full:
            cmd += ["--parts", os.path.join(OUT, "oven-floor-build-guide-parts")]
        r = subprocess.run(cmd, capture_output=True, text=True)
        print("pdf:", r.stdout.strip()[:3000], r.stderr.strip()[:800])
        if r.returncode:
            probs.append("PDF: pages overflow or printing failed (see above)")
    if probs:
        raise SystemExit(f"{len(probs)} problem(s)")


def show_parts(q):
    """--parts KEY[:regex]: the part labels a spec entry picks out (for writing 'adds' and label regexes)."""
    if q is True or q == "types":
        for T_ in DB.types:
            print(f"{T_['key']:7} {T_['mk'] or '-':6} phase {T_['ph']}  {len(PARTS_BY[T_['key']]):4}  {T_['n']}")
        return
    got = match([q])
    print(f"{len(got)} parts")
    for p in got[:400]:
        print("  ", p.get("l"))


def show_coverage():
    never, twice = coverage()
    print("phase  type    mark   added/total")
    for T_ in DB.types:
        k = T_["key"]
        if T_["ph"] == 0:
            continue
        tot = len(PARTS_BY[k])
        n_ok = sum(1 for p in PARTS_BY[k] if ADDED[id(p)] == 1)
        flag = "" if n_ok == tot and not twice[k] else ("  <- " + (f"{never[k]} never" if never[k] else "") + (f" {twice[k]} twice" if twice[k] else ""))
        print(f"{T_['ph']:5}  {k:7} {T_['mk'] or '-':6} {n_ok:4}/{tot:<4}{flag}")


if __name__ == "__main__":
    if PARTS_Q:
        show_parts(PARTS_Q)
    elif COVER:
        show_coverage()
    else:
        main()
