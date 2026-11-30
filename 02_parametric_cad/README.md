# 02 — Parametric CAD

build123d scripts that generate the FRANK 3D model. All geometry is driven by
`01_sizing_calculations/frank_inputs.py` (inputs) and `results/sizing_results.json`
(computed values); CAD-only geometry (sections, clearances, positions) lives in
`layout_params.py`. Units: millimetres. Axes: X feed, Y across (band), Z up; origin on the
floor at the blade tooth line, machine centre.

## Phase 2a — general layout (done)

```bash
.venv/bin/python 02_parametric_cad/build_layout.py          # model, checks, STEP/GLB/SVG/DXF
NODE_PATH=$(npm root -g) .venv/bin/python 02_parametric_cad/tools/render_views.py   # PNG renders
```

| File | Content |
|---|---|
| `layout_params.py` | Layout parameters and derived levels (blade, wheels, bed, sprockets) |
| `cad_lib.py` | Primitives (boxes, tubes, RHS, channels, funnel) and the part registry (mass, make/buy) |
| `sa_frame_head.py` | Base frame, head structure, wheels, blade, guides, housings, cutting drive, tensioner |
| `sa_conveyor.py` | Conveyor bed (moves on the screw jacks), feed drive, bed height adjustment |
| `sa_hold_down_guards.py` | Hold-down rollers + portal, tunnel guards, chip hopper + extraction duct |
| `sa_handling_pallets.py` | Roller tables, turnover envelope, cabinet/console, reference pallets |
| `build_layout.py` | Assembly, interference (bed nominal/raised/lowered), pallet sweep, safety distances, exports |
| `tools/` | three.js renderer for shaded PNG views (three.js r160 fetched on first run) |

Outputs in `output/`: `frank_layout.step`, `frank_layout_with_pallets.step`, `frank_layout.glb`,
`views/*.svg|dxf`, `renders/*.png`, `layout_report.md`, `layout_results.json`.

## Phase 2b — detailed make parts (done)

Make parts are manufacturing specs (`parts_lib.py`) placed in the model; COTS items keep
envelope geometry. The same `build_layout.py` run also writes the manufacturing data:

| Spec | Used for | Output |
|---|---|---|
| `Plate` | laser / plasma flat parts, machined blocks | `output/dxf/laser|machined/<pn>.dxf` |
| `Bent` | press-brake profiles (K = 0.33, r_i = t), cut-outs mapped onto the 3D | flat pattern + BEND lines |
| `Tray` | doors / drawers / roof panels with 4 flanges | flat pattern with corner reliefs |
| `Member` | RHS / SHS / UPN / tube | weld cut list + 6 m stock-bar optimisation |
| `Turned` | shafts and pins | DXF profile with diameters / lengths |

`output/dxf/_nest_<material>_t<t>.dxf` groups all flats of one material and thickness for the
nesting software; `output/manufacturing/parts_list.xlsx` (sheets: make_parts, weld_cut_list,
turned_parts, sheet_usage, stock_bars, cots_layout) plus the same tables as CSV.
`export_manufacturing.py` also runs the structural checks reported in `layout_report.md`.

Not yet covered: dimensioned 2D production drawings with tolerances and weld symbols, the turnover
aid (concept pending owner decision), extraction hoses (routed at installation), strip curtains.

## Phase 5 revision — trip flap (D-20, SF-04)

Infeed end wall `TG-06` cut out up to Z 1200 (`layout_params.trip_flap_top_z`); flap `TF-01`
(3 mm) hung on two safety hinge switches closes Z 1062-1198 and swings into the tunnel when a hand
carried by a pallet pushes it. `build_layout.py` checks the clearance over the highest pallet and
the free swing against the conveyor stopping distance from Phase 4 (`plc_results.json`). Render:
`output/renders/trip_flap_infeed.png`.
