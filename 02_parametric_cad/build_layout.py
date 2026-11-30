"""
FRANK - Phase 2a/2b: build the parametric machine model (make parts as manufacturing specs),
run the design and structural checks and export CAD + manufacturing data.

Usage (from the repository root):
  .venv/bin/python 02_parametric_cad/build_layout.py

Outputs in 02_parametric_cad/output/:
  frank_layout.step               machine assembly (sub-assemblies + labelled parts)
  frank_layout_with_pallets.step  same + reference pallets (EPAL at loading, DLC-C at the blade)
  frank_layout.glb                tessellated model for viewers / renders
  views/*.svg, views/*.dxf        orthographic views (front, side, top) + isometric
  dxf/, manufacturing/            flat patterns, nesting overviews, parts list, cut list (Phase 2b)
  layout_report.md                dimensions, masses, interference, safety and structural checks
  layout_results.json             machine-readable results (masses, envelope, checks)
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import shutil
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build123d import (Compound, ExportDXF, ExportSVG, LineType, Pos, Unit,  # noqa: E402
                       export_gltf, export_step)

from cad_lib import box  # noqa: E402
import export_manufacturing as em  # noqa: E402
from layout_params import FI, L, RES, ROOT  # noqa: E402
import sa_conveyor  # noqa: E402
import sa_frame_head  # noqa: E402
import sa_handling_pallets  # noqa: E402
import sa_hold_down_guards  # noqa: E402

OUT = HERE / "output"
VIEWS = OUT / "views"

# Cross-sub-assembly contacts that are intended (label substrings, order-free)
ALLOWED = [
    ("head_shaft", "feed_gearbox"),           # hollow-shaft gearmotor on the drive shaft
    ("jack_screw", "screw_jack"),             # translating screw inside the jack body
]
VOL_TOL = 1.0   # mm3


def build() -> list:
    return [
        sa_frame_head.base_frame(), sa_frame_head.head_structure(), sa_frame_head.drive_wheel(),
        sa_frame_head.idler_wheel_carriage(), sa_frame_head.blade(), sa_frame_head.wheel_housings(),
        sa_frame_head.cutting_drive(), sa_frame_head.tensioner(),
        sa_conveyor.conveyor_bed(), sa_conveyor.feed_drive(), sa_conveyor.bed_adjust(),
        sa_hold_down_guards.hold_down(), sa_hold_down_guards.guards(), sa_hold_down_guards.extraction(),
        sa_handling_pallets.handling(), sa_handling_pallets.cabinet(),
    ]


def _bb_overlap(a, b, tol=0.0) -> bool:
    return (a.min.X < b.max.X - tol and b.min.X < a.max.X - tol and a.min.Y < b.max.Y - tol
            and b.min.Y < a.max.Y - tol and a.min.Z < b.max.Z - tol and b.min.Z < a.max.Z - tol)


def _allowed(la: str, lb: str) -> bool:
    return any((p in la and q in lb) or (p in lb and q in la) for p, q in ALLOWED)


def interference(subs, dz_bed: float = 0.0) -> list:
    """Pairs of parts from different sub-assemblies that overlap by more than VOL_TOL."""
    parts = []
    for sa in subs:
        for p in sa.parts:
            shp = p.shape.moved(Pos(0, 0, dz_bed)) if (dz_bed and sa.moving_with_bed) else p.shape
            parts.append((sa.name, p.label, shp, shp.bounding_box()))
    hits = []
    for i in range(len(parts)):
        ga, la, sa_, ba = parts[i]
        for j in range(i + 1, len(parts)):
            gb, lb, sb, bb = parts[j]
            if ga == gb or _allowed(la, lb) or not _bb_overlap(ba, bb, 0.01):
                continue
            if dz_bed and not (_moving(subs, ga) ^ _moving(subs, gb)):
                continue
            v = (sa_ & sb).volume
            if v > VOL_TOL:
                hits.append((ga, la, gb, lb, v))
    return hits


def _moving(subs, name) -> bool:
    return next(s.moving_with_bed for s in subs if s.name == name)


def pallet_sweep(subs) -> list:
    """Max pallet envelope swept along the whole conveyor vs. everything except the intended
    contacts (blade = cut, hold-down rollers = pressure, pushers = drive)."""
    hp = FI.DLC_C.span_y * 1e3 / 2
    env = box(L.tail_x, L.head_x, -hp, hp, L.z_bed_nom + 1.0, L.z_bed_nom + L.pallet_h_max)
    eb = env.bounding_box()
    skip = ("blade_cutting_strand", "roller_tube", "end_disc", "pusher_", "axle")
    hits = []
    for sa in subs:
        for p in sa.parts:
            if any(k in p.label for k in skip) or not _bb_overlap(p.shape.bounding_box(), eb, 0.01):
                continue
            v = (p.shape & env).volume
            if v > VOL_TOL:
                hits.append((sa.name, p.label, v))
    return hits


def export_views(machine: Compound, with_pallets: Compound) -> list:
    VIEWS.mkdir(parents=True, exist_ok=True)
    bb = machine.bounding_box()
    c = bb.center()
    far = 20000.0
    views = {
        "front_from_infeed": ((c.X - far, c.Y, c.Z), (0, 0, 1)),
        "side_from_left": ((c.X, c.Y - far, c.Z), (0, 0, 1)),
        "top": ((c.X, c.Y, c.Z + far), (1, 0, 0)),
        "iso": ((c.X - far, c.Y - 0.8 * far, c.Z + 0.6 * far), (0, 0, 1)),
    }
    written = []
    for name, (origin, up) in views.items():
        visible, hidden = with_pallets.project_to_viewport(origin, up, look_at=(c.X, c.Y, c.Z))
        svg = ExportSVG(scale=0.1, margin=5)
        svg.add_layer("Visible", line_weight=0.2)
        svg.add_shape(visible, layer="Visible")
        if name != "iso":
            svg.add_layer("Hidden", line_color=(0.63, 0.63, 0.63), line_type=LineType.ISO_DOT, line_weight=0.1)
            svg.add_shape(hidden, layer="Hidden")
        svg.write(VIEWS / f"{name}.svg")
        written.append(f"views/{name}.svg")
        if name != "iso":
            dxf = ExportDXF(unit=Unit.MM)
            dxf.add_layer("VISIBLE")
            dxf.add_shape(visible, layer="VISIBLE")
            dxf.write(VIEWS / f"{name}.dxf")
            written.append(f"views/{name}.dxf")
    return written


def trip_flap_requirement():
    """Required free swing of the trip flap from the Phase 4 results [mm].
    Returns (value, status); value None when the result is missing or stale (never a false pass)."""
    import hashlib
    path = ROOT / "04_plc_automation" / "output" / "plc_results.json"
    if not path.exists():
        return None, "NOT VERIFIED (plc_results.json missing: run 04_plc_automation/run_plc.py)"
    data = json.loads(path.read_text())
    src = data.get("source_sha256")
    if not src:
        return None, "NOT VERIFIED (plc_results.json without source hashes: rerun run_plc.py)"
    for f, h in src.items():
        if hashlib.sha256((ROOT / f).read_bytes()).hexdigest() != h:
            return None, f"NOT VERIFIED (plc_results.json stale vs {f}: rerun run_plc.py)"
    return data["rundown"]["flap_overtravel_min"] * 1e3, "OK"


def main() -> int:
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    subs = build()
    pallets = sa_handling_pallets.ref_pallets()

    # ------------------------------------------------------------------ checks
    clash_nom = interference(subs)
    bed_lo = (L.z_blade - L.kerf / 2 - L.board_t_max) - L.z_bed_nom - FI.BED.stroke_margin * 1e3
    bed_hi = (L.z_blade - L.kerf / 2 - L.board_t_min) - L.z_bed_nom + FI.BED.stroke_margin * 1e3
    clash_hi = interference(subs, bed_hi)
    clash_lo = interference(subs, bed_lo)
    sweep = pallet_sweep(subs)
    fz = box(*L.flipper_zone)
    fzb = fz.bounding_box()
    fz_hits = [p.label for sa in subs for p in sa.parts
               if _bb_overlap(p.shape.bounding_box(), fzb, 0.01) and (p.shape & fz).volume > VOL_TOL]
    blade_bottom = L.z_blade - L.blade_t / 2
    pusher_top_thin = (L.z_blade - L.kerf / 2 - L.board_t_min) + L.pusher[2]
    pusher_margin = blade_bottom - pusher_top_thin
    d_in = 0.0 - L.tunnel_x[0]
    d_out = L.tunnel_x[1] - L.blade_w
    opening = L.tunnel_open_z[1] - L.tunnel_open_z[0]
    sd_req = 850.0   # EN ISO 13857 Table 4, upper limb through openings > 120 mm
    # trip flap (SF-04): clearance over the highest pallet, free swing of the lower edge into the tunnel
    flap_len = L.trip_flap_top_z - L.tunnel_open_z[1]
    flap_clear = L.tunnel_open_z[1] - (L.z_bed_nom + L.pallet_h_max)
    flap_swing = min(flap_len, (min(L.roller_x) - L.roller_d / 2) - (L.tunnel_x[0] + L.sheet_t + L.trip_flap_t))
    flap_req, flap_status = trip_flap_requirement()

    # ------------------------------------------------------------------ manufacturing (2b)
    parts = em.collect(subs)
    for d in ("dxf", "manufacturing"):
        shutil.rmtree(OUT / d, ignore_errors=True)
    dxf_files = em.write_dxf(parts, OUT / "dxf")
    make_df, cut_df, turned_df, usage_df, bars_df, cots_df = em.tables(parts, subs)
    table_files = em.write_tables([make_df, cut_df, turned_df, usage_df, bars_df, cots_df], OUT / "manufacturing")
    checks = em.structural_checks(sa_frame_head.tensioner_geometry())

    # ------------------------------------------------------------------ masses / envelope
    machine = Compound(label="FRANK", children=[sa.compound() for sa in subs])
    bb = machine.bounding_box()
    masses = {sa.name: sa.mass for sa in subs}
    m_total = sum(masses.values())
    m_bed = sum(sa.mass for sa in subs if sa.moving_with_bed)
    make_mass = sum(p.mass for sa in subs for p in sa.parts if p.make)
    n_parts = sum(len(sa.parts) for sa in subs)

    # ------------------------------------------------------------------ exports
    export_step(machine, OUT / "frank_layout.step")
    full = Compound(label="FRANK_with_pallets",
                    children=[sa.compound() for sa in build()] + [pallets.compound()])
    export_step(full, OUT / "frank_layout_with_pallets.step")
    export_gltf(full, OUT / "frank_layout.glb", binary=True, linear_deflection=0.5, angular_deflection=0.3)
    views = export_views(Compound(children=[sa.compound() for sa in build()]),
                         Compound(children=[sa.compound() for sa in build()]
                                  + [sa_handling_pallets.ref_pallets().compound()]))

    # ------------------------------------------------------------------ report
    def ok(b):
        return "OK" if b else "**FAIL**"
    lines = [
        "# FRANK - Machine Model Report (Phase 2a layout + 2b detailed parts)", "",
        f"Generated {dt.date.today().isoformat()} by `02_parametric_cad/build_layout.py` "
        f"in {time.time()-t0:.0f} s. Geometry in mm; X = feed, Y = across (band), Z = up, "
        "origin on the floor at the blade tooth line / machine centre.", "",
        "## Key levels and positions", "",
        "| Item | Value |", "|---|---|",
        f"| Conveyor top (working height, nominal 22 mm boards) | Z {L.z_bed_nom:.0f} |",
        f"| Blade (cutting strand, mid-thickness) | Z {L.z_blade:.2f} |",
        f"| Wheel axes | Z {L.z_wheel:.1f}, Y ±{L.y_wheel:.0f}, rim X {L.rim_front_x:.0f}-{L.rim_front_x+L.rim_width:.0f} |",
        f"| Return strand | Z {L.z_return_strand:.1f} (guard channel under the bed) |",
        f"| Sprocket centres (tail / head) | X {L.tail_x:.0f} / {L.head_x:.0f}, Z {L.z_sprocket:.1f} |",
        f"| Bed travel for 15-25 mm boards (+/- 10 mm margin) | {bed_lo:+.1f} / {bed_hi:+.1f} mm |",
        f"| Hold-down rollers | X {', '.join(f'{x:.0f}' for x in L.roller_x)}, axis Z {L.z_roller_nom:.0f} (144 mm pallet) |",
        f"| Tunnel guard | X {L.tunnel_x[0]:.0f} to {L.tunnel_x[1]:.0f}, opening {opening:.0f} mm high |",
        "",
        "## Overall envelope and masses", "",
        f"Machine envelope (without reference pallets): **{bb.size.X:.0f} x {bb.size.Y:.0f} x "
        f"{bb.size.Z:.0f} mm** (L x W x H). Parts: {n_parts}. Estimated mass **{m_total:.0f} kg** "
        f"(make {make_mass:.0f} kg, COTS {m_total-make_mass:.0f} kg). Moving conveyor bed incl. feed "
        f"drive: **{m_bed:.0f} kg** (sizing assumed {FI.BED.bed_mass:.0f} kg).", "",
        "| Sub-assembly | Parts | Mass [kg] |", "|---|---|---|",
        *[f"| {sa.name}{' (moves with bed)' if sa.moving_with_bed else ''} | {len(sa.parts)} | {sa.mass:.0f} |"
          for sa in subs],
        "",
        "## Design checks", "",
        "| Check | Result | Status |", "|---|---|---|",
        f"| Interference between sub-assemblies, bed nominal | {len(clash_nom)} clashes | {ok(not clash_nom)} |",
        f"| Interference, bed raised {bed_hi:+.0f} mm (15 mm boards) | {len(clash_hi)} clashes | {ok(not clash_hi)} |",
        f"| Interference, bed lowered {bed_lo:+.0f} mm (25 mm boards) | {len(clash_lo)} clashes | {ok(not clash_lo)} |",
        f"| Max pallet envelope 1300 x 165 swept along the conveyor | {len(sweep)} obstructions | {ok(not sweep)} |",
        f"| Pusher passes under the blade with 15 mm boards | margin {pusher_margin:.1f} mm (>= 3) | {ok(pusher_margin >= 3)} |",
        f"| Safety distance infeed opening -> blade (EN ISO 13857, e = {opening:.0f} > 120 mm) | {d_in:.0f} mm >= {sd_req:.0f} | {ok(d_in >= sd_req)} |",
        f"| Safety distance outfeed opening -> blade back edge | {d_out:.0f} mm >= {sd_req:.0f} | {ok(d_out >= sd_req)} |",
        f"| Tunnel opening height vs max pallet {L.pallet_h_max:.0f} mm | {opening:.0f} mm | {ok(opening > L.pallet_h_max + 30)} |",
        f"| Trip flap (SF-04): clearance over the highest pallet | {flap_clear:.0f} mm (>= 20) | {ok(flap_clear >= 20)} |",
        f"| Trip flap: free swing of the lower edge into the tunnel (Phase 4 stopping distance x 2 = "
        f"{'n/a' if flap_req is None else f'{flap_req:.0f}'} mm) | {flap_swing:.0f} mm | "
        f"{flap_status if flap_req is None else ok(flap_swing >= flap_req)} |",
        f"| FD-01 floor area for the future turnover flipper kept free (X {L.flipper_zone[0]:.0f}-"
        f"{L.flipper_zone[1]:.0f}, Y {L.flipper_zone[2]:.0f}-{L.flipper_zone[3]:.0f}) | {len(fz_hits)} parts inside | "
        f"{ok(not fz_hits)} |",
        "",
    ]
    n_cat = make_df.groupby("category")["qty"].sum().to_dict() if len(make_df) else {}
    lines += [
        "## Structural checks", "",
        "| Check | Result | Allowable | Status |", "|---|---|---|---|",
        *[f"| {a} | {b} | {c} | {ok(d)} |" for a, b, c, d in checks],
        "",
        "## Manufacturing data (Phase 2b)", "",
        f"Make part numbers: {len(parts)} (laser {int(n_cat.get('laser', 0))} pcs, press brake "
        f"{int(n_cat.get('press_brake', 0))} pcs, machined {int(n_cat.get('machined', 0))} pcs), "
        f"{len(cut_df)} structural members ({int(cut_df['qty'].sum()) if len(cut_df) else 0} pcs), "
        f"{len(turned_df)} turned parts. DXF flat patterns: `output/dxf/`; lists: "
        "`output/manufacturing/parts_list.xlsx`.", "",
        "### Sheet usage (3000 x 1500, 75 % nesting)", "",
        "| Material | t [mm] | Parts | Net area [m2] | Sheets | Cut length [m] | Pierces | kg |",
        "|---|---|---|---|---|---|---|---|",
        *[f"| {r.material} | {r.thickness_mm:g} | {r.parts} | {r.net_area_m2} | {r.sheets_3000x1500} | "
          f"{r.cut_length_m} | {r.pierces} | {r.kg} |" for r in usage_df.itertuples()],
        "",
        "### Structural sections (6 m stock bars, first-fit decreasing)", "",
        "| Profile | Pieces | Total [m] | Bars 6 m | kg |", "|---|---|---|---|---|",
        *[f"| {r.profile} | {r.pieces} | {r.total_m} | {r.bars_6m} | {r.kg} |" for r in bars_df.itertuples()],
        "",
    ]
    for title, hits in (("Clashes, bed nominal", clash_nom), ("Clashes, bed raised", clash_hi),
                        ("Clashes, bed lowered", clash_lo)):
        if hits:
            lines += [f"### {title}", "", "| A | B | Volume [mm3] |", "|---|---|---|"]
            lines += [f"| {ga}/{la} | {gb}/{lb} | {v:.0f} |" for ga, la, gb, lb, v in hits]
            lines.append("")
    if sweep:
        lines += ["### Pallet envelope obstructions", "", "| Part | Volume [mm3] |", "|---|---|"]
        lines += [f"| {g}/{lbl} | {v:.0f} |" for g, lbl, v in sweep]
        lines.append("")
    lines += ["## Exported files", "", *[f"- `output/{f}`" for f in
              ["frank_layout.step", "frank_layout_with_pallets.step", "frank_layout.glb", *views,
               *table_files]], f"- `output/dxf/` ({len(dxf_files)} files)", ""]
    (OUT / "layout_report.md").write_text("\n".join(lines), encoding="utf-8")
    results = dict(
        envelope_mm=[bb.size.X, bb.size.Y, bb.size.Z], mass_total=m_total, mass_make=make_mass,
        mass_bed_moving=m_bed, masses=masses, n_parts=n_parts,
        z_bed_nom=L.z_bed_nom, z_blade=L.z_blade, z_wheel=L.z_wheel, tail_x=L.tail_x, head_x=L.head_x,
        bed_travel=[bed_lo, bed_hi], pusher_margin=pusher_margin, safety_distance=[d_in, d_out],
        clashes=dict(nominal=len(clash_nom), raised=len(clash_hi), lowered=len(clash_lo)),
        sweep_obstructions=len(sweep),
        trip_flap_check=dict(swing_mm=flap_swing, required_mm=flap_req, clearance_mm=flap_clear,
                             status=flap_status if flap_req is None else
                             ("OK" if flap_swing >= flap_req else "FAIL")),
        structural_checks=[dict(check=a, result=b, allowable=c, ok=bool(d)) for a, b, c, d in checks],
        make_part_numbers=len(parts),
        parts=[dict(group=p.group, label=p.label, material=p.material, mass=p.mass, make=p.make)
               for sa in subs for p in sa.parts],
    )
    (OUT / "layout_results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print("\n".join(lines[:60]))
    print(f"[build_layout] done in {time.time()-t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
