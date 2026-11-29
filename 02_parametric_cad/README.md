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

## Phase 2b — detailed parts (next)

Welded frame details, wheel housings and guards as sheet-metal parts with DXF flat patterns for
laser/plasma cutting, blade guides, tension lever, hold-down guided arms, extraction hood at the
band exit, turnover aid.
