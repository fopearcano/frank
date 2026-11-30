"""
FRANK - redesign: snapshot of the baseline (commit 7a3e8dd, Phase 1-5 outputs reproduced).

Collects the key metrics of every phase from the generated result files (never re-typed) with the
sha256 of each source, so later configurations can be compared with the baseline.
Output: docs/redesign/baseline/baseline_metrics.json
Usage: .venv/bin/python 05_bom_costing/baseline_snapshot.py [--commit <sha>]
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "redesign" / "baseline" / "baseline_metrics.json"
SOURCES = {
    "sizing": "01_sizing_calculations/results/sizing_results.json",
    "layout": "02_parametric_cad/output/layout_results.json",
    "pneumatics": "03_pneumatics/output/pneumatics_results.json",
    "plc": "04_plc_automation/output/plc_results.json",
    "bom": "05_bom_costing/output/bom_results.json",
    "budget": "05_bom_costing/output/budget_import.json",
}


def _sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    data = {k: json.loads((ROOT / v).read_text()) for k, v in SOURCES.items()}
    s, lay, pn, plc, bom = (data[k] for k in ("sizing", "layout", "pneumatics", "plc", "bom"))
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    cut = s["cutting"]
    snap = dict(
        created=dt.datetime.now().isoformat(timespec="seconds"),
        git_head=head, reference_commit="7a3e8ddf37316808e6d55ab02059d66606a7d61f",
        sources={k: dict(path=v, sha256=_sha(ROOT / v)) for k, v in SOURCES.items()},
        requirements=dict(target_pph=cut["target_pph"], passes=2, operators=2,
                          design_load_cases=list(cut["saw_capacity"])),
        cutting=dict(motor_kW=cut["motor"]["power"] / 1e3, frame=cut["motor"]["frame"],
                     saw_capacity_pph=cut["saw_capacity"], rms_power_W=cut["rms_power"],
                     inertia_wheel_kgm2=cut["inertia"]["J_total_wheel"], kinetic_energy_J=cut["kinetic_energy"],
                     braking_time_s=cut["braking_time"], brake_torque_motor_Nm=cut["brake_torque_motor"],
                     load_control=cut["load_control"]),
        feed=dict(motor_kW=s["feed"]["motor"]["power"] / 1e3, gear_ratio=s["feed"]["gear_ratio"]),
        tension=dict(bore_m=s["pneumatics"]["tensioner"]["bore"], setpoints_bar=s["pneumatics"]["tensioner"]["setpoints_bar"]),
        hold_down=dict(n_cyl=s["pneumatics"]["hold_down"]["n_cyl"],
                       roller_force_req_N=s["pneumatics"]["hold_down"]["roller_force_req"]),
        bed=dict(jacks=s["bed_adjust"]["jacks"], bed_mass_sizing_kg=None, bed_mass_cad_kg=lay["mass_bed_moving"]),
        separation={k: {seq: dict(pieces=v[seq]["pieces"], all_separated=v[seq]["all_separated"])
                        for seq in v if seq.endswith(")")} for k, v in s.get("separation", {}).items()},
        layout=dict(mass_total_kg=lay["mass_total"], mass_make_kg=lay["mass_make"], envelope_mm=lay["envelope_mm"],
                    clashes=lay["clashes"], sweep_obstructions=lay["sweep_obstructions"],
                    trip_flap_check=lay.get("trip_flap_check")),
        pneumatics=dict(q_avg_NL_min=pn["sizing"]["q_avg"], q_peak_NL_min=pn["sizing"]["q_peak"],
                        n_components=pn["n_components"], io=pn["io_count"]),
        plc=dict(io_used=plc["io_used"], modules=plc["modules"], safety=plc["safety"],
                 feed_capacity=plc["feed_capacity"], sequence_tests=plc["sequence_tests"],
                 t_unlock_s=plc["rundown"]["t_unlock"]),
        cost=dict(categories=bom["categories"], direct=bom["direct"], manufacturing_cost=bom["manufacturing_cost"],
                  one_off=bom["one_off"], perimeter="labour included, VAT excluded (Phase 5)"),
    )
    sys.path.insert(0, str(ROOT / "01_sizing_calculations"))
    import frank_inputs as FI
    snap["bed"]["bed_mass_sizing_kg"] = FI.BED.bed_mass
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(snap, indent=2), encoding="utf-8")
    print(f"baseline snapshot -> {OUT.relative_to(ROOT)} (HEAD {head[:8]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
