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
  CAD-only geometry (sections, clearances, positions) lives in `02_parametric_cad/layout_params.py`;
  CAD results (masses, envelope, checks) in `02_parametric_cad/output/layout_results.json`.
  Prices and internal rates (costing only) live in `05_bom_costing/cost_data.py`.
  Redesign price records and alternatives: `05_bom_costing/redesign_costs.py` (status documented /
  estimate / missing per price); the owner's budget workbook is read only through `budget_import.py`.
- **Units:** SI base units in code (m, kg, s, N, Pa, W); explicit suffix otherwise
  (`_mm`, `_bar`, `_rpm`, `_kW`, `_m_min`, `_NL_min`). Exception: CAD scripts in
  `02_parametric_cad/` work in millimetres (build123d native).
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

## 0. Redesign 2026-11-30 — 60 pallets/h, budget cap (CURRENT TASK, branch `claude/frank-redesign-60pph`)

Owner requirements (supersede the 70 pallets/h target and the Phase 5 cost perimeter; history below
is kept): internal use (not for sale); mainly spruce / pine but hardwood, hardened nails and oversized
pallets stay in the comparison; **60 complete pallets/h** incl. all operations of both passes;
reference 2 passes + 2 operators; **budget cap 15,000 EUR incl. VAT** (10,000 desirable, 5,000
exploratory); everything purchased (new / used is a declared purchase choice, nothing free); owner's
construction work excluded and not valued, paid external work listed separately, transport /
collection / refurbishment explicit; keep board recovery and assess its quality; 18.5 kW, brands and
automation architecture may be re-examined. Budget workbook: `05_bom_costing/input/
FRANK_budget_riprogettazione.xlsx` (sha256 9abdc918…), imported by `budget_import.py` (cap, reserve,
VAT, compliance assumption 2,000 net = arithmetic hypothesis, offers all MISSING).

Redesign phases (each ends at an owner checkpoint; nothing below is approved unless marked):
1. Audit, budget import, baseline, architecture comparison — **done, awaiting owner review**
   (`docs/redesign/01_requirements_baseline_audit.md`, `02_architecture_comparison.md`).
2. Cutting-group sizing per DLC (7.5 / 11 kW vs baseline, x1.25) and 60 pallets/h line model.
3. Mechanical / CAD / pneumatic revision. 4. Control and safety. 5. Real BOM, VAT, conformity route.

Phase-1 findings: baseline reproduced byte-identical; 2 passes free all deck boards but leave one
stringer-block stick per stringer line (full separation needs a 3rd cut — owner decision T-A / T-B);
moving-bed mass sizing 600 kg vs CAD 621 kg (open); PLC verified only in `scl_sim`; trip-flap check
false-pass fixed. Proposed direction R1 (not approved): 11 kW (to verify), no compressed air
(spring hold-down, mechanical tension), batch height adjustment, in-house flywheels, compact PLC +
safety relays: 20,214 EUR net purchases (6,478 documented by the public price survey
`05_bom_costing/input/price_survey_2026-11-30.csv`, rest estimates; capacity 9,066) → 29,320 EUR gross
vs 15,000 cap; with the further levers L1-L7 (not verified) ≈ 22,300 EUR gross, still over the cap
before notified-body and electrical-supply costs. Conformity research (primary sources): own use not
exempt, regime by first-use date (Regulation from 20.01.2027), item-4.1 classification ambiguous →
possible notified body (Module G, no public price); infeed tunnel 1000 mm < oversized pallet 1200 mm.
Owner decisions pending: separation target T-A / T-B, conformity route (notified body vs longer infeed
guarding), direction R1, budget / scope given the gap. Checks: `check_consistency.py` (repository root).

## 1. Technical specifications and constraints

| Topic | Specification |
|---|---|
| Throughput | **max 70 pallets/hour**, manual loading, 2 operators (owner decision 2026-11-29; the original 180–200 pallets/h target was dropped: not achievable with manual handling, market machines run 50–90/h) |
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
(woodworking band saws, by analogy). **Redesign research 2026-11-30:** EN 1807-1 was withdrawn from the
OJ on 02.02.2025; EN ISO 19085-16 excludes horizontal band saws; no harmonised standard covers FRANK;
classification under Dir. Annex IV / Reg. Annex I Part B item 4.1 is ambiguous (notified body if
listed) — see `docs/redesign/conformity_route_research_2026-11-30.md`.

