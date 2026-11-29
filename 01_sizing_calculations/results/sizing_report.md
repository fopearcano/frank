# FRANK - Phase 1 Sizing Report

Generated 2026-11-29 by `01_sizing_calculations/run_all.py`. All inputs: `frank_inputs.py` (values tagged ASSUMPTION must be confirmed). Process basis: 2 passes per pallet (top deck, then bottom deck after flipping), pusher pitch 1422 mm, operator utilisation 90 %, feed 2-15 m/min.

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

Every candidate is simulated pass by pass with the PLC load controller in the loop (setpoint 100 % P_n, entry feed 12 m/min for 150 mm, PT1 0.15 s, ramps -1.0/+0.15 m/s2, load learning with feed cap x1.3, pre-stall guard at 8 % filtered blade-speed drop). Criteria: C1 DLC-A sustains 15 m/min; C2 DLC-A >= 200, DLC-B >= 200, DLC-C >= 180 pallets/h; C3 design nail peaks: blade-speed dip <= 10 % and band force <= traction capacity / 1.2 on both wheels; C4 RMS power over the pallet cycle <= P_n.

| Motor | C1 P(A,15m/min)/P_n | pph A | pph B | pph C | C3 max speed dip | C3 max traction util. | C4 max RMS/P_n | Result |
|---|---|---|---|---|---|---|---|---|
| 7.5 kW IEC 132M | 207 % | 165 | 86 | 53 | 34.8 % | 60 % | 95 % | fail |
| 11 kW IEC 160M | 141 % | 252 | 114 | 72 | 26.9 % | 63 % | 84 % | fail |
| 15 kW IEC 160L | 103 % | 274 | 179 | 101 | 18.5 % | 64 % | 80 % | fail |
| 18.5 kW IEC 180M | 84 % | 275 | 241 | 135 | 12.6 % | 67 % | 79 % | fail |
| 22 kW IEC 180L | 70 % | 275 | 263 | 187 | 10.0 % | 71 % | 82 % | PASS |
| 30 kW IEC 200L | 52 % | 276 | 275 | 260 | 7.3 % | 100 % | 77 % | fail |

**Selected cutting motor: 22 kW, 4-pole IE3, IEC 180L, 1475 rpm, I_n = 41.5 A @ 400 V, T_n = 142 Nm, on a heavy-duty VFD (150 % / 60 s) with brake chopper.**

### 2.4 Operating points with the selected motor

| Pass | Steady feed heaviest segment [m/min] | Mean feed (sim) [m/min] | Min feed (sim) [m/min] | P_motor mean [kW] | P_motor RMS [kW] | F_c mean [N] | F_feed mean [N] | t_pass [s] |
|---|---|---|---|---|---|---|---|---|
| DLC-A/top | 15.0 | 14.1 | 12.0 | 12.8 | 13.0 | 619 | 339 | 5.89 |
| DLC-A/bottom | 15.0 | 14.2 | 12.0 | 7.05 | 10.2 | 314 | 188 | 5.87 |
| DLC-B/top | 12.8 | 12.4 | 11.9 | 21.4 | 22.0 | 1087 | 605 | 6.37 |
| DLC-B/bottom | 9.90 | 13.9 | 12.0 | 12.0 | 17.8 | 613 | 373 | 5.94 |
| DLC-C/top | 8.41 | 8.17 | 6.80 | 21.3 | 22.0 | 1094 | 610 | 9.70 |
| DLC-C/bottom | 6.99 | 10.7 | 6.98 | 11.3 | 17.2 | 565 | 340 | 7.61 |

| DLC | Throughput [pallets/h] | Required | RMS motor power [kW] | RMS / P_n | Cutting energy [kWh/pallet] |
|---|---|---|---|---|---|
| DLC-A | 275 | 200 | 8.47 | 39 % | 0.019 |
| DLC-B | 263 | 200 | 14.8 | 67 % | 0.035 |
| DLC-C | 187 | 180 | 18.1 | 82 % | 0.073 |

### 2.5 Nail-impact dynamics (design peaks, flywheels + VFD speed loop + feed control)

Inertia at wheel shaft: wheel 3.78 kg m2 each; drive side J_A = 5.44, idler J_B = 3.78, total 9.22 kg m2 (1.48 kg m2 at motor shaft). Kinetic energy at 18 m/s: 16.6 kJ.

| Pass | P_cut peak [kW] | F_c peak [kN] | Speed dip [%] | Motor torque peak [% T_n] | Band force A [kN] | Band force B [kN] | Traction util. [%] | Feed thrust peak [kN] |
|---|---|---|---|---|---|---|---|---|
| DLC-A/top | 39.1 | 2.18 | 1.67 | 83.3 | 1.66 | 0.598 | 22.9 | 1.73 |
| DLC-A/bottom | 52.0 | 2.92 | 2.72 | 109 | 2.17 | 0.847 | 30.0 | 2.44 |
| DLC-B/top | 131 | 7.45 | 6.24 | 150 | 5.14 | 2.38 | 71.1 | 6.31 |
| DLC-B/bottom | 99.8 | 5.72 | 6.11 | 150 | 4.11 | 1.67 | 56.9 | 4.77 |
| DLC-C/top | 128 | 7.46 | 9.95 | 150 | 5.14 | 2.38 | 71.1 | 6.31 |
| DLC-C/bottom | 122 | 7.19 | 9.41 | 150 | 4.98 | 2.27 | 68.9 | 5.96 |

