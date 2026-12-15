#!/bin/sh
# Rebuild everything from geom.py / parts.py: model data, drawings, plan PDF, renders, manual PDF and the web page.
# usage: sh tools/build_all.sh [--renders]    (run from anywhere; renders = stage + connection images, slow)
set -e
S=/tmp/claude-0/s/075776515789/scratchpad
R=/home/user/edge-dictation/oven-floor
cd $R
python3 plans.py .                       # plans.json, parts.js, cutting-list CSV, clash check
python3 make_pdf.py                      # plan-set.html (13 sheets)
node tools/printpdf.js plan-set.html oven-floor-plans.pdf    # -> the plan PDF, made easy for printers
sh $S/sync.sh                            # viewer sources scratchpad -> repo
(cd $S && python3 testpage.py)           # test3d.html for the renderers
if [ "$1" = "--renders" ]; then
  (cd $S && node shot4.js stages_h.json stageH && node shotc.js connH)
fi
python3 make_manual.py $S/stageH         # manual.html
node tools/printpdf.js manual.html oven-floor-construction-manual.pdf   # -> the manual PDF
python3 tools/pagebuild.py               # oven-floor-platform.html
(cd $S && node shotpage3.js)             # browser check of the page
