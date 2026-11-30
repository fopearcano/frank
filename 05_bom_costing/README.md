# 05 — Bill of materials and cost estimate (Phase 5)

```bash
.venv/bin/python 05_bom_costing/run_bom.py
```

Run after the earlier phases (it reads their outputs, quantities are never re-typed):

| Source | Used for |
|---|---|
| `02_parametric_cad/output/manufacturing/*.csv` | make parts: sheets bought, cut length, pierces, bends, members + 6 m bars, turned / machined parts; mechanical COTS quantities (`cots_layout.csv`) |
| `01_sizing_calculations/results/sizing_results.json` | chain length, V-belts, blade length |
| `03_pneumatics/output/pneumatic_bom.csv` | pneumatic components (tags, quantities, Festo series) |
| `04_plc_automation/output/plc_hardware.csv` | PLC, drives, sensors, safety devices |
| `cost_data.py` | prices and rates (single source for the costing, all `ASSUMPTION`) |

Outputs (`output/`): `cost_report.md`, `frank_bom.xlsx` (Summary, By sub-assembly, BOM, Make parts,
Fabrication + paint, Mechanical COTS, Pneumatics, Electrical, Labour, One-off + options),
`frank_bom.csv`, `bom_results.json`.

Every COTS item of the CAD, every pneumatic tag and every automation item must have a price entry
in `cost_data.py`: the script stops with the missing item otherwise. Accuracy about +/-30 %:
replace the estimates with quotes before quoting a customer.