## 2. Repository structure

| Folder | Content |
|---|---|
| `01_sizing_calculations/` | Python sizing scripts: cutting power, torque, blade speed, tension, feed drive, cylinders. Output in `results/` |
| `02_parametric_cad/` | build123d / CadQuery scripts exporting .STEP and .DXF |
| `03_pneumatics/` | Pneumatic circuit (ISO 1219 diagram SVG/DXF/PNG), sizing, BOM, I/O list, safety functions |
| `04_plc_automation/` | S7-1200 F program (SCL), I/O list, control hardware, safety functions + PL verification, SCL test benches |
| `05_bom_costing/` | Full BOM (.xlsx / .csv) from the CAD, pneumatic and PLC outputs, cost estimate (`cost_data.py`) |
| `06_ce_documentation/` | Risk assessment, technical file, operator manual (in Italian) |

## 3. Design decisions (Phase 1 — sizing, see `01_sizing_calculations/results/sizing_report.md`)

- **D-00 Throughput (2026-11-29):** manual machine (option A), max 70 pallets/h, 2 passes
  confirmed by the owner. Saw capacity required >= 70 x 1.25 = 87.5 pallets/h for every DLC, and
  >= 70 pallets/h with cutting energy x1.25 (robustness). Pallets are slid on roller tables at
  850 mm (never lifted). Frames are flipped by hand between the passes (no flipper in the base
  machine, see FD-01): frames > 25 kg (hardwood 800x1200 ≈ 26 kg, oversized ≈ 54 kg) are flipped
  by two persons per the operator manual; EPAL softwood frames ≈ 17 kg by one person.
- **D-01 Process:** single cutting head, 2 passes per pallet: pallet upside down (top deck on
  the conveyor) to release the top deck, then flipped for the bottom deck. Pusher pitch 1422 mm
  (56 links 16B); crew 2 operators (infeed: load/flip/re-feed; outfeed: sorting).
- **D-02 Orientation:** EPAL fed with the 800 mm side leading (blade span 1200 mm); oversized
  1200x1300 fed 1200 leading (span 1300 mm). Clear cutting width 1400 mm.
- **D-03 Cut plane:** blade height = deck-board thickness (+ small offset, adjustable); kerf
  entirely in stringer boards / blocks so deck boards come off unscored (nail stubs remain).
- **D-04 Blade:** design blade M42 34x1.1, alternative 27x0.9, 5/8 TPI variable pitch, kerf
  1.7 / 1.4 mm. Tension 175–240 MPa (nominal 220 / 210 MPa). Wheel centre distance 2240 mm,
  blade length 6365 mm.
- **D-05 Blade speed:** 18 m/s nominal (wheel 573 rpm), 10–22 m/s via VFD.
- **D-06 Cutting drive:** 18.5 kW 4-pole IE3 IEC 180M on heavy-duty VFD (150 %/60 s) with
  brake chopper (4.1 kW peak); SPB Ø160/Ø400 (i = 2.50, 4 belts preliminary); spring-applied
  motor brake >= 41 Nm; SS1 stop in 8 s. Total inertia 9.0 kg m2 at wheel shaft (16.3 kJ at
  18 m/s). Motor size is governed by nail-impact dynamics (hardwood + hardened nails), not by the
  line rate. **Confirmed by the owner (2026-11-29)**, 70 pallets/h kept for all pallet types.
- **D-07 Feed drive:** 2 strands ISO 606 16B-1, sprocket z17 (Ø138.2), 7 pushers/strand
  (pusher height < deck-board thickness, they pass under the blade), sprocket centres 4761 mm.
  Gearmotor 1.5 kW 4-pole, helical-bevel i = 40, gearbox rated >= 561 Nm; 2–15 m/min = 6.4–48 Hz.
- **D-08 PLC load control:** power setpoint 100 % P_n, PT1 0.15 s, integral gain 0.2 m/s2,
  ramps -1.0/+0.15 m/s2, entry feed 8 m/min for 150 mm (tuned), load learning (severity
  c = P_cut/v^0.7, feed cap 1.3 x v_sust across block gaps), pre-stall guard at 8 % filtered
  blade-speed drop, jam at 145 % P_n / 0.5 s, band-slip detection via speed sensors on both wheels.
