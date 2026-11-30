# FRANK - Machine Model Report (Phase 2a layout + 2b detailed parts)

Generated 2026-11-30 by `02_parametric_cad/build_layout.py` in 48 s. Geometry in mm; X = feed, Y = across (band), Z = up, origin on the floor at the blade tooth line / machine centre.

## Key levels and positions

| Item | Value |
|---|---|
| Conveyor top (working height, nominal 22 mm boards) | Z 850 |
| Blade (cutting strand, mid-thickness) | Z 872.85 |
| Wheel axes | Z 572.3, Y ±1120, rim X 6-56 |
| Return strand | Z 271.8 (guard channel under the bed) |
| Sprocket centres (tail / head) | X -2700 / 2061, Z 770.4 |
| Bed travel for 15-25 mm boards (+/- 10 mm margin) | -13.0 / +17.0 mm |
| Hold-down rollers | X -700, -300, 300, 700, axis Z 1069 (144 mm pallet) |
| Tunnel guard | X -1000 to 1325, opening 215 mm high |

## Overall envelope and masses

Machine envelope (without reference pallets): **7700 x 4400 x 2000 mm** (L x W x H). Parts: 344. Estimated mass **2843 kg** (make 1714 kg, COTS 1129 kg). Moving conveyor bed incl. feed drive: **621 kg** (sizing assumed 600 kg).

| Sub-assembly | Parts | Mass [kg] |
|---|---|---|
| base_frame | 16 | 343 |
| head_structure | 14 | 169 |
| drive_wheel | 8 | 114 |
| idler_wheel_carriage | 13 | 115 |
| blade | 4 | 2 |
| wheel_housings | 8 | 79 |
| cutting_drive | 8 | 245 |
| tensioner | 13 | 33 |
| conveyor_bed (moves with bed) | 57 | 549 |
| feed_drive (moves with bed) | 2 | 72 |
| bed_adjust | 25 | 133 |
| hold_down | 82 | 352 |
| guards | 10 | 145 |
| extraction | 16 | 40 |
| handling | 64 | 239 |
| electrical | 4 | 213 |

## Design checks

| Check | Result | Status |
|---|---|---|
| Interference between sub-assemblies, bed nominal | 0 clashes | OK |
| Interference, bed raised +17 mm (15 mm boards) | 0 clashes | OK |
| Interference, bed lowered -13 mm (25 mm boards) | 0 clashes | OK |
| Max pallet envelope 1300 x 165 swept along the conveyor | 0 obstructions | OK |
| Pusher passes under the blade with 15 mm boards | margin 5.3 mm (>= 3) | OK |
| Safety distance infeed opening -> blade (EN ISO 13857, e = 215 > 120 mm) | 1000 mm >= 850 | OK |
| Safety distance outfeed opening -> blade back edge | 1291 mm >= 850 | OK |
| Tunnel opening height vs max pallet 165 mm | 215 mm | OK |
| Trip flap (SF-04): clearance over the highest pallet | 45 mm (>= 20) | OK |
| Trip flap: free swing of the lower edge into the tunnel (Phase 4 stopping distance x 2 = 82 mm) | 140 mm | OK |
| FD-01 floor area for the future turnover flipper kept free (X 3450-4950, Y -800-1750) | 0 parts inside | OK |

## Structural checks

| Check | Result | Allowable | Status |
|---|---|---|---|
| Tension lever TN-01 (2 x 15 x 80, S355), net section at rod pin | 60 MPa | 213 MPa | OK |
| Lever pivot pin TN-03 Ø25 C45, double shear | 11 MPa | 155 MPa | OK |
| Pivot lugs TN-02 (2 x 12 mm), bearing pressure | 18 MPa | 150 MPa | OK |
| Head beam HS-01 (RHS 200x120x8): N = 18.0 kN at e = 185 mm | 21 MPa | 213 MPa | OK |
| Chain channel CB-01 (UPN 160), 3 jack supports, max span 1700 mm, bending | 7 MPa | 141 MPa | OK |
| Chain channel deflection near the cut (cut-height accuracy) | 0.13 mm | 0.50 mm | OK |
| Jack screw Tr30x6 buckling (fixed-free, L = 462 mm) | SF 9.3 | SF >= 3 | OK |
| Portal beam HD-07 (RHS 80x40x4) span 2275 mm, bending | 50 MPa | 213 MPa | OK |
| Portal beam deflection (hold-down force constancy) | 3.2 mm | 5 mm | OK |

