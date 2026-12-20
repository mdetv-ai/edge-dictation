"""DWG copies of the bracket DXFs (brackets-dxf/*.dxf -> *.dwg, AutoCAD 2000).

Needs LibreDWG's dwgwrite (GNU, open source): python3 tools/make_dwg.py [path/to/dwgwrite]
LibreDWG drops DIMENSION objects, so each copy has its dimensions broken into
plain lines, arrows and text first. The DXFs stay the master files.
"""
import glob, math, os, subprocess, sys, tempfile
import ezdxf
from ezdxf.enums import TextEntityAlignment

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(R, "brackets-dxf")
W = sys.argv[1] if len(sys.argv) > 1 else "dwgwrite"

def prep(src, dst):
    d = ezdxf.readfile(src); m = d.modelspace()
    for dim in list(m.query("DIMENSION")): dim.explode()
    for e in list(m.query("MTEXT")):
        t = m.add_text(e.plain_text(), dxfattribs={"layer": e.dxf.layer, "height": e.dxf.char_height,
            "rotation": e.dxf.get("rotation", 0), "color": e.dxf.get("color", 256), "style": e.dxf.get("style", "Standard")})
        t.set_placement(e.dxf.insert, align=TextEntityAlignment.MIDDLE_CENTER); m.delete_entity(e)
    for blk in list(d.blocks):
        if blk.name.startswith("*D"): d.blocks.delete_block(blk.name, safe=False); continue
        for e in blk.query("MTEXT"):
            if e.dxf.hasattr("rotation"):
                r = math.radians(e.dxf.rotation); e.dxf.discard("rotation"); e.dxf.text_direction = (math.cos(r), math.sin(r), 0)
    d.dxfversion = "AC1015"; d.saveas(dst)

with tempfile.TemporaryDirectory() as tmp:
    for f in sorted(glob.glob(os.path.join(D, "*.dxf"))):
        p = os.path.join(tmp, os.path.basename(f)); prep(f, p)
        out = f[:-4] + ".dwg"; part = out + ".tmp"
        subprocess.run([W, "-y", "-o", part, p], check=True, capture_output=True)
        os.replace(part, out); print(os.path.basename(out), os.path.getsize(out))
