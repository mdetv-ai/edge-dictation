"""Build g3d.html, the build guide's renderer page: parts.js from the repo + g3d.js, on a white background.
usage: python3 mkg3d.py OUTDIR"""
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(os.path.dirname(here))
out = sys.argv[1] if len(sys.argv) > 1 else here
parts = open(os.path.join(R, "parts.js")).read()
js = open(os.path.join(here, "g3d.js")).read()
root = """:root{--paper:#ffffff;--card:#ffffff;--bg:#ffffff;--ink:#1c2731;--muted:#566571;--rule:#cdd5da;
--steel:#7b8894;--steel2:#bcc5cc;--galv:#d9dfe3;--wool:#e6cb78;--woolline:#a3812a;--pad:#9a6440;--board:#efe9dc;
--accent:#c4361b;--dim:#646d75;--slab:#e4e4df;--new:#e8590c;--new2:#1971c2}"""
html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{root}
html,body{{margin:0;background:#fff}}canvas{{display:block}}</style></head><body><canvas id="c" width="1600" height="1000"></canvas>
<script src="https://cdn.jsdelivr.net/npm/three@0.147.0/build/three.min.js"></script>
<script>{parts}</script><script>{js}</script></body></html>"""
os.makedirs(out, exist_ok=True)
open(os.path.join(out, "g3d.html"), "w").write(html)