## Manufacturing data (Phase 2b)

Make part numbers: 80 (laser 75 pcs, press brake 9 pcs, machined 23 pcs), 26 structural members (68 pcs), 9 turned parts. DXF flat patterns: `output/dxf/`; lists: `output/manufacturing/parts_list.xlsx`.

### Sheet usage (3000 x 1500, 75 % nesting)

| Material | t [mm] | Parts | Net area [m2] | Sheets | Cut length [m] | Pierces | kg |
|---|---|---|---|---|---|---|---|
| S235JR | 2 | 11 | 10.12 | 3 | 52.0 | 37 | 158.8 |
| S235JR | 3 | 11 | 3.74 | 2 | 37.7 | 36 | 88.0 |
| S235JR | 6 | 8 | 0.76 | 1 | 26.1 | 14 | 36.0 |
| S235JR | 8 | 1 | 0.02 | 1 | 0.6 | 3 | 1.1 |
| S235JR | 10 | 5 | 0.07 | 1 | 3.9 | 9 | 5.3 |
| S235JR | 12 | 14 | 0.77 | 1 | 22.1 | 96 | 72.7 |
| S235JR | 15 | 14 | 0.27 | 1 | 11.0 | 52 | 32.2 |
| S235JR | 20 | 1 | 0.26 | 1 | 2.7 | 9 | 41.0 |
| S355J2 | 12 | 10 | 0.07 | 1 | 5.8 | 36 | 7.0 |
| S355J2 | 15 | 5 | 0.15 | 1 | 5.3 | 31 | 17.4 |
| S355J2 | 20 | 4 | 0.11 | 1 | 4.7 | 17 | 17.7 |

### Structural sections (6 m stock bars, first-fit decreasing)

| Profile | Pieces | Total [m] | Bars 6 m | kg |
|---|---|---|---|---|
| RHS 100x50x4 | 4 | 9.24 | 2 | 82.4 |
| RHS 120x80x5 | 11 | 16.24 | 3 | 242.2 |
| RHS 200x120x8 | 6 | 5.57 | 1 | 212.9 |
| RHS 60x40x3 | 13 | 24.47 | 5 | 108.3 |
| RHS 80x40x4 | 2 | 4.63 | 1 | 32.6 |
| SHS 40x40x3 | 22 | 20.42 | 4 | 71.0 |
| SHS 50x50x3 | 1 | 1.0 | 1 | 4.4 |
| SHS 60x60x4 | 2 | 0.82 | 1 | 5.8 |
| SHS 80x80x3 | 1 | 1.0 | 1 | 7.3 |
| Tube 150x8 | 4 | 5.52 | 1 | 154.6 |
| UPN 160 | 2 | 9.16 | 2 | 173.2 |

## Exported files

- `output/frank_layout.step`
- `output/frank_layout_with_pallets.step`
- `output/frank_layout.glb`
- `output/views/front_from_infeed.svg`
- `output/views/front_from_infeed.dxf`
- `output/views/side_from_left.svg`
- `output/views/side_from_left.dxf`
- `output/views/top.svg`
- `output/views/top.dxf`
- `output/views/iso.svg`
- `output/manufacturing/parts_list.xlsx`
- `output/manufacturing/make_parts.csv`
- `output/manufacturing/weld_cut_list.csv`
- `output/manufacturing/turned_parts.csv`
- `output/manufacturing/sheet_usage.csv`
- `output/manufacturing/stock_bars.csv`
- `output/manufacturing/cots_layout.csv`
- `output/dxf/` (65 files)
