#!/bin/sh
# Rebuild everything from geom.py / parts.py: model data, drawings, plan PDF, renders, manual PDF and the web page.
# usage: sh tools/build_all.sh [--renders]    (run from anywhere; renders = stage + connection images, slow)
set -e
S=/tmp/claude-0/s/075776515789/scratchpad
R=/home/user/edge-dictation/oven-floor
cd $R
python3 plans.py .                       # plans.json, parts.js, cutting-list CSV, clash check
python3 make_pdf.py                      # plan-set.html (13 sheets)
node $S/pdf.js                           # -> oven-floor-plans.pdf
sh $S/sync.sh                            # viewer sources scratchpad -> repo
(cd $S && python3 testpage.py)           # test3d.html for the renderers
if [ "$1" = "--renders" ]; then
  (cd $S && node shot4.js stages_g.json stageG && node shotc.js connG)
fi
python3 make_manual.py $S/stageG         # manual.html
node $S/mpdf.js                          # -> oven-floor-construction-manual.pdf
python3 tools/pagebuild.py               # oven-floor-platform.html
(cd $S && node shotpage3.js)             # browser check of the page
