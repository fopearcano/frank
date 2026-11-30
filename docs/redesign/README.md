# FRANK redesign — 60 pallets/h, budget cap 15,000 EUR incl. VAT

Branch `claude/frank-redesign-60pph` (from `7a3e8ddf…`). Chat with the owner in Italian; these
technical notes in English.

| Document | Content | Status |
|---|---|---|
| `01_requirements_baseline_audit.md` | updated requirements, baseline reproduction, budget import, audit points, component separation, line-throughput frame | phase 1 done, awaiting owner review |
| `02_architecture_comparison.md` | alternatives A1-A9 and configurations in the owner's cost perimeter (generated) | phase 1 done, awaiting owner review |
| `baseline/baseline_metrics.json` | key metrics of the baseline with source hashes (generated) | reference |
| `03_cutting_group_and_cycle.md` | per-DLC sizing 7.5 / 11 kW, 60 pallets/h model, time-study protocol | phase 2 (not started) |
| `04_mechanical_cad_pneumatics.md` | propagated design changes, CAD checks, drawings list | phase 3 (not started) |
| `05_control_safety.md` | control architecture, safety circuits, tests | phase 4 (not started) |
| `06_bom_vat_conformity.md` | documented BOM, VAT, conformity route, final check, test plan | phase 5 (not started) |

Reproduce phase 1 (from the repository root):

```bash
.venv/bin/python 01_sizing_calculations/run_all.py
.venv/bin/python 02_parametric_cad/build_layout.py
.venv/bin/python 03_pneumatics/run_pneumatics.py
.venv/bin/python 04_plc_automation/run_plc.py
.venv/bin/python 05_bom_costing/run_bom.py
.venv/bin/python 05_bom_costing/budget_import.py
.venv/bin/python 05_bom_costing/architecture_study.py
.venv/bin/python 05_bom_costing/baseline_snapshot.py
.venv/bin/python check_consistency.py
```

Rules kept in every phase: quantities from the assemblies and generated outputs; prices with status
(documented with URL and date / estimate / missing); missing values never counted as zero; no owner
approval, test or certification is assumed.