Upper bound - nominal nail positions without scatter (rows exactly parallel to the blade):

| Pass | F_c peak [kN] | Speed dip [%] | Traction util. [%] | Result |
|---|---|---|---|---|
| DLC-A/top | 2.19 | 2.01 | 23.0 | no slip |
| DLC-A/bottom | 3.86 | 3.11 | 37.9 | no slip |
| DLC-B/top | 9.32 | 7.69 | 86.3 | no slip |
| DLC-B/bottom | 7.33 | 6.72 | 70.0 | no slip |
| DLC-C/top | 11.9 | 10.9 | 108 | SLIP |
| DLC-C/bottom | 8.76 | 10.0 | 81.7 | no slip |

- Peak powers of 50-250 kW last 15-40 ms per nail row: they come from the flywheel kinetic energy while the VFD holds its current limit.
- Traction utilisation = max band force on one wheel / Euler capacity at nominal tension.

### 2.6 Entry feed speed (PLC parameter)

C3 result of all passes versus the entry feed: 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 (fail), 14 (fail), 15 (fail) m/min. Parameter set to **12 m/min** for the first 150 mm of every pass (pallet class unknown to the PLC).

### 2.7 Start-up, braking, belts, VFD

| Item | Value | Note |
|---|---|---|
| Run-up time 0 -> 18 m/s | 1.7 s | at 100 % T_n; set VFD ramp ~15 s (belt life) |
| Unbraked run-down (friction only) | ~28 s | > 10 s -> braking required |
| SS1 braking time target | 8 s | EN ISO 19085-1 / EN 1807-1 practice: <= 10 s |
| Kinetic energy per stop | 16.6 kJ |  |
| Braking resistor peak / mean power | 4.2 / 2.1 kW | VFD brake chopper + resistor |
| Spring-applied motor brake torque | >= 42 Nm | fail-safe stop on power loss within 8 s (SF 1.5) |
| VFD frequency at 10 / 18 / 22 m/s | 27.0 / 48.6 / 59.3 Hz | 22 m/s in field weakening |
| V-belts | 5 x SPB, v = 12.0 m/s | preliminary - verify with belt-supplier software |

### 2.8 PLC load-control parameters (input for /04_plc_automation)

| Parameter | Value |
|---|---|
| Feedback signal | cutting-VFD active power / torque via PROFINET (preferred to raw current: magnetising current masks light loads); current as fallback |
| Setpoint | 100 % P_n = 22 kW (≈ I_n 42 A) |
| Filter | PT1 0.15 s |
| Controller | integral, 0.2 m/s2 per unit power error, feed 2-15 m/min, ramps -1.0 / +0.15 m/s2 |
| Entry | 12 m/min for the first 150 mm (admissible up to 12 m/min) |
| Load learning | in cut (instantaneous cutting power > 30 % of setpoint) for > 0.3 s: severity c = P_cut,f / v_f^0.7 -> v_sust = ((P_set-P_idle)/c)^(1/0.7); feed cap 1.3 x v_sust held across block gaps, reset per pass |
| Pre-stall guard | filtered blade speed < 92 % -> feed deceleration at -1.0 m/s2 (active also during entry) |
| Overload warning | > 120 % P_n for 2 s -> feed to minimum |
| Jam / stall | > 145 % P_n for 0.5 s OR blade speed < 85 % -> feed stop + reverse 50 mm |
| Band slip / breakage | speed sensors on both wheels, deviation > 3 % -> SS1 |

### 2.9 Sensitivity to the specific cutting energy (selected motor)

| k_wood & k_nail | pph A | pph B | pph C | Max speed dip | Max traction util. |
|---|---|---|---|---|---|
| x0.80 | 276 | 274 | 239 | 6.8 % | 70 % |
| x1.00 | 275 | 263 | 187 | 10.0 % | 71 % |
| x1.25 | 275 | 223 | 127 | 15.5 % | 85 % |

### Blade checks under cutting load (design blade 34x1.1)

| Check | Value | Note |
|---|---|---|
| In-plane back-bow at mid-span | 4.8 mm | avg thrust 610 N spread over guide span 1.50 m |
| Vertical deflection at mid-span | 1.50 mm | F_v,net = 0.03 x F_c,avg = 33 N (tooth-set asymmetry) |
| Vertical force for 1 mm deflection | 22 N | string stiffness 4T/L |
| Peak tight-side stress at drive wheel | 666 MPa | tension + bending + design band-force peak |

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