- **D-09 Blade tensioner:** constant-force pneumatic, ISO 15552 Ø160/40 x 125 acting through a
  1:2.5 lever on the idler-wheel carriage (40 mm stroke, linear guides). Precision regulator
  1.8–3.9 bar (manual since D-17), dedicated 10 L reservoir behind a check valve, pressure
  transducer and carriage position sensor (blade break).
- **D-10 Hold-down:** 4 PU rollers Ø150 (2 infeed, 2 outfeed), 8 x ISO 15552 Ø40/16 x 125,
  3.9 bar operating (max 4.5 bar); rollers lowered / raised by the PLC from the pallet tracking
  (D-21; the cylinders have no intermediate position).
- **D-11 Air demand:** ≈ 0.24 m3/min FAD (hold-down 44, micro-mist 120, blow-off 50 NL/min).
- **D-12 Bed height adjustment (owner-approved, from the reference machine):** blade fixed; the
  conveyor bed moves on 6 self-locking Tr 30x6 screw jacks (3 pairs, the middle pair next to the
  cut keeps the bed deflection at 0.13 mm) synchronised by a roller chain, handwheel Ø300 with 1:2
  reduction (66 N), stroke 30 mm (deck boards 15–25 mm), digital position indicator + clamp.
- **D-13 Chip and dust extraction (owner-approved, branch design 2b):** drive-wheel housing =
  band-exit side Ø120 (900 m3/h), chip hopper with nail drawer Ø120 (900 m3/h), idler housing Ø80
  (378 m3/h) into a manifold, outlet Ø180 (2180 m3/h, 23.8 m/s); blade start interlocked with
  extraction airflow. Staging roller table in front of the infeed at 850 mm.
- **D-14 No outfeed frame conveyor (owner-approved):** after the cut the frame rests on the
  released deck boards, which the lower chains carry out; outfeed hold-down rollers keep it in place.
- **D-15 Layout confirmed by the owner (2026-11-29):** cabinet on the left, frame-return table on
  the right, working height 850 mm.
- **D-16 Phase 2b details:** hold-down = ISO 15552 Ø40 cylinders with FENG-type guide units, fully
  retracted at 165 mm pallets -> portal beams RHS 80x40x4 at Z 1399–1479, tunnel roof Z 1490;
  tension lever = 2 x 15 mm S355 plates 80 wide, pivot on top (pin Ø25), cylinder at the bottom;
  wheel housings = 3 mm press-brake wrapper + back plate + hinged door (interlocked).
- **D-17 Blade-tension regulator (Phase 3, approved by the owner 2026-11-30):** manual self-relieving precision regulator (set per
  blade from the HMI table) behind check valve + 10 L reservoir replaces the proportional regulator
  of D-09: tension held on power / supply loss without electronics (26 min hold time); the PLC
  monitors it (1S1 window per blade). Release for blade change by a dual-pressure 5/2 valve
  (de-energised = TENSION) feeding 2 bar to the rod side.
- **D-18 Pneumatic supplier (choice delegated by the owner 2026-11-30):** Festo as single source
  (FENG guide units already in the CAD; MS6-SV-E safety valve with PL e data for SISTEMA; LRP
  precision regulator; VTUG terminal with VUVG valves; DSBG/DSBC cylinders). SMC = priced alternative
  in Phase 5. Not Festo: MQL unit, blow-off nozzles, 1S2 transducer and 1S3 safety switch
  (electrical supplier). Reference series per tag in `pneumatic_circuit.REFS`; final part numbers
  from the Festo configurator.
- **D-19 Control architecture (Phase 4):** S7-1200 F CPU 1215FC + 2 SM 1221 DI16, SM 1231 AI4,
  2 SM 1226 F-DI, 2 SM 1226 F-DQ; PROFINET / PROFIsafe; 2 x SINAMICS G120 CU240E-2 PN-F (telegram
  352 + 30; cutting PM240-2 18.5 kW HO with brake chopper, SS1 delay 10.8 s; feed 1.5 kW, STO);
  valve terminal 0Z4 on PROFINET; HMI 7". OB30 10 ms runs the whole standard program.
