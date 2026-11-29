# FRANK — Automatic Horizontal Band-Saw Pallet Dismantler

Persistent project memory. Read this file first in every session.

## Working rules

- **Language:** all code, file/folder names, CAD scripts, PLC code, comments, engineering
  reports and this file are in **English**. Chat replies to the project owner are in **Italian**.
  Exception: the deliverables in `06_ce_documentation/` (risk assessment, technical file,
  operator manual) are written in **Italian**.
- **Role:** act as Senior Mechanical Engineer and Industrial Automation Designer.
- **Single source of truth:** every design input lives in
  `01_sizing_calculations/frank_inputs.py`. Downstream phases (CAD, pneumatics, PLC, BOM)
  read `01_sizing_calculations/results/sizing_results.json` — never re-type values.
- **Units:** SI base units in code (m, kg, s, N, Pa, W); explicit suffix otherwise
  (`_mm`, `_bar`, `_rpm`, `_kW`, `_m_min`, `_NL_min`).
- Values that are not customer specifications are tagged `ASSUMPTION` in the code and must be
  confirmed by supplier data or tests before release.
- Stop at the end of each phase and wait for the owner's review before starting the next one.

## Python environment

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python 01_sizing_calculations/run_all.py
```

Python 3.13; packages pinned in `requirements.txt` (numpy, pandas, openpyxl, ezdxf, build123d).

## 1. Technical specifications and constraints

| Topic | Specification |
|---|---|
| Throughput | 180–200 pallets/hour |
| Pallets | EPAL 800x1200 mm and oversized up to 1200x1300 mm; height 100–165 mm |
| Materials | Softwood (spruce/pine) and hardwood (oak/beech); hardened twisted steel nails up to Ø4.5 mm |
| Cutting head | Horizontal band saw, Ø600 mm balanced cast-iron/steel flywheels |
| Blade | M42 bi-metal, width 27–34 mm, thickness 0.9–1.1 mm; micro-mist lubrication/cooling |
| Feed | Chain/belt conveyor, VFD speed control 2–15 m/min; pneumatic top hold-down pressure rollers |
| Utilities | 400 V 50 Hz 3-phase; compressed air 6–8 bar (pneumatics for hold-down and blade tension; **no hydraulic power unit**) |
| Make | In-house laser/plasma sheet-metal cutting, heavy structural welding (S235/S355 tubes), lathe/milling |
| Buy (COTS) | Balanced flywheels, gearmotors, linear guides, bearings, pneumatic cylinders, electrical cabinet/PLC hardware |
| Automation | Industrial PLC (e.g. Siemens S7-1200); current/power feedback from the cutting motor modulates the feed speed under heavy load |
| Safety | EU Machinery Regulation 2023/1230 (applies from 20 Jan 2027); safety functions PL d (EN ISO 13849-1) |

Reference standards (to be confirmed in the risk assessment): EN ISO 12100, EN ISO 13849-1/-2,
EN 60204-1, EN ISO 13850, EN ISO 13857, EN ISO 14120, EN ISO 14118, EN ISO 4414,
EN IEC 61800-5-2 (STO/SS1), EN 619 (unit-load conveyors), EN 1807-1 and EN ISO 19085-1
(woodworking band saws, by analogy).

## 2. Repository structure

| Folder | Content |
|---|---|
| `01_sizing_calculations/` | Python sizing scripts: cutting power, torque, blade speed, tension, feed drive, cylinders. Output in `results/` |
| `02_parametric_cad/` | build123d / CadQuery scripts exporting .STEP and .DXF |
| `03_pneumatics/` | Logical schematics, cylinder sizing, pneumatic BOM |
| `04_plc_automation/` | I/O list, safety logic, IEC 61131-3 Structured Text |
| `05_bom_costing/` | Scripts generating the full BOM (.xlsx / .csv) with cost estimates |
| `06_ce_documentation/` | Risk assessment, technical file, operator manual (in Italian) |

## 3. Design decisions (Phase 1 — sizing, see `01_sizing_calculations/results/sizing_report.md`)

- **D-01 Process:** single cutting head, 2 passes per pallet: pallet upside down (top deck on
  the conveyor) to release the top deck, then flipped for the bottom deck. Throughput counted on
  complete pallets, pusher pitch 1422 mm (56 links 16B), operator utilisation 90 %.
- **D-02 Orientation:** EPAL fed with the 800 mm side leading (blade span 1200 mm); oversized
  1200x1300 fed 1200 leading (span 1300 mm). Clear cutting width 1400 mm.
- **D-03 Cut plane:** blade height = deck-board thickness (+ small offset, adjustable); kerf
  entirely in stringer boards / blocks so deck boards come off unscored (nail stubs remain).
- **D-04 Blade:** design blade M42 34x1.1, alternative 27x0.9, 5/8 TPI variable pitch, kerf
  1.7 / 1.4 mm. Tension 175–240 MPa (nominal 220 / 210 MPa). Wheel centre distance 2240 mm,
  blade length 6365 mm.
- **D-05 Blade speed:** 18 m/s nominal (wheel 573 rpm), 10–22 m/s via VFD.
- **D-06 Cutting drive:** 22 kW 4-pole IE3 IEC 180L on heavy-duty VFD (150 %/60 s) with brake
  chopper (4.2 kW peak); SPB Ø160/Ø400 (i = 2.50, 5 belts preliminary); spring-applied motor
  brake >= 42 Nm; SS1 stop in 8 s. Total inertia 9.2 kg m2 at wheel shaft (16.6 kJ at 18 m/s).
- **D-07 Feed drive:** 2 strands ISO 606 16B-1, sprocket z17 (Ø138.2), 7 pushers/strand,
  sprocket centres 4761 mm; synchronous outfeed frame conveyor (+3 %). Gearmotor 2.2 kW 4-pole,
  helical-bevel i = 40, gearbox rated >= 817 Nm; 2–15 m/min = 6.4–48 Hz.
- **D-08 PLC load control:** power setpoint 100 % P_n, PT1 0.15 s, integral gain 0.2 m/s2,
  ramps -1.0/+0.15 m/s2, entry feed 12 m/min for 150 mm, load learning (severity
  c = P_cut/v^0.7, feed cap 1.3 x v_sust across block gaps), pre-stall guard at 8 % filtered
  blade-speed drop, jam at 145 % P_n / 0.5 s, band-slip detection via speed sensors on both wheels.
- **D-09 Blade tensioner:** constant-force pneumatic, ISO 15552 Ø160/40 x 125 acting through a
  1:2.5 lever on the idler-wheel carriage (40 mm stroke, linear guides). Proportional regulator
  1.8–3.9 bar, dedicated 10 L reservoir behind a check valve, pressure transducer and carriage
  position sensor (blade break).
- **D-10 Hold-down:** 4 PU rollers Ø150 (2 infeed, 2 outfeed), 8 x ISO 15552 Ø50/20 x 125,
  3.0 bar operating (max 4.5 bar); rollers pre-positioned by the PLC from the infeed height
  measurement.
- **D-11 Air demand:** ≈ 0.44 m3/min FAD (hold-down 224, micro-mist 120, blow-off 50 NL/min).

Predicted throughput (nominal cutting energies): DLC-A EPAL softwood 275, DLC-B 800x1200
hardwood + hardened nails 263, DLC-C oversized hardwood 187 pallets/h.

## 4. Open points and risks (carry into later phases)

1. Specific cutting energies are literature-based. DLC-C throughput ranges 127–239 pallets/h for
   x1.25…x0.8 energy: run an instrumented cutting test (VFD power logging) before freezing the
   motor. IEC 180 frame keeps an 18.5/22 kW swap open.
2. Above 22 kW, **band traction** (not power) limits DLC-C: 30 kW needs higher tension or tyre
   friction. Theoretical perfectly aligned nail rows (DLC-C top) exceed traction (108 %).
3. Flywheel mass/inertia (60 kg, I = 0.7 m r^2 each) to be confirmed with the supplier.
4. Free-strand vertical stiffness is only ~22 N/mm over 1.5 m: blade guides and cut-height
   accuracy (target ±1.5 mm) are critical in CAD.
5. Peak tight-side band stress ≈ 666 MPa (34x1.1): confirm blade fatigue life with the blade
   supplier; 27x0.9 gives lower bending stress.
6. Micro-mist must not reach the wheel tyres (traction with mu = 0.30 assumed).
7. V-belt count and SPB ratings are preliminary (supplier software).

## 5. Phase status

- [x] Phase 1 — repository, environment, sizing calculations (`01_sizing_calculations/`)
- [ ] Phase 2 — parametric 3D CAD (awaiting owner review of Phase 1)
- [ ] Phase 3 — pneumatics
- [ ] Phase 4 — PLC automation and safety logic
- [ ] Phase 5 — BOM and costing
- [ ] Phase 6 — CE documentation (Italian)
