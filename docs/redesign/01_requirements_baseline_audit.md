# FRANK redesign — 01 Requirements, baseline and audit

Branch `claude/frank-redesign-60pph`, started from `7a3e8ddf37316808e6d55ab02059d66606a7d61f`
(HEAD at the start = that commit, clean working tree, no `AGENTS.md` in the repository).
Status: **phase 1 (audit, budget import, architecture comparison) — awaiting owner review**.
Nothing in this file is an owner approval, a test on hardware or a certification.

## 1. Updated owner requirements (2026-11-30)

| # | Requirement | Source | Status |
|---|---|---|---|
| R1 | Internal industrial use (not for sale): productivity, reliability, simple maintenance, buildable in the owner's workshop | owner prompt | requirement |
| R2 | Pallets mainly spruce / pine; other cases (hardwood, hardened nails, oversized) kept in the comparison | owner prompt | requirement |
| R3 | **60 complete pallets / h**, including every operation needed for both passes | owner prompt, `Budget!K6` | requirement |
| R4 | Reference process: 2 passes, 2 operators; any alternative must be declared and demonstrated | owner prompt, `Budget!K7` | requirement |
| R5 | **Budget cap 15,000 EUR incl. VAT**; ~10,000 desirable; 5,000 exploratory | owner prompt, `Budget!C5` | constraint |
| R6 | Every material / component purchased (new or used is a purchase choice, nothing free) | `Budget!K8`, `B50` | rule |
| R7 | Owner's construction work excluded and not valued; paid external work listed separately; transport / collection / refurbishment explicit | owner prompt, `Budget!B51` | rule |
| R8 | Keep the recovery of boards and other pallet elements; assess the quality of the recovered material | owner prompt | requirement |
| R9 | 18.5 kW, component brands and automation architecture may be re-examined (history kept) | owner prompt | permission |

Superseded (history kept in `CLAUDE.md`): 70 pallets/h target (D-00), no budget limit, cost
perimeter with labour and list price (Phase 5).

## 2. Baseline reproduction

All generators were re-run on the unchanged commit in dependency order
(`run_all.py` 18 s → `build_layout.py` 69 s → `run_pneumatics.py` 2 s → `run_plc.py` 41 s →
`run_bom.py`). The five result files (`sizing_results.json`, `layout_results.json`,
`pneumatics_results.json`, `plc_results.json`, `bom_results.json`) are **byte-identical** to the
commit; STEP / DXF / XLSX differ only in timestamps (restored). Snapshot of the key metrics with
the source hashes: `docs/redesign/baseline/baseline_metrics.json`
(`05_bom_costing/baseline_snapshot.py`).

Baseline (Phase 1-5): 18.5 kW IEC 180M cutting motor, saw capacity 251 / 215 / 141 pallets/h
(DLC-A / B / C, nominal cutting energies), 2.84 t, pneumatic tensioner and hold-down (Festo),
S7-1200 F + 2 G120 PROFIsafe, 6 safety functions (preliminary PL d), cost 65,136 EUR direct /
71,650 EUR with contingency (labour included, VAT excluded).

## 3. Budget workbook import

`05_bom_costing/budget_import.py` → `05_bom_costing/output/budget_import.md|json`.
File `05_bom_costing/input/FRANK_budget_riprogettazione.xlsx`, sha256
`9abdc9185919e8e88bd97ee3dd5c57ce8be7f2648a331378202e0ba4fe6b4b22` (identical to the upload),
sheets Budget / Attuale, 26 formulas. Cells located by their labels; formulas and cached values
read separately; formulas re-implemented and compared: **45 / 45 equal**. The original file is
never written.

- Constraint: cap 15,000 EUR gross (`Budget!C5`).
- Assumptions: reserve 1,500 gross (`C6`), VAT 22 % (`C7`), compliance / tests 2,000 net (`C8`,
  arithmetic hypothesis, not a quote) → 2,440 gross (`C9`).
- Derived: net purchase capacity 9,065.57 EUR (`C10`) — a capacity, not a demonstrated BOM, and it
  must also cover site items if they are needed.
- Historical: previous allocation 11,000 net → 17,360 gross with VAT, compliance and reserve
  (margin −2,360, `C44:C45`); sheet Attuale = Phase 5 (cross-checked with `bom_results.json`).
- Offers: all 10 rows empty → MISSING ("Da quotare"); no total can be declared.

## 4. Audit of the previous analysis

| # | Point | Evidence in the repository | Consequence for the redesign |
|---|---|---|---|
| 1 | FD-01 flipper already outside the base cost | `cost_data.OPTIONS` (6,000-9,000 option); base BOM only has 5V1-5V2 blanking plates 30 EUR, 8 spare DI, 1 spare F-DI pair | dropping FD-01 is **not** a saving beyond the provisions (≈30 EUR + spare I/O capacity) |
| 2 | Height adjustment already manual | D-12: 6 Tr 30x6 jacks synchronised by chain, handwheel; BOM sub-assembly bed_adjust 3,612 EUR (Phase 5 perimeter) | the saving comes from replacing the synchronised jacks (alternative A3), not from "manual" |
| 3 | Handling already manual | D-00: manual loading, flipping, frame return on gravity tables; no flipper | calling the machine "semi-automatic" changes nothing in cost |
| 4 | Provisions vs functional modules | I/O list: 26 DI of which 8 FD-01 spares, 9 F-DI pairs of which 1 spare, 4 spare valve coils; all the other I/O have a function (SF-01..06, tracking, tension, slip, hold-down) | only the FD-01 spares and the 15 % spare rule are removable without losing functions |
| 5 | Moving-bed mass not uniform | `frank_inputs.BED.bed_mass` = 600 kg (comment "603 kg"), CLAUDE.md 603 kg, CAD `mass_bed_moving` = 621 kg (+3.5 %) after Phase 2b / 5 | feedback CAD → sizing missing; `check_consistency.py` reports it OPEN; to close in phase 3 |
| 6 | PLC code verified only by interpreter | `04_plc_automation/scl_sim.py`; not compiled in TIA Portal; F-program only specified; no hardware | simulation ≠ compilation ≠ commissioning: recorded as OPEN |
| 7 | Conformity documents not done | `06_ce_documentation/` contains only `README.md` | conformity route and documents still to do (phase 5 / 6) |
| 8 | Trip-flap check could pass on missing data | `build_layout.py` used 0.0 mm when `plc_results.json` was missing | **fixed**: hashes of the sources in `plc_results.json`; missing / stale → "NOT VERIFIED" (tested) |

