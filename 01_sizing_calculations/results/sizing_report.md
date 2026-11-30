# FRANK - Phase 1 Sizing Report

Generated 2026-11-30 by `01_sizing_calculations/run_all.py`. All inputs: `frank_inputs.py` (values tagged ASSUMPTION must be confirmed). Process basis: manual machine, max 70 pallets/h, 2 passes per pallet (top deck, then bottom deck after flipping), pusher pitch 1422 mm, feed 2-15 m/min.

## 0. Process basis and manual handling

Owner decision (2026-11-29): manual machine, **max 70 pallets/h**, 2 passes per pallet (top deck with the pallet upside down, then bottom deck after flipping). Crew 2 operators: infeed (load, flip, re-feed) and outfeed (board and block sorting). Market reference for manual band-saw dismantlers: 50-75 pallets/h with one operator, 60-90 pallets/h with two.

| Item | Value |
|---|---|
| Pallet cycle at target rate | 51.4 s |
| Pass cycle (2 passes) | 25.7 s |
| Infeed handling moves | 2.3 /min (2 per pallet) |
| Required saw capacity | 70 x 1.25 = 87.5 pallets/h |
| Roller-table working height | 850 mm |

| DLC | Pallet mass [kg] | Mass / reference 25 kg | Handling requirement |
|---|---|---|---|
| DLC-A | 25.0 | 1.00 | slide on roller tables, no lifting from the floor; flip on a turnover aid |
| DLC-B | 38.0 | 1.52 | slide only (never lift); turnover aid mandatory |
| DLC-C | 75.0 | 3.00 | mechanical aid mandatory (lift table / vacuum lifter + turnover device) or 2 persons |

- At 2.3 moves/min over a shift the recommended mass for lifting falls well below the 25 kg reference: pallets must be slid, not lifted (roller tables at infeed and on the frame-return path, turnover aid between the passes).
- Formal assessment (EN 1005-2 / ISO 11228-1/-2) belongs to the risk assessment in 06_ce_documentation.

## 1. Blade, wheels and tension

Wheel centre distance C = 2240 mm (clear cutting width 1400 mm + 2 x 120 mm guide arms + D 600 mm). Blade length L = 2C + pi*D = **6365 mm**. Flexure rate at 18 m/s: 5.66 bends/s (20361 /h).

| Blade | A [mm2] | T strand min/nom/max [kN] | Carriage 2T nom [kN] | sigma_bend [MPa] | sigma_t+b [MPa] | D/t | Traction cap/wheel [kN] | k_vert [N/mm] | Elastic stretch [mm] |
|---|---|---|---|---|---|---|---|---|---|
| 27x0.9 | 24.3 | 4.25 / 5.10 / 5.83 | 10.2 | 309 | 519 | 667 | 4.48 | 13.6 | 6.49 |
| 34x1.1 | 37.4 | 6.54 / 8.23 / 8.98 | 16.5 | 377 | 597 | 545 | 7.23 | 21.9 | 6.80 |

