# FRANK - Phase 2a General Layout Report

Generated 2026-11-29 by `02_parametric_cad/build_layout.py` in 17 s. Geometry in mm; X = feed, Y = across (band), Z = up, origin on the floor at the blade tooth line / machine centre.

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

Machine envelope (without reference pallets): **7700 x 4400 x 2000 mm** (L x W x H). Parts: 245. Estimated mass **2893 kg** (make 2322 kg, COTS 571 kg). Moving conveyor bed incl. feed drive: **603 kg** (sizing assumed 600 kg).

| Sub-assembly | Parts | Mass [kg] |
|---|---|---|
| base_frame | 10 | 363 |
| head_structure | 16 | 157 |
| drive_wheel | 8 | 115 |
| idler_wheel_carriage | 12 | 114 |
| blade | 4 | 2 |
| wheel_housings | 2 | 62 |
| cutting_drive | 6 | 233 |
| tensioner | 7 | 34 |
| conveyor_bed (moves with bed) | 45 | 531 |
| feed_drive (moves with bed) | 2 | 72 |
| bed_adjust | 14 | 87 |
| hold_down | 42 | 367 |
| guards | 10 | 133 |
| extraction | 4 | 88 |
| handling | 59 | 324 |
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
