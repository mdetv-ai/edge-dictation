# Build guide: how the step files work

`make_guide.py` turns the step files in this folder into `oven-floor-build-guide.pdf`: A4 landscape, one step per
page, a big picture from the 3D model on the left (the parts fitted in that step orange, finished work grey) and short
text boxes on the right. The construction manual stays the full reference; the guide is the build order, laid out
and shown, for the people doing the work.

## Files

One JSON file per section, built in file-name order:

| File | Section |
|---|---|
| `02_phase0.json` | `{"section": "stage", "stage": 0, "intro": [...], ...}`: phase 0, mark out and survey the slab, before anything is ordered (steps 0.1, 0.2). `intro`: the lines on its opener page |
| `05_make.json` | `{"section": "make", ...}`: making the parts in the shop (steps M1, M2 ...) |
| `10_phase1.json` ... `90_phase9.json` | `{"section": "stage", "stage": n, ...}`: phase n on site (steps n.1, n.2 ...) |

Each file: `{"section": ..., "stage": n, "name": "...", "steps": [ ... ]}`. Plain JSON, no comments. Type numbers with
ordinary spaces ("12 717"); the build sets thin spaces. Use the real minus sign (−) for negative numbers.

## A step

| Field | What |
|---|---|
| `id` | "M3" or "4.2". Unique. |
| `title` | Verb first, short: "Bolt the sliding cleats on". |
| `where` | "site" (default) or "shop". |
| `people` | "2 people", "4 people (12 m long)". Optional. |
| `stop` | Hold points that must be cleared before this step: `[5]`. Each hold point is on exactly one step (see below). |
| `adds` | Site steps only: the parts this step puts in, as entries `"key"` or `"key:regex"` (regex on the part label). Every part in the model is added by exactly one site step. The build state is cumulative: a step's pictures show everything added so far. |
| `need` | Replaces the automatic "You need" list: `[["A3", "Sliding cleat", 108], ["—", "Feeler gauge 0.3", 1]]`. Leave it out on site steps: the list is made from `adds` (marks, names and counts from the model). |
| `need_extra` | Rows added after the automatic list (washers, tools, adhesive). |
| `do` | 2 to 6 short lines, one action each, in order. `<b>..</b>` for the one thing not to get wrong. |
| `check` | What to check before moving on (tick boxes). |
| `watch` | Mistakes to avoid. |
| `tip` | One line. Optional. |
| `pic` | The main picture (below). |
| `insets` | 1 to 3 smaller pictures under the main one, each like `pic` plus `"caption"` and an optional width weight `"w"` (default 1). |
| `ins_h` | Inset height in mm (default 37). |
| `layout` | `"wide"`: the main picture across the whole page and the text boxes in three columns under it. For a long thin subject. `pic_h` sets the picture height (mm). |
| `ref` | `{"manual": "phase 4", "sheets": ["03", "04"]}`: shown in the footer. |

The right-hand column has a fixed height: keep the text short. The build fails if a box overflows.

## A picture

A picture is a 3D view of the build at this step, or a diagram.

```json
"pic": {
  "cam": {"fit": ["xcs:^Cleat at C4 "], "az": 50, "el": 30, "pad": 1.1},
  "cut": {"cx": 1135, "cxf": true},
  "hide": ["strip"],
  "labels": [{"text": "A3 sliding cleat", "keys": ["xcs:^Cleat at C4 under L4 "]}],
  "caption": "..."
}
```

**Camera.** Coordinates are the model's, in mm: **x** along the floor from the door line (x = 0; the front closer
is at −200, the platform front at −700, the rear at 11 300), **y** across from the centreline (the B1 base edge purlin at
y = −2 105, B2 at +2 105), **z** up from the underside of the cross purlins (cross purlin tops 220, top purlin tops
440, floor 443).