**Selected: ISO 15552 Ø160/40 x 125 mm, lever 1:2.5** (smallest bore within the pressure limit). Precision regulator setpoints (proportional regulator, 0-10 V from PLC):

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
| R1 vertical cutting force: SF 1.5 x 0.25 x F_c,peak 7456 N / 2 | 1398 |
| R2 lateral drag (50 % by friction): SF x 0.5 x F_c,avg 1094 N / (mu_top+mu_bot) / 2 | 631 |
| R3 practical minimum (warped boards, vibration) | 400 |
| Required roller force (max) | 1398 |
| Roller + arm weight (35 kg) contributes | 343 |
| Required force per cylinder | 527 |

**Selected: 8 x ISO 15552 Ø50/20 x 125 mm.** Required stroke 100 mm (pallet height 100-165 mm + clearances). Operating pressure 3.0 bar (adjustable up to 4.5 bar -> 1934 N per roller); lift force 668 N per cylinder vs. 172 N weight share.

### 3.3 Compressed-air consumption

| Consumer | NL/min | Basis |
|---|---|---|
| Hold-down cylinders | 224 | 8 cyl., 1 double stroke/pass, 569 passes/h max, 4.5 bar, dead volume x1.2 |
| Micro-mist blade lubrication | 120 | 2 nozzles x 60 NL/min |
| Chip blow-off (wheel tyres / guides) | 50.0 | 50 % duty |
| Blade tensioner | 1.77 | 4 strokes/h (blade changes, start-ups) |
| Total incl. leakage | 435 | x1.1 |

Air demand ≈ **0.44 m3/min FAD** -> ~2.8 kW of compressor power at 7-8 bar (existing workshop line 6-8 bar).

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
| Outfeed (frame) conveyor | 2 strands, 2500 mm, 1:1 chain-coupled, +3 % speed to pull frames clear of the blade |

### 4.2 Feed forces (top-deck pass at controlled feed)

| DLC | Feed [m/min] | Chains [N] | Pallets [N] | Hold-down [N] | Side guide [N] | Cutting thrust [N] | Continuous [N] | Break-away [N] | Design peak [N] |
|---|---|---|---|---|---|---|---|---|---|
| DLC-A | 14.1 | 163 | 196 | 1547 | 92.8 | 339 | 2338 | 3002 | 4434 |
| DLC-B | 12.4 | 163 | 298 | 1547 | 163 | 605 | 2776 | 3496 | 8484 |
| DLC-C | 8.17 | 163 | 589 | 1547 | 164 | 610 | 3073 | 3954 | 8770 |

### 4.3 Feed gearmotor selection

Checks: continuous torque at controlled feed within the self-ventilated thermal derating at that VFD frequency; break-away start under load and design nail-peak torque within 150 % VFD overload; power at 15 m/min (DLC-A).

| Motor | T_out,n [Nm] | Continuous | Start | Peak | Power | Result |
|---|---|---|---|---|---|---|
| 0.75 kW IEC 80M | 188 | fail | fail | fail | ok | fail |
| 1.1 kW IEC 90S | 274 | fail | ok | fail | ok | fail |
| 1.5 kW IEC 90L | 374 | ok | ok | fail | ok | fail |
| 2.2 kW IEC 100L | 545 | ok | ok | ok | ok | PASS |
| 3 kW IEC 100L | 743 | ok | ok | ok | ok | PASS |
| 4 kW IEC 112M | 987 | ok | ok | ok | ok | PASS |

**Selected feed gearmotor: 2.2 kW 4-pole IE3 (IEC 100L), helical-bevel i = 40, n_out = 36.0 rpm @ 50 Hz, T_out,n = 545 Nm; gearbox rated M_a >= 817 Nm (f_B 1.5); hollow shaft + shrink disc on the drive-sprocket shaft; VFD with sensorless vector control.**

| Chain check (per strand, share 0.6) | Force [kN] | SF | Required |
|---|---|---|---|
| Design nail peak | 5.26 | 11.4 | 7.00 |
| Jam at VFD torque limit (pusher design force) | 6.54 | 9.18 | 3.00 |

## 5. Summary of Phase 1 selections

| Item | Selection / result |
|---|---|
| Blade | M42 bi-metal 34x1.1 mm (also 27x0.9), 5/8 TPI variable, L = 6365 mm |
| Blade speed | 18 m/s nominal, 10-22 m/s via VFD |
| Wheels | Ø600 mm, centre distance 2240 mm, 573 rpm |
| Cutting motor | 22 kW 4-pole IE3 IEC 180L, T_n 142 Nm, VFD heavy duty |
| Cutting reduction | SPB Ø160/Ø400, i = 2.50, 5 belts |
| Motor brake | spring-applied, >= 42 Nm; SS1 8 s |
| Throughput | DLC-A: 275, DLC-B: 263, DLC-C: 187 pallets/h |
| Feed gearmotor | 2.2 kW 4-pole, helical-bevel i = 40, T_out,n 545 Nm, gearbox >= 817 Nm |
| Feed reduction | motor 1440 rpm -> i 40 -> sprocket z17 16B Ø138.2; 2-15 m/min = 6.4-48.0 Hz |
| Tension cylinder | ISO 15552 Ø160/40 x 125, lever 1:2.5, 1.8-3.9 bar |
| Hold-down cylinders | 8 x ISO 15552 Ø50/20 x 125, 3.0 bar operating |
| Air demand | 0.44 m3/min FAD |
