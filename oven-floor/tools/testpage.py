import sys
css=open('viewer2.css').read(); sec=open('sec3d2.html').read(); js=open('viewer2.js').read()
parts=open('/home/user/edge-dictation/oven-floor/parts.js').read()
live=open('live.html').read()
root=live[live.index(':root{'):live.index('*{box-sizing')]
html=f'''<!doctype html><html><head><meta charset="utf-8"><style>{root}
body{{background:var(--paper);color:var(--ink);font-family:system-ui;margin:0;padding:16px}}.label{{font-size:12px}}.note{{font-size:14px}}h2{{margin:0 0 10px}}.ref{{font-size:12px}}
{css}</style></head><body>{sec}
<script src="https://cdn.jsdelivr.net/npm/three@0.147.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/controls/OrbitControls.js"></script>
<script>{parts}</script><script>{js}</script></body></html>'''
open('test3d.html','w').write(html)