- Tension stress range 175-240 MPa (bi-metal <= 1-1/4": 25-35 ksi), nominal 210-220 MPa.
- Traction (Euler-Eytelwein) with mu = 0.3 on PU tyre, wrap 180 deg: e^(mu*theta) = 2.57. Mist oil must be kept off the tyres (wipers + mist nozzle aiming), untyred cast iron (mu~0.15) would halve traction.
- D/t = 545 (1.1 mm) is acceptable for bi-metal bands (common practice D/t >= ~450-500); the 0.9 mm blade (D/t = 667) gives longer fatigue life.
- k_vert = 4T/L_guides: string stiffness of the cutting strand at mid-span (band bending stiffness about its weak axis is negligible).

## 2. Cutting head

### 2.1 Blade surface speed and belt reduction

Ø600 mm wheels, SPB V-belt drive Ø160/Ø400 mm -> **i = 2.50**. Nominal blade speed 18 m/s (3543 ft/min) -> wheel 573 rpm, motor 1432 rpm. Adjustable 10-22 m/s by VFD. Market reference: dismantlers run 11-21 m/s (2200-4200 ft/min) with 7.5-11 kW for softwood EPAL work.

### 2.2 Cutting loads per design load case (steady state at 15 m/min)

Design blade 34x1.1, kerf 1.7 mm, mean pitch 3.91 mm (5/8 TPI variable). Kerf placed fully in the stringer boards (top pass) / blocks (bottom pass). Design nail peaks = P95 of 100 Monte Carlo samples with sigma = 3 mm nail-position scatter along the feed.

| Pass | Nails | Wood segments | Wood area in kerf [dm2] | Peak nail chord nominal [mm] | Peak nail chord design [mm] | h [mm] | P_wood [kW] | P_nails [kW] | P_motor heaviest segment [kW] |
|---|---|---|---|---|---|---|---|---|---|
| DLC-A/top | 39 | 1 | 34.8 | 11.4 | 11.3 | 0.054 | 10.2 | 1.41 | 13.4 |
| DLC-A/bottom | 39 | 3 | 15.0 | 22.8 | 20.1 | 0.054 | 10.2 | 3.45 | 15.5 |
| DLC-B/top | 39 | 1 | 34.8 | 40.5 | 31.6 | 0.054 | 19.2 | 3.11 | 24.4 |
| DLC-B/bottom | 39 | 3 | 15.0 | 27.0 | 24.8 | 0.054 | 19.2 | 7.65 | 29.2 |
| DLC-C/top | 84 | 1 | 69.6 | 54.0 | 41.8 | 0.054 | 25.5 | 4.47 | 32.5 |
| DLC-C/bottom | 60 | 3 | 25.2 | 36.0 | 30.1 | 0.054 | 25.5 | 8.80 | 37.0 |

- Wood cutting dominates the mean power; nails dominate the PEAKS (15-40 ms impulses absorbed by the flywheels).
- Top-deck pass: one segment over the full stringer-board length. Bottom pass: one segment per block row with free gaps in between (load steps every row).

### 2.3 Cutting-motor selection (closed-loop simulation)

Target line rate **70 pallets/h** (manual handling, 2 operators). Every candidate is simulated pass by pass with the PLC load controller in the loop (PT1 0.15 s, ramps -1.0/+0.15 m/s2, load learning with feed cap x1.3, pre-stall guard at 8 % filtered blade-speed drop). Per motor the PLC setpoint is tuned (highest of 100, 90, 80, 70 % P_n that passes all criteria) together with the entry feed (highest grid value passing C3 together with the next lower one). Criteria: C2 saw capacity >= 70 x 1.25 = 87.5 pallets/h for every DLC; C3 design nail peaks: blade-speed dip <= 10 % and band force <= traction capacity / 1.2 on both wheels; C4 RMS power over the pallet cycle <= P_n; C5 robustness with cutting energy x1.25: capacity >= 70 pallets/h, no stall, no band slip.

| Motor | PLC setpoint | Entry feed [m/min] | Capacity A | Capacity B | Capacity C | C3 max speed dip | C3 max traction util. | C4 max RMS/P_n | C5 min capacity @x1.25 | Result |
|---|---|---|---|---|---|---|---|---|---|---|
| 7.5 kW IEC 132M | - | none | - | - | - | - | - | - | - | fail (no admissible entry feed) |
| 11 kW IEC 160M | - | none | - | - | - | - | - | - | - | fail (no admissible entry feed) |
| 15 kW IEC 160L | 70 % | 5 | 196 | 123 | 75 | 9.7 % | 37 % | 67 % | 63 (fail) | fail |
| 18.5 kW IEC 180M | 100 % | 8 | 251 | 215 | 141 | 9.9 % | 61 % | 82 % | 97 | PASS |
| 22 kW IEC 180L | 100 % | 12 | 275 | 263 | 187 | 10.0 % | 71 % | 82 % | 127 | PASS |
| 30 kW IEC 200L | 70 % | 14 | 282 | 255 | 161 | 7.6 % | 82 % | 58 % | 117 (fail) | fail |

**Selected cutting motor: 18.5 kW, 4-pole IE3, IEC 180M, 1475 rpm, I_n = 35.0 A @ 400 V, T_n = 120 Nm, on a heavy-duty VFD (150 % / 60 s) with brake chopper.** PLC setpoint 100 % P_n, entry feed 8 m/min. The motor size is governed by the nail-impact dynamics of hardwood pallets with hardened nails (flywheel energy vs. motor headroom), not by the line rate: heavier flywheels (to be confirmed with the supplier) would allow the next smaller motor.

### 2.4 Operating points with the selected motor

| Pass | Steady feed heaviest segment [m/min] | Mean feed (sim) [m/min] | Min feed (sim) [m/min] | P_motor mean [kW] | P_motor RMS [kW] | F_c mean [N] | F_feed mean [N] | t_pass [s] |
|---|---|---|---|---|---|---|---|---|
| DLC-A/top | 15.0 | 11.9 | 8.00 | 11.5 | 11.8 | 547 | 300 | 6.51 |
| DLC-A/bottom | 15.0 | 12.3 | 8.00 | 6.45 | 9.39 | 283 | 169 | 6.40 |
| DLC-B/top | 9.87 | 9.02 | 8.00 | 17.4 | 17.9 | 868 | 482 | 7.81 |
| DLC-B/bottom | 7.64 | 10.1 | 8.00 | 9.99 | 14.6 | 489 | 297 | 7.25 |
| DLC-C/top | 6.47 | 6.34 | 4.76 | 18.0 | 18.6 | 913 | 509 | 12.2 |
| DLC-C/bottom | 5.39 | 7.36 | 4.78 | 9.11 | 13.8 | 432 | 259 | 10.7 |

| DLC | Saw capacity [pallets/h] | Required | RMS motor power [kW] | RMS / P_n | Cutting energy [kWh/pallet] |
|---|---|---|---|---|---|
| DLC-A | 251 | 87.5 | 7.96 | 43 % | 0.020 |
| DLC-B | 215 | 87.5 | 12.8 | 69 % | 0.039 |
| DLC-C | 141 | 87.5 | 15.1 | 82 % | 0.082 |

Saw capacity = pallets/h the saw could cut with 90 % of the pusher slots loaded. The line runs at <= 70 pallets/h, set by manual handling (section 0), so the saw is never the bottleneck.

### 2.5 Nail-impact dynamics (design peaks, flywheels + VFD speed loop + feed control)

Inertia at wheel shaft: wheel 3.78 kg m2 each; drive side J_A = 5.25, idler J_B = 3.78, total 9.04 kg m2 (1.45 kg m2 at motor shaft). Kinetic energy at 18 m/s: 16.3 kJ.

| Pass | P_cut peak [kW] | F_c peak [kN] | Speed dip [%] | Motor torque peak [% T_n] | Band force A [kN] | Band force B [kN] | Traction util. [%] | Feed thrust peak [kN] |
|---|---|---|---|---|---|---|---|---|
| DLC-A/top | 39.1 | 2.18 | 1.36 | 95.4 | 1.64 | 0.616 | 22.6 | 1.73 |
| DLC-A/bottom | 51.5 | 2.89 | 3.04 | 124 | 2.14 | 0.826 | 29.6 | 2.37 |
| DLC-B/top | 109 | 6.23 | 6.82 | 150 | 4.26 | 2.03 | 59.0 | 5.28 |
| DLC-B/bottom | 74.0 | 4.22 | 6.24 | 150 | 3.09 | 1.19 | 42.8 | 3.52 |
| DLC-C/top | 111 | 6.49 | 9.95 | 150 | 4.41 | 2.14 | 61.0 | 5.48 |
| DLC-C/bottom | 90.4 | 5.31 | 8.83 | 150 | 3.73 | 1.65 | 51.6 | 4.40 |

Upper bound - nominal nail positions without scatter (rows exactly parallel to the blade):

| Pass | F_c peak [kN] | Speed dip [%] | Traction util. [%] | Result |
|---|---|---|---|---|
| DLC-A/top | 2.19 | 2.24 | 22.8 | no slip |
| DLC-A/bottom | 3.87 | 3.38 | 37.5 | no slip |
| DLC-B/top | 8.85 | 8.34 | 80.1 | no slip |
| DLC-B/bottom | 7.35 | 8.54 | 68.0 | no slip |
| DLC-C/top | 12.0 | 12.0 | 105 | SLIP |
| DLC-C/bottom | 8.41 | 12.7 | 76.5 | no slip |

- Peak powers of 50-250 kW last 15-40 ms per nail row: they come from the flywheel kinetic energy while the VFD holds its current limit.
- Traction utilisation = max band force on one wheel / Euler capacity at nominal tension.

### 2.6 Entry feed speed (PLC parameter)

C3 result of all passes versus the entry feed: 2, 3, 4, 5, 6, 7, 8, 9 (fail), 10 (fail), 11 (fail), 12 (fail), 13 (fail), 14 (fail), 15 (fail) m/min. Parameter set to **8 m/min** for the first 150 mm of every pass (pallet class unknown to the PLC).

### 2.7 Start-up, braking, belts, VFD

| Item | Value | Note |
|---|---|---|
| Run-up time 0 -> 18 m/s | 1.9 s | at 100 % T_n; set VFD ramp ~15 s (belt life) |
| Unbraked run-down (friction only) | ~27 s | > 10 s -> braking required |
| SS1 braking time target | 8 s | EN ISO 19085-1 / EN 1807-1 practice: <= 10 s |
| Kinetic energy per stop | 16.3 kJ |  |
| Braking resistor peak / mean power | 4.1 / 2.0 kW | VFD brake chopper + resistor |
| Spring-applied motor brake torque | >= 41 Nm | fail-safe stop on power loss within 8 s (SF 1.5) |
| VFD frequency at 10 / 18 / 22 m/s | 27.0 / 48.6 / 59.3 Hz | 22 m/s in field weakening |
| V-belts | 4 x SPB, v = 12.0 m/s | preliminary - verify with belt-supplier software |

### 2.8 PLC load-control parameters (input for /04_plc_automation)

| Parameter | Value |
|---|---|
| Feedback signal | cutting-VFD active power / torque via PROFINET (preferred to raw current: magnetising current masks light loads); current as fallback |
| Setpoint | 100 % P_n = 18.5 kW (≈ I_n 35 A) |
| Filter | PT1 0.15 s |
| Controller | integral, 0.2 m/s2 per unit power error, feed 2-15 m/min, ramps -1.0 / +0.15 m/s2 |
| Entry | 8 m/min for the first 150 mm (admissible up to 8 m/min) |
| Load learning | in cut (instantaneous cutting power > 30 % of setpoint) for > 0.3 s: severity c = P_cut,f / v_f^0.7 -> v_sust = ((P_set-P_idle)/c)^(1/0.7); feed cap 1.3 x v_sust held across block gaps, reset per pass |
| Pre-stall guard | filtered blade speed < 92 % -> feed deceleration at -1.0 m/s2 (active also during entry) |
| Overload warning | > 120 % P_n for 2 s -> feed to minimum |
| Jam / stall | > 145 % P_n for 0.5 s OR blade speed < 85 % -> feed stop + reverse 50 mm |
| Band slip / breakage | speed sensors on both wheels, deviation > 3 % -> blade stop |

### 2.9 Sensitivity to the specific cutting energy (selected motor)

| k_wood & k_nail | Capacity A | Capacity B | Capacity C | Max speed dip | Max traction util. |
|---|---|---|---|---|---|
| x0.80 | 252 | 241 | 180 | 7.3 % | 58 % |
| x1.00 | 251 | 215 | 141 | 9.9 % | 61 % |
| x1.25 | 249 | 182 | 97 | 14.2 % | 64 % |

### Blade checks under cutting load (design blade 34x1.1)

| Check | Value | Note |
|---|---|---|
| In-plane back-bow at mid-span | 4.0 mm | avg thrust 509 N spread over guide span 1.50 m |
| Vertical deflection at mid-span | 1.25 mm | F_v,net = 0.03 x F_c,avg = 27 N (tooth-set asymmetry) |
| Vertical force for 1 mm deflection | 22 N | string stiffness 4T/L |
| Peak tight-side stress at drive wheel | 656 MPa | tension + bending + design band-force peak |

- Back-bow of a few mm is tolerated by the back-up rollers of the guides; it is in the blade plane and does not change cut height. Sharp blades keep it low.
- Vertical stiffness of the 1.5 m free strand is low (string effect only): cut-height accuracy relies on nominal tension, guides close to the pallet edges, symmetric tooth set and the kerf itself guiding the band between deck board and stringer. Target +/-1.5 mm; a blade-height laser check at the outfeed is recommended for the PLC (dull-blade alarm).

## 3. Pneumatic cylinders and air consumption

### 3.1 Blade tensioner

Constant-force pneumatic tension on the idler-wheel carriage (linear guides). Carriage force = 2T: 8.5 kN (27x0.9 @ 175 MPa) to 18.0 kN (34x1.1 @ 240 MPa). Carriage stroke = blade-change slack 20 + stretch/2 3.7 + length tol. 5 + thermal/2 1.5 + margin 10 = **40 mm**. Pressure limit for sizing 4.5 bar (line min 6.0 bar).

| Lever | Smallest bore/rod | Cyl. stroke [mm] | F_cyl max [kN] | p @ max tension [bar] | p @ min tension [bar] | Status |
|---|---|---|---|---|---|---|
| direct | Ø250/50 | 50 | 18.0 | 3.85 | 1.82 | ok |
| 1:2 | Ø200/40 | 100 | 9.25 | 3.10 | 1.47 | ok |
| 1:2.5 | Ø160/40 | 125 | 7.40 | 3.88 | 1.84 | ok |
| 1:3 | Ø160/40 | 125 | 6.17 | 3.23 | 1.53 | ok |

**Selected: ISO 15552 Ø160/40 x 125 mm, lever 1:2.5** (smallest bore within the pressure limit). Precision regulator setpoints (manual self-relieving precision regulator, set per blade from the table shown on the HMI; D-17 replaces the proportional regulator):

| Blade | Tension stress | F_cyl [kN] | p_set [bar] |
|---|---|---|---|
| 27x0.9 | min 175 MPa | 3.51 | 1.84 |
| 27x0.9 | nom 210 MPa | 4.21 | 2.20 |
| 27x0.9 | max 240 MPa | 4.81 | 2.52 |
| 34x1.1 | min 175 MPa | 5.40 | 2.83 |
| 34x1.1 | nom 220 MPa | 6.79 | 3.55 |
| 34x1.1 | max 240 MPa | 7.40 | 3.88 |

- Dedicated 10 L reservoir behind a check valve: with supply lost, a 5 mm carriage movement changes tension by 2.2 % (isothermal) - tension is held during the SS1 stop.
- Analogue pressure transducer (tension monitoring, start interlock) + carriage position sensor (blade-break detection) feed the safety logic.
- Blade break: carriage runs to its cushioned end stop; one-way flow control limits speed.

### 3.2 Hold-down pressure rollers

4 PU-coated rollers Ø150 mm (2 before, 2 after the blade), 2 cylinders each on guided arms. Rollers are lifted by the PLC before the pallet arrives (height measured at infeed) and lowered once the leading edge is underneath: no impact, no wedge-up.

| Requirement per roller (near blade) | Force [N] |
|---|---|
| R1 vertical cutting force: SF 1.5 x 0.25 x F_c,peak 6486 N / 2 | 1216 |
| R2 lateral drag (50 % by friction): SF x 0.5 x F_c,avg 913 N / (mu_top+mu_bot) / 2 | 527 |
| R3 practical minimum (warped boards, vibration) | 400 |
| Required roller force (max) | 1216 |
| Roller + arm weight (35 kg) contributes | 343 |
| Required force per cylinder | 436 |

**Selected: 8 x ISO 15552 Ø40/16 x 125 mm.** Required stroke 100 mm (pallet height 100-165 mm + clearances). Operating pressure 3.9 bar (adjustable up to 4.5 bar -> 1361 N per roller); lift force 428 N per cylinder vs. 172 N weight share.

### 3.3 Compressed-air consumption

| Consumer | NL/min | Basis |
|---|---|---|
| Hold-down cylinders | 44.0 | 8 cyl., 1 double stroke/pass, 175 passes/h (target x margin), 4.5 bar, dead volume x1.2 |
| Micro-mist blade lubrication | 120 | 2 nozzles x 60 NL/min |
| Chip blow-off (wheel tyres / guides) | 50.0 | 50 % duty |
| Blade tensioner | 1.77 | 4 strokes/h (blade changes, start-ups) |
| Total incl. leakage | 237 | x1.1 |

Provision for the future turnover flipper FD-01 (not installed): 2 x ISO 15552 Ø125 x 200, 1 flip per pallet -> +80 NL/min; with FD-01 the demand becomes 0.32 m3/min. Keep 2 spare valve positions on the valve terminal.

Air demand ≈ **0.24 m3/min FAD** -> ~1.5 kW of compressor power at 7-8 bar (existing workshop line 6-8 bar).

## 4. Feed conveyor and gearmotor

### 4.1 Kinematics and reduction ratio

| Item | Value |
|---|---|
| Chain / sprocket | ISO 606 16B-1, z = 17, pitch Ø 138.2 mm |
| Sprocket speed at 15 m/min | 34.5 rpm |
| Gear ratio required / selected | 41.7 / **40** (helical-bevel) |
| Feed at 50 Hz | 15.63 m/min |
| VFD frequency 2 / 15 m/min | 6.4 / 48.0 Hz |
| Pusher pitch | 1422 mm (56 links), 7 pushers/strand |
| Lower conveyor | 392 links/strand, sprocket centres 4761 mm |
| Outfeed (frame) conveyor | none: after the cut the frame rests on the released deck boards, which the lower chains carry out (outfeed hold-down rollers keep it in place) |

### 4.2 Feed forces (top-deck pass at controlled feed)

| DLC | Feed [m/min] | Chains [N] | Pallets [N] | Hold-down [N] | Side guide [N] | Cutting thrust [N] | Continuous [N] | Break-away [N] | Design peak [N] |
|---|---|---|---|---|---|---|---|---|---|
| DLC-A | 11.9 | 105 | 196 | 1089 | 82.0 | 300 | 1772 | 2267 | 3845 |
| DLC-B | 9.02 | 105 | 298 | 1089 | 130 | 482 | 2105 | 2655 | 6900 |
| DLC-C | 6.34 | 105 | 589 | 1089 | 137 | 509 | 2429 | 3141 | 7403 |

### 4.3 Feed gearmotor selection

Checks: continuous torque at controlled feed within the self-ventilated thermal derating at that VFD frequency; break-away start under load and design nail-peak torque within 150 % VFD overload; power at 15 m/min (DLC-A).

| Motor | T_out,n [Nm] | Continuous | Start | Peak | Power | Result |
|---|---|---|---|---|---|---|
| 0.75 kW IEC 80M | 188 | fail | ok | fail | ok | fail |
| 1.1 kW IEC 90S | 274 | ok | ok | fail | ok | fail |
| 1.5 kW IEC 90L | 374 | ok | ok | ok | ok | PASS |
| 2.2 kW IEC 100L | 545 | ok | ok | ok | ok | PASS |
| 3 kW IEC 100L | 743 | ok | ok | ok | ok | PASS |
| 4 kW IEC 112M | 987 | ok | ok | ok | ok | PASS |

**Selected feed gearmotor: 1.5 kW 4-pole IE3 (IEC 90L), helical-bevel i = 40, n_out = 36.0 rpm @ 50 Hz, T_out,n = 374 Nm; gearbox rated M_a >= 561 Nm (f_B 1.5); hollow shaft + shrink disc on the drive-sprocket shaft; VFD with sensorless vector control.**

| Chain check (per strand, share 0.6) | Force [kN] | SF | Required |
|---|---|---|---|
| Design nail peak | 4.44 | 13.5 | 7.00 |
| Jam at VFD torque limit (pusher design force) | 4.63 | 13.0 | 3.00 |

## 5. Bed height adjustment and extraction

### 5.1 Conveyor-bed height adjustment (blade fixed)

| Item | Value | Note |
|---|---|---|
| Required stroke | 30 mm | deck boards 15-25 mm + 2 x 10 mm |
| Screw jacks | 6 x Tr 30x6, chain-synchronised | self-locking |
| Lead angle / friction angle | 4.0 / 5.7 deg | self-locking if lead < friction - OK |
| Max load per jack | 3.57 kN | bed 600 kg + pallets + hold-down 5.4 kN, uneven x1.5 |
| Core stress | 8.6 MPa | negligible |
| Torque on the 4 screws (empty, rollers up) | 18.7 Nm | eta 0.3 |
| Handwheel reduction / force | 1:2 / 66 N | Ø300 mm, limit 100 N |
| Handwheel turns per mm | 0.33 | with digital position indicator + clamp |

### 5.2 Chip and dust extraction (branch design)

| Branch | Airflow | Spigot | Velocity |
|---|---|---|---|
| exit housing | 900 m3/h | Ø120 mm | 22.1 m/s |
| hopper | 900 m3/h | Ø120 mm | 22.1 m/s |
| idler housing | 378 m3/h | Ø80 mm | 20.9 m/s |
| **manifold outlet** | **2178 m3/h** | Ø180 mm | 23.8 m/s |

- Conveying velocity >= 20 m/s in every branch (EN 12779, dry chips); wet pallets may need 28 m/s.
- Band-exit side = drive-wheel housing: the band carries the chips there; brush + bottom spigot.
- Pressure loss on the machine ~1200 Pa (to confirm); dedicated fan, if no central system: ~2.5 kW at 2500 Pa.
- Hardwood dust (oak/beech) is carcinogenic, EU occupational limit 2 mg/m3: blade start interlocked with extraction airflow.

## 6. Summary of Phase 1 selections

| Item | Selection / result |
|---|---|
| Blade | M42 bi-metal 34x1.1 mm (also 27x0.9), 5/8 TPI variable, L = 6365 mm |
| Blade speed | 18 m/s nominal, 10-22 m/s via VFD |
| Wheels | Ø600 mm, centre distance 2240 mm, 573 rpm |
| Cutting motor | 18.5 kW 4-pole IE3 IEC 180M, T_n 120 Nm, VFD heavy duty |
| Cutting reduction | SPB Ø160/Ø400, i = 2.50, 4 belts |
| Motor brake | spring-applied, >= 41 Nm; SS1 8 s |
| Line rate | max 70 pallets/h (manual handling, 2 operators) |
| Saw capacity | DLC-A: 251, DLC-B: 215, DLC-C: 141 pallets/h |
| PLC entry feed | 8 m/min for the first 150 mm |
| Feed gearmotor | 1.5 kW 4-pole, helical-bevel i = 40, T_out,n 374 Nm, gearbox >= 561 Nm |
| Feed reduction | motor 1440 rpm -> i 40 -> sprocket z17 16B Ø138.2; 2-15 m/min = 6.4-48.0 Hz |
| Tension cylinder | ISO 15552 Ø160/40 x 125, lever 1:2.5, 1.8-3.9 bar |
| Hold-down cylinders | 8 x ISO 15552 Ø40/16 x 125, 3.9 bar operating |
| Air demand | 0.24 m3/min FAD |
| Bed height adjustment | 6 x Tr 30x6, stroke 30 mm, handwheel 1:2 (66 N) |
| Extraction | 2178 m3/h, outlet Ø180 mm |

## 7. Pallet component separation (redesign audit)

Topology check (`calc_separation.py`): components = top deck boards T, stringer boards S, blocks B, bottom deck boards D; nails from the pallet model. Each pass severs the nails of its cut plane only; the nail shanks that continue from the stringer board into the blocks keep S and B joined until a cut at the S | B interface.

| DLC | Sequence | Components | Pieces out | Deck boards free | Still joined |
|---|---|---|---|---|---|
| DLC-A | 2 passes (top, bottom) | 20 | 11 | 8/8 | B11+B21+B31+S1; B12+B22+B32+S2; B13+B23+B33+S3 |
| DLC-A | 3 passes (top, bottom, core) | 20 | 20 | 8/8 | none |
| DLC-B | 2 passes (top, bottom) | 20 | 11 | 8/8 | B11+B21+B31+S1; B12+B22+B32+S2; B13+B23+B33+S3 |
| DLC-B | 3 passes (top, bottom, core) | 20 | 20 | 8/8 | none |
| DLC-C | 2 passes (top, bottom) | 26 | 14 | 10/10 | B11+B21+B31+S1; B12+B22+B32+S2; B13+B23+B33+S3; B14+B24+B34+S4 |
| DLC-C | 3 passes (top, bottom, core) | 26 | 26 | 10/10 | none |

- Two passes free every deck board (top and bottom) but leave one stringer-block stick per stringer line (stringer board + its blocks joined by the top-deck nail shanks).
- Full separation of stringer boards and blocks needs a third cut at the stringer | block interface (or another operation); it adds handling per pallet and must be counted in the line throughput.
- Recovered deck boards keep the nail stubs cut flush with the kerf (count per board in the results); the kerf lies in the stringer board / block, so the boards themselves are not scored.