## 5. Which components must be separated (R8)

`01_sizing_calculations/calc_separation.py` (section 7 of the sizing report): components and nails
from the pallet model, each pass severs only the nails of its cut plane.

| DLC | 2 passes (top, bottom) | 3 passes (+ stringer / block cut) |
|---|---|---|
| A EPAL softwood (20 components, 78 nails) | 11 pieces: 8 deck boards free; **3 stringer-block sticks** (S + 3 blocks each) | 20 pieces, all separated |
| B 800x1200 hardwood | same as A | all separated |
| C 1200x1300 HD (26 components) | 14 pieces: 10 deck boards free, 4 sticks | all separated |

- Two passes separate **the deck boards only**. The blocks stay nailed to their stringer board by
  the shanks of the top-deck nails (they continue through the stringer board into the block).
- Proposal T-A (= the original project): recovered = all deck boards; stringer-block sticks leave
  as one piece per stringer line (to sell / chip or to separate elsewhere).
- Proposal T-B: full separation = a **third cut** at the stringer / block interface per pallet
  (sticks laid stringer down) or another operation; it must be inside the 60 pallets/h.
- Quality: deck boards are not scored (kerf in stringer boards / blocks) but keep the nail stubs cut
  flush (EPAL: 6-9 per top board, 12-15 per bottom board) and a thin stringer / block sliver equal
  to the cut offset; reuse may need de-nailing. To check on real pallets.
- **Owner decision needed:** T-A or T-B (not assumed).

## 6. Line throughput (60 complete pallets/h)

Saw capacity (machine) and line productivity (people) are separate. At 60 pallets/h the takt is
60 s per pallet; with 2 operators each one must complete his share in ≤ 60 s including allowances.
Machine time is not the limit (baseline DLC-A: about 6.6 s per pass at pusher pitch), the manual
operations are: loading (pass 1), receiving / flipping / reloading the frame (pass 2), unloading and
sorting 8 boards + 3 sticks (T-A) or 8 + 3 + 9 pieces (T-B), bin changes, batch height setting,
jams. **No manual time is measured yet**: the throughput model with these elements and a time-study
protocol are delivered in phase 2; until then 60 pallets/h is not demonstrated.

## 7. Conformity route (preliminary research, primary sources)

Full note: `docs/redesign/conformity_route_research_2026-11-30.md`.

- Own use is not exempt: the owner is the manufacturer (Dir. 2006/42/EC Art. 2(i); Reg. (EU)
  2023/1230 Art. 3(18)(b), recital 35); technical file, conformity assessment, declaration, Italian
  instructions and CE marking before the first productive use; D.Lgs. 81/2008 artt. 70-71-73 on top.
- Regime by date of first use: Directive / D.Lgs. 17/2010 until 19.01.2027, Regulation from
  20.01.2027 (Art. 52(1) protects only products placed on the market). Plan to the Regulation unless
  productive use before 20.01.2027 is certain.
- Classification **ambiguous**: band saws "with manual loading and/or unloading … fixed or
  reciprocating-movement bed or support" (Dir. Annex IV item 4.1 = Reg. Annex I Part B item 4.1).
  No harmonised standard covers a horizontal band-saw pallet dismantler (EN ISO 19085-16 excludes
  horizontal band saws; **EN 1807-1 withdrawn from the OJ on 02.02.2025**; EN 1807-2 = log band
  saws). If item 4 applies, a **notified body is mandatory** (Reg. Module G unit verification);
  otherwise internal control (Module A).
- Design finding: the infeed tunnel (1000 mm) is shorter than the oversized pallet (1200 mm): about
  200 mm of pallet can be touched while it is in the blade, which supports the "manual loading"
  reading. Design option: infeed guarding longer than the longest pallet (≥ 1300 mm + margin).
- No public notified-body price exists: the 2,000 EUR compliance assumption of the workbook does
  not cover that case; the conformity row stays MISSING until quotes. Noise emission must be
  measured on the machine (EHSR 1.7.4.2(u)).
- **Owner decision needed:** conservative route (notified body, Module G) or design route
  (lengthened infeed guarding + documented Guide §388 reasoning, optionally an authority / NB opinion).

## 8. Recorded checks

`check_consistency.py` (repository root): budget workbook hash and recomputation, stale results,
trip-flap check, bed mass sizing vs CAD, cutting-motor references in CAD / PLC / costing, safety data,
budget cap per configuration, CE documentation. Result at the end of phase 1: 8 PASS, 4 OPEN,
10 FAIL (all FAIL = configurations above the 15,000 EUR cap).
