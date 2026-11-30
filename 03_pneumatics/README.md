# 03 — Pneumatics (Phase 3)

Pneumatic circuit of FRANK: blade tensioner, hold-down rollers, micro-mist, blow-off, safety exhaust
and the FD-01 provision. Everything is generated from the single source of truth
(`01_sizing_calculations/frank_inputs.py` -> `PNEU`, `PNEU_CIRCUIT`, `FLIPPER`, and
`results/sizing_results.json`).

```bash
.venv/bin/python 01_sizing_calculations/run_all.py     # only if the inputs changed
.venv/bin/python 03_pneumatics/run_pneumatics.py
```

| File | Content |
|---|---|
| `pneumatic_circuit.py` | Circuit definition: sizing (flows, valve QN, tubes, hold time, exhaust time), components with ISO 1219-2 tags, I/O points, pneumatic safety functions PSF-1..4, report text |
| `schematic.py` | Small 2D canvas (SVG + DXF) and ISO 1219-1 symbol library; draws the A2 circuit diagram FR-PN-001 with parts list and design data |
| `run_pneumatics.py` | Driver: writes everything in `output/` |
| `tools/svg_to_png.js` | PNG preview of the SVG (Node.js + playwright; skipped if Node is missing) |

Outputs (`output/`):

- `pneumatic_schematic.svg` / `.dxf` / `.png` — circuit diagram, A2, tags as in the BOM
- `pneumatic_bom.xlsx` (sheets BOM, IO, Safety, Sizing) and `pneumatic_bom.csv`
- `pneumatic_io.csv` — 36 I/O points (input for Phase 4)
- `pneumatics_report.md` — circuit description, sizing, safety functions, commissioning settings
- `pneumatics_results.json` — sizing values for Phase 4 / 5

## Circuits (ISO 1219-2 numbering)

| Circuit | Content |
|---|---|
| 0 | Lockable exhausting shut-off 0Z1, filter 0Z2, main regulator 0V0 5.5 bar, supply-low switch 0S1, redundant monitored safety exhaust valve 0V1 (soft start), valve terminal 0Z4 |
| 1 | Blade tensioner, fed **upstream** of 0V1: 1V6 lockable shut-off, check valve 1V1, 10 L reservoir 1Z1, manual precision regulator 1V2, dual-pressure 5/2 valve 1V3 (OFF = TENSION), release regulator 1V4 2 bar, meter-out 1V5, cylinder Ø160/40 x 125 1A1, sensors 1S1 (pressure), 1S2 (carriage position), 1S3 (over-travel, safety) |
| 2 | Hold-down: zone regulator 2V1 3.9 bar, four 5/3 exhaust-centre valves 2V2-2V5, meter-out flow controls 2V6-2V13, 8 guided cylinders Ø40/16 x 125 2A1-2A8, UP sensors 2S1-2S4 |
| 3 | Micro-mist: 2/2 valve 3V1, MQL unit 3Z1, nozzles 3Z2/3Z3 (at the band, never at the tyres) |
| 4 | Blow-off: 2/2 valve 4V2, regulator 4V1 3 bar, nozzles 4Z1/4Z2 |
| 5 | FD-01 provision: 2 spare 5/3 positions 5V1/5V2 with blanking plates |

Design change **D-17**: the blade tension is set with a manual self-relieving precision regulator
behind the check valve and reservoir (instead of the proportional regulator of D-09), so the tension
is held on power or supply loss without electronics; the PLC monitors it with 1S1.

Open points: valve QN and exhaust QN of 0V1 are to be confirmed with the chosen supplier; leakage of
the tension circuit (0.5 NL/min, `ASSUMPTION`) to be measured at commissioning; hold-down stroke time
0.5 s (`ASSUMPTION`) to be confirmed on the machine.
