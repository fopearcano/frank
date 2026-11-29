# 01 — Sizing calculations

Phase 1 engineering calculations for FRANK. Run from the repository root:

```bash
.venv/bin/python 01_sizing_calculations/run_all.py
```

Outputs (regenerated on every run):

- `results/sizing_report.md` — engineering report with all tables and selections
- `results/sizing_results.json` — machine-readable results for CAD, pneumatics, PLC and BOM

## Files

| File | Purpose |
|---|---|
| `frank_inputs.py` | Single source of truth: specifications, assumptions, design load cases, catalogues |
| `pallet_model.py` | Parametric block-pallet model: nail maps, wood/nail engagement along the cut line, Monte Carlo nail scatter |
| `cutting_model.py` | Cutting energy (Kienzle for nails, size-effect law for wood) and closed-loop dynamics: flywheels + VFD speed loop + PLC feed controller |
| `calc_blade_tension.py` | Blade length, tension, bending stress, traction (Euler-Eytelwein), stiffness, load checks |
| `calc_cutting_head.py` | Blade speed, belt ratio, cutting-motor selection, nail-impact dynamics, start/brake, PLC parameters, sensitivity |
| `calc_pneumatics.py` | Blade tensioner and hold-down cylinders (ISO 15552), air consumption |
| `calc_feed_drive.py` | Chain conveyor kinematics, feed forces, gearmotor and ratio, chain checks |
| `report.py` | Markdown report helper |
| `run_all.py` | Runs everything in dependency order and writes the results |

## Method in short

1. Three design load cases: DLC-A EPAL softwood (reference), DLC-B 800x1200 hardwood with
   hardened Ø4.5 nails, DLC-C oversized 1200x1300 heavy-duty hardwood pallet (worst case).
2. Each pass (top deck, bottom deck) is discretised at 0.1 mm along the feed: the wood chord
   and the sum of nail-section chords on the blade line give the instantaneous material removal.
3. Every cutting-motor candidate is simulated pass by pass with the flywheel inertia, the VFD
   torque limit and the PLC load controller in the loop. Selection criteria: EPAL at full feed,
   throughput per DLC, blade-speed dip, band traction on both wheels, RMS thermal load.
4. Cylinders are sized at max 4.5 bar regulated pressure (line minimum 6 bar).