- **D-20 Guarding / safety functions (Phase 4):** SF-01 E-stop (4 stations, stop cat. 1), SF-02
  wheel-housing doors interlocked, SF-03 guard locking (power to unlock) released 21 s after STO
  (1.2 x worst-case run-down: SS1 10.8 s + motor brake 6.5 s from 22 m/s), SF-04 **new trip flap at
  the infeed tunnel lintel** (crushing between pallet and lintel; >= 82 mm travel after switching;
  in the CAD since Phase 5: TF-01 3 mm flap Z 1062-1198 hung on 2 safety hinge switches, infeed end
  wall TG-06 cut out to Z 1200, 140 mm free swing, 45 mm over the highest pallet), SF-05 blade
  break 1S3, SF-06 tension release 1V3 on an F-DQ only after STO +
  21 s. PL_r d (SF-05 c), preliminary verification PL d for all (PFHd 0.5-2.2e-7, limited by the
  drives' PL d). Unlock / release requests from the panel command a safe stop (STO) first.
- **D-21 Pallet detection and tracking (Phase 4):** laser height sensor at X -1.10 m on the centre
  line (presence > 30 mm with 150 mm gap bridging, height 100-165 mm check, length 0.70-1.30 m
  check), conveyor encoder 1024 ppr x4 on the idler sprocket; the tracked leading edge drives the
  entry feed and the hold-down rollers (lowered 80 mm past the axis, raised before the trailing
  edge with feed x stroke-time anticipation).

## 3c. Pneumatics (Phase 3, see `03_pneumatics/output/pneumatics_report.md`, Dwg FR-PN-001)

- Supply 6–8 bar -> 0Z1 lockable exhausting shut-off -> filter -> 0V0 5.5 bar -> 0S1 supply-low.
  Circuit 1 (tensioner) branches **upstream** of the redundant monitored safety exhaust valve 0V1;
  circuits 2–5 are behind 0V1 on valve terminal 0Z4 (2 pressure zones: hold-down 3.9 bar via 2V1,
  auxiliary 5.5 bar).
- Hold-down: one 5/3 exhaust-centre valve per roller (2 guided cylinders in parallel), meter-out
  flow controls, UP sensor per roller; exhausted = rollers rest on the pallet / bed.
- Sizing: peak 586 NL/min (1120 with FD-01), FAD 237 NL/min (317 with FD-01), valve QN hold-down
  >= 381 NL/min, FRL / 0V1 >= 2012 NL/min (G1/2), header DN15, tubes 8/6; 0V1 exhausts 4.3 L in
  ~1 s. 36 components (56 items), 36 I/O points (15 DI, 15 DO, 2 AI, 2 F-DI, 2 F-DO).
- Pneumatic safety functions (input for Phase 4 / risk assessment): PSF-1 safe exhaust of circuits
  2–5 by 0V1 (PL d, Cat. 3); PSF-2 tension monitoring + blade break (1S3 positive-opening on F-DI
  -> SS1); PSF-3 tension held during stopping (design measure); PSF-4 energy isolation 0Z1 / 1V6
  (lock-out).
- Tags per ISO 1219-2 (`<circuit><A|V|S|Z><n>`), identical in the drawing, BOM and I/O list.

## 3d. PLC automation and safety (Phase 4, see `04_plc_automation/output/plc_report.md`)

- Program in `04_plc_automation/src/*.scl` (TIA external sources); all parameters in the generated
  `DB_Params` (`plc_gen.py`), never typed in the SCL. Modes MANUAL / AUTO / BLADE CHANGE (key
  selector); states 0 / 10 warning / 20 run-up / 30 run / 35 feed hold / 36-37 jam / 40 cycle stop /
  50 blade stop / 90-91 fault.
- The SCL is executed by `scl_sim.py` in Python benches: the feed load control reproduces Phase 1
  (same dips / traction, capacity 243 / 206 / 135 pallets/h with the real gap ramps, x1.25:
  >= 93); 10 sequence scenarios pass (auto cycle, E-stop, jam, slip, tension lost, blade change,
  height fault, gap bridging, feed hold, manual jog).
- I/O: 26 DI, 7 DQ, 3 AI, 3 HSC, 9 F-DI pairs, 5 F-DQ, 14 valve coils on PROFINET; 25 alarms.
  Electrical tags IEC 81346-2 (-SF, -BG, -BF, -PF, -TA, -MA, -KF); pneumatic tags from Phase 3.

## 3b. Layout (Phase 2a, see `02_parametric_cad/output/layout_report.md`)

- Axes: X feed, Y across (band direction), Z up; origin floor / blade tooth line / centre line.
- Working height (conveyor top) Z 850; blade Z 872.85 (fixed); wheel axes Z 572.3, Y ±1120;
  upper strand cuts, return strand at Z 272 in a guard channel under the bed.
- Conveyor sprockets X -2700 / +2061; drive (feed gearmotor) at the outfeed end, right side.
- Tunnel guard X -1000 to +1325, roof Z 1490, opening 215 mm high: safety distances 1000 / 1291 mm
  (EN ISO 13857 >= 850). Hold-down rollers at X -700, -300, +300, +700 on a portal frame.
- Cutting motor inboard under the left (drive) wheel, V-belts behind the wheel; tension lever +
  Ø160 cylinder outboard of the right (idler) housing; electrical cabinet on the left side.
- Staging roller table in front of the infeed, outfeed roller table, frame-return roller table on
  the right side (Y 1750–2350), turnover-aid envelope at the outfeed (to detail in 2b).
- Envelope 7.7 x 4.4 x 2.0 m incl. tables and cabinet; estimated mass ≈ 2.9 t; moving bed
  603 kg (fed back into the sizing). Checks: 0 clashes (bed nominal / +17 / -13 mm), pallet
  sweep free, pusher margin 5.3 mm under the blade.

Saw capacity (nominal cutting energies, the line itself runs at <= 70 pallets/h): DLC-A EPAL
softwood 251, DLC-B 800x1200 hardwood + hardened nails 215, DLC-C oversized hardwood 141
pallets/h; with cutting energy x1.25 the minimum is 97 pallets/h.

## 3e. BOM and cost (Phase 5, see `05_bom_costing/output/cost_report.md`)

- 216 BOM lines; machine mass 2,843 kg. Estimate EUR 2026 net, +/-30 %:
  direct cost 65,136 EUR (make parts + fabrication + paint 10,967, mechanical COTS
  12,900, pneumatics 10,059, electrical / automation 16,390, labour 14,820 for
  320 h) + 10 % contingency = **manufacturing cost 71,650 EUR** (range
  50,155-93,145); indicative list price x1.45 = 103,892 EUR.
- One-off (not per machine) 9,600 EUR + notified body 8,000 EUR only if required (Phase 6).
  Options: FD-01 6,000-9,000 EUR, spare-parts kit ~1,000 EUR.

## 4. Open points and risks (carry into later phases)

1. Specific cutting energies are literature-based: run an instrumented cutting test (VFD power
   logging) before freezing the motor (DLC-C saw capacity 97–180 pallets/h for x1.25…x0.8).
2. **Band traction**, not power, limits the larger motors on DLC-C. Theoretical perfectly aligned
   nail rows (DLC-C top) exceed traction (105 %): relies on nail scatter + slip detection.
3. Flywheel mass/inertia (60 kg, I = 0.7 m r^2 each) to be confirmed with the supplier.
4. Free-strand vertical stiffness is only ~22 N/mm over 1.5 m: blade guides and cut-height
   accuracy (target ±1.5 mm) are critical in CAD.
5. Peak tight-side band stress ≈ 666 MPa (34x1.1): confirm blade fatigue life with the blade
   supplier; 27x0.9 gives lower bending stress.
6. Micro-mist must not reach the wheel tyres (traction with mu = 0.30 assumed).
7. V-belt count and SPB ratings are preliminary (supplier software).
8. Reference machine (owner's Alibaba example, "Sawmill-World"/"Neweek" type), reviewed from
   photos + video: same principle as FRANK but hand-fed into an exposed blade (not acceptable
   under 2023/1230), manual screw tension, no extraction, motor visually ~7.5–11 kW. Adopted:
   screw-jack height adjustment (D-12), chip hopper (D-13), side staging roller table.
9. Manual flipping between passes: manual-handling assessment (EN 1005-2, ISO 11228-1/-2) in the
   risk assessment; two-person handling for frames > 25 kg in the operator manual.
10. Extraction pressure loss and hood geometry to confirm in Phase 2 (hardwood dust OEL 2 mg/m3,
    Directive 2004/37/EC); wet pallets may need 28 m/s duct velocity (EN 12779).
11. Turnover flipper moved to future development FD-01 (owner decision 2026-11-30).
12. Phase 2b gives DXF flats, cut lists and turned-part profiles; dimensioned 2D production
    drawings with tolerances / weld symbols are still to do. Extraction hoses (housings ->
    manifold) and strip curtains are routed/fitted at installation.
13. Press-brake K-factor 0.33 with r_i = t is assumed: check against the shop's tooling and
    adjust `parts_lib.K_FACTOR` before cutting.
14. Pneumatics: valve QN and the exhaust QN of 0V1 (2500 NL/min ASSUMPTION) to confirm with the
    chosen supplier; tension-circuit leakage (0.5 NL/min) and hold-down stroke time (0.5 s) are
    ASSUMPTIONS to verify at commissioning; 1Z1 reservoir (10 L x 11 bar) under the simple pressure
    vessels Directive 2014/29/EU, supplied with its declaration.
15. Phase 4: final PL verification in SISTEMA with manufacturer data (component values in
    `frank_inputs.SAFETY_COMPONENTS` are typical); F-program to code in F-FBD; compile the SCL in
    TIA Portal (only executed in `scl_sim`); G120 telegram 352 layout to confirm with the firmware;
    CAD to add: infeed trip flap, encoder / wheel-target / height-sensor brackets.
16. With cutting energy x1.25 the minimum blade speed is 85.8 % of the set value, close to the stall
    threshold 85 %: lower `LOAD_CONTROL.jam_speed` to 0.80 if the cutting test confirms the energies.
17. Phase 5 prices are estimates (+/-30 %): get quotes for the 15 largest purchased items first
    (about half of the purchased cost); CE conformity route (internal control vs. notified body for a
    woodworking band saw, Regulation 2023/1230 Annex I) to settle in Phase 6.

## 5. Future developments (optional modules, foreseen by the manufacturer)

- **FD-01 Pneumatic turnover flipper ("book" type, 2 pages)** — not installed in the base machine
  (owner decision 2026-11-30). Concept: 2 hinged pages, each turned 90° by an ISO 15552 Ø125 x 200
  cylinder through a lever; frame slid onto page A at the outfeed, flipped, delivered towards the
  frame-return table. Preliminary cost estimate (±30 %): EUR 6,000–9,000 (fabrication
  2,000–3,000; pneumatics 1,200–1,800; sensors/wiring 400–700; safeguarding of the flipping zone
  PL d 1,200–2,000; engineering, PLC, CE file update 1,000–1,500).
  Provisions built into the base machine now: floor area X 3450–4950 / Y -800–1750 kept free
  (`layout_params.flipper_zone`, checked by `build_layout.py`); +80 NL/min air capacity
  (demand 0.24 -> 0.32 m3/min); 2 spare 5/3 positions on the valve terminal; 8 DI / 4 DO spare +
  1 safety input on the PLC; space in the cabinet; PLC program with an optional FD-01 module.
  CE: describe FD-01 as an optional module in the risk assessment and technical file from the
  start, so that fitting it later is a modification foreseen by the manufacturer and not a
  "substantial modification" (Regulation (EU) 2023/1230, Art. 3).

## 6. Phase status

- [x] Phase 1 — repository, environment, sizing calculations (`01_sizing_calculations/`) —
      reviewed and approved by the owner 2026-11-29
- [x] Phase 2 — parametric 3D CAD: 2a general layout approved 2026-11-29; 2b detailed make
      parts + DXF + cut lists approved 2026-11-30
- [x] Phase 3 — pneumatics: circuit, ISO 1219 diagram FR-PN-001, BOM, I/O list — approved by the
      owner 2026-11-30 (D-17 approved, supplier choice delegated: D-18)
- [x] Phase 4 — PLC automation and safety logic: SCL program, I/O list, hardware, safety functions,
      verification — approved by the owner 2026-11-30
- [ ] Phase 5 — BOM and costing + trip flap in the CAD: done (awaiting owner review)
- [ ] Phase 6 — CE documentation (Italian)
