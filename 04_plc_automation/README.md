# 04 — PLC automation and safety logic (Phase 4)

Siemens S7-1200 F (CPU 1215FC) program for FRANK, the I/O list and control hardware, the safety
functions with their PL verification, and the verification of the PLC code in simulation.

```bash
.venv/bin/python 01_sizing_calculations/run_all.py      # only if the inputs changed
.venv/bin/python 04_plc_automation/run_plc.py           # ~1 min (runs all tests)
```

| File | Content |
|---|---|
| `src/*.scl` | PLC program as TIA Portal external sources (SCL / IEC 61131-3 ST) |
| `plc_gen.py` | Generates `src/DB_Params.scl` (every parameter, from `frank_inputs.py`, `sizing_results.json`, `layout_params.py`), `src/DB_Alarms.scl`, `src/FC_AlarmPack.scl` and the alarm list |
| `automation_spec.py` | Signals (single source of the I/O), channel allocation, control hardware, TIA tag table |
| `safety.py` | Safety functions SF-01..SF-06 (PL_r from the risk graph), PL verification, cause and effect, F-program design (F-FBD), behavioural model of the F-program for the tests, guard-lock delay from the worst-case run-down |
| `scl_sim.py` | Small interpreter of the SCL subset used in `src/` (REAL = float32) to run the delivered code in Python test benches. It is not a compiler: the sources must still be compiled in TIA Portal |
| `verify_feed.py` | `FB_FeedLoadControl.scl` in the Phase 1 plant model (all design load cases, x1 and x1.25 cutting energy) vs. the Phase 1 controller |
| `verify_sequence.py` | 10 scenarios of the complete standard program (OB30 + OB1) against plant models and the F-program model |
| `run_plc.py` | Driver: writes `output/` |

Outputs (`output/`): `plc_report.md`, `io_list.xlsx|csv` (IO, hardware, modules, alarms),
`plc_hardware.csv` (input for the Phase 5 BOM), `plc_tags.xlsx` (sheet "PLC Tags" for the TIA
tag-table import), `alarm_list.csv`, `safety_functions.xlsx` (SRS, PL verification, subsystems, cause
and effect, F-program), `plc_results.json`.

## Program structure

`OB30_Control` (10 ms) -> `iMachine` (`FB_Machine`) with multi-instances `FB_G120` (x2),
`FB_PalletTracking`, `FB_FeedLoadControl`, `FB_HoldDown`, `FB_BladeTension`, `FB_WheelSpeed`,
`FB_FD01Flipper`. `OB1_Main` -> `FC_AlarmPack`. Interface DBs: `DB_HMI`, `DB_SafetyIf` (F-program
status / standard requests). The F-program (E-stop, guard locking, trip flap, blade break, STO/SS1,
0V1, 1V3) is built in F-FBD in TIA Portal following `safety.FPROGRAM`.

## Import into TIA Portal

1. Device configuration as in `output/io_list.xlsx` (sheet Modules / Hardware).
2. Import `output/plc_tags.xlsx` into a PLC tag table; check the addresses in the device view.
3. Add `src/*.scl` as external sources and generate the blocks in this order: `DB_Params`, `DB_Alarms`, `DB_HMI`, `DB_SafetyIf`, `FB_PalletTracking` (contains `UDT_Pallet`), the other FBs, `FB_Machine`, `FC_AlarmPack`, `OB30_Control` (contains the instance DB `iMachine`), `OB1_Main`.
4. Set the OB30 cycle to 10 ms; create the F-program.