- `"fit": [entries]`: frame the parts the entries pick out (default: the step's new parts). `"box": [x0, y0, z0, x1, y1, z1]`
  frames a box instead. `pad` is the margin (1.08 default; 1.0 is tight).
- `"target": [x, y, z], "d": mm`: look at a point from d away.
- `az` is the direction you look **from**, in degrees from +x toward +y (write 360, not 0); `el` how high. az 180: from the front (door
  end) looking to the rear. az 270: from the B1 side (y < 0) looking across. **az 235 to 250, el 30 to 45: the whole floor
  with the front on the left**, like the plan sheets. For a close-up, put the camera where a person would look from.
- `"conn": "slide"`: the ready-made close-up of that joint from the 3D page, with its cut (`"zoom": 1.3` steps back).
  Joints: cross, base-edge, cleat-cp, strip, rail-cp, slide, wall-cp, edge-top, nog-cope, nog-btb, nog-cp, nog-out,
  stiffener, bearing, box-edges, insul, baseplate, vrail, flat, crossrail, filler, door, stop, pans, pan-notch, chq, covers, rear,
  wall, front-wall, rear-wall. `python3 -c "import parts; [print(c['id'], c['view']['note']) for c in parts.conns()]"`
  says what each shows.
- `fov`: field of view in degrees (32 default; 20 flattens the perspective).

**Cuts.** `cx`, `cy`, `cz` cut the model away at that x, y or height: `cx` keeps x > cx (`cxf: true` keeps x < cx),
`cy` keeps y < cy (`cyf: true` keeps y > cy), `cz` keeps z below cz. Use cuts to see inside a C or through the wool.
So with `cy` look from the +y side (az near 90) to see the cut face, with `cyf` from the −y side (az near 270).

**What shows.** The build so far (all earlier steps plus this one). `new`: entries coloured orange (default: this
step's `adds`; `[]` for none). `new2`: entries coloured blue (the part the new one fixes to). `fade`: how much the
finished work fades toward white (0.3 default, 0 = full colour). `hide`: entries not to show (the slab is always shown
unless hidden). `extra`: entries shown although not built yet (shop pictures only; never show future parts on a site
step). `iso`: shop pictures: only these parts, no slab (`"iso": ["xcs:^Cleat at C4 under L4 "]`).

**Labels.** `{"text": "A3 sliding cleat", "keys": ["xcs:^Cleat at C4 under L4 "]}`: a leader line from a visible
point on that part to a label placed clear of the steel. Start the text with the part mark when it is a part. Keep it
under about 32 characters. `"at": [x, y, z]` points at a place instead of a part. `"pref": [fx, fy]` asks for the
anchor near that fraction of the picture (0 to 1 from the top left). A label that can't see its part prints a warning:
change the camera or the part, or give an `"at"` point on a face you can see (a cut face is just behind the cut:
`cx` 2200 → x 2201). In a busy picture with no clear space (a cutaway), `"lab_near": true` in the picture spec puts
each label close to its point, over the steel if it has to, instead of sending it far off with a long leader.

**Lines** (`"lines": [...]`), drawn on the picture through the same camera: chalk lines, dimensions, diagonals.
Presets: `"cps"` (cross purlin web lines, named with their x), `"longs"` (top purlin web lines), `"door"`, `"centre"`,
`"outline"`; add `@z` for a height (`"longs@220"`). Or a line `{"a": [x,y,z], "b": [x,y,z], "text": "about 12 717",
"style": "dim"}`; styles chalk, rail, door, centre, dim (arrow heads), diag, edge; `"at": "a" | "b" | "mid"` for the
text (`"t": 0.3` moves a mid text along the line), `"along": true` runs an end text along the line.

**Diagrams** (`"diagram": "..."` instead of a camera):

| Name | What |
|---|---|
| `packs` | The pack thickness rule. Main picture size only. |
| `setout` | The set-out plan. Only legible full width (it is on the front pages already). |
| `punch:A1`, `punch:A4`, `punch:A5`, `punch:A14` | A purlin web with its punched hole pairs and their positions; both holes of every pair are punched, the filled one takes the bolt. Best 180 × 55 or bigger. |
| `drill:chq` | The drill plan of the plates and covers S9, S9a and S9b, from the model. Main picture size. |
| `nogmap` | Where the 42 noggins go, from the model: one strip per row, each top purlin drawn as a C open the way it points, each noggin with its cutting-list mark (A6a–A6d) and its coped ends darker. Full inset width, about 50 high (`ins_h: 50`). |
| `fab:A2` `fab:A3` `fab:A15` `fab:A7` `fab:A12` `fab:A18` `fab:A6` `fab:A8` `fab:A9` `fab:A10` | That part's drawing from the fab sheet (08), with its dimensions; add `+` for its notes too (`fab:A3+`). Needs about 80 mm of height to read. |
| `dwg:KEY` or `dwg:KEY@x,y,w,h` | Any plan-set drawing, or a window of it in its own units: frame, sheet, nest, purlins, pans, section, wall, vrail, flat, cross, stop, door, fab, fab2, slide, rear, thresh. |

## Hold points

Each hold point is the `stop` of exactly one step, the first step it holds up:

| Hold point | Where |
|---|---|
| 1 your rack data | The first make step: nothing is rolled or punched before it |
| 8 ordering | The make step where materials are ordered |
| 3 first pieces off the roll-former, 10 engineer | The make step that rolls and punches the rest: the engineer needs the bend radius from the first pieces to sign off |
| 4 RDM doors and walls | The make step that cuts the pans (the S5a notch depends on the door posts) |
| 2 slab survey | 1.1, the packs (the survey itself is phase 0) |
| 5 square and level | The first step of phase 4 |
| 6 closing up | The first step of phase 6 |
| 9 first rack | The roll-test step in phase 8 |
| 7 rated for 180 °C | The phase 9 step before the first heat-up |

The STOP box shows a one-line summary; the manual has the full text.

## Rules for the words

- Every number comes from the construction manual, the plan sheets or the model. Never work one out or round one in a
  new way. The build lists numbers it can't find in them.
- Every instruction, check and warning in the manual's phase pages appears in some step. Split long manual steps into
  several guide steps rather than dropping detail; the guide may be shorter in words, never in content.
- Plain words for a tradesperson. One action per line. Part names and marks as the manual uses them.
- Say "the B1 side" / "the B2 side" (y < 0 / y > 0) rather than left and right.
- Shop work (rolling, punching, cutting, drilling, welding, galvanising) is in the make section, not in the phases. The one
  exception is the noggins: they are measured web to web on the bolted frame, so they are cut on site in step 5.1.
- The welds on the apron plates are labelled "…, apron": phase 7 adds `weld:rail weld$`, phase 8 adds `weld:apron`.

## Previewing

```
python3 make_guide.py --only '^4\.' --out /some/dir        # just those steps: /some/dir/guide-preview.pdf
pdftoppm -r 80 -png /some/dir/guide-preview.pdf /some/dir/p  # then look at the pages
python3 make_guide.py --parts types                         # every part type: key, mark, phase, count
python3 make_guide.py --parts 'xcs:C4 '                     # the labels an entry picks out
python3 make_guide.py --coverage                            # which parts no step (or two steps) adds
python3 make_guide.py                                       # the whole guide, all checks, the PDF
```

Pictures are cached, so a rebuild only renders what changed (a few seconds). The cache is in the system temp
folder unless `GUIDE_CACHE` names another. The pictures need Playwright's Chromium; three.js comes from the CDN the
page names, or set `THREE_JS` to a local copy of `three.min.js` (0.147.0) to build without a network.
