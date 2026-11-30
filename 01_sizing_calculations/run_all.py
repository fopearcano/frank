"""
FRANK - Phase 1 sizing: runs all calculations in dependency order and writes
  results/sizing_report.md   (human-readable engineering report)
  results/sizing_results.json (machine-readable, consumed by CAD / BOM / PLC phases)

Usage (from the repository root):
  .venv/bin/python 01_sizing_calculations/run_all.py
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import calc_bed_and_extraction  # noqa: E402
import calc_blade_tension  # noqa: E402
import calc_cutting_head  # noqa: E402
import calc_feed_drive  # noqa: E402
import calc_pneumatics  # noqa: E402
import calc_process  # noqa: E402
import calc_separation  # noqa: E402
from frank_inputs import DESIGN_BLADE, HEAD, PROCESS, TARGET_PPH  # noqa: E402
from report import Report  # noqa: E402


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if hasattr(o, "item"):
        return o.item()
    if isinstance(o, (str, int, float, bool)) or o is None:
        return o
    return str(o)


def summary(rep: Report, res: dict) -> None:
    c, f, pn, b = res["cutting"], res["feed"], res["pneumatics"], res["blade"]
    t, hd = pn["tensioner"], pn["hold_down"]
    rep.h2("6. Summary of Phase 1 selections")
    rep.table(["Item", "Selection / result"], [
        ["Blade", f"M42 bi-metal {DESIGN_BLADE.key} mm (also 27x0.9), {DESIGN_BLADE.tpi}, "
                  f"L = {b['blade_length']*1e3:.0f} mm"],
        ["Blade speed", f"{HEAD.blade_speed_nom:.0f} m/s nominal, {HEAD.blade_speed_min:.0f}-"
                        f"{HEAD.blade_speed_max:.0f} m/s via VFD"],
        ["Wheels", f"Ø{HEAD.wheel_diameter*1e3:.0f} mm, centre distance {b['wheel_center_distance']*1e3:.0f} mm, "
                   f"{c['wheel_rpm_nom']:.0f} rpm"],
        ["Cutting motor", f"{c['motor']['power']/1e3:g} kW 4-pole IE3 {c['motor']['frame']}, "
                          f"T_n {c['motor']['torque']:.0f} Nm, VFD heavy duty"],
        ["Cutting reduction", f"SPB Ø{HEAD.motor_pulley_d*1e3:.0f}/Ø{HEAD.wheel_pulley_d*1e3:.0f}, "
                              f"i = {c['belt_ratio']:.2f}, {c['v_belts']} belts"],
        ["Motor brake", f"spring-applied, >= {c['brake_torque_motor']:.0f} Nm; SS1 {c['braking_time']:.0f} s"],
        ["Line rate", f"max {TARGET_PPH:.0f} pallets/h (manual handling, {PROCESS.operators} operators)"],
        ["Saw capacity", ", ".join(f"{k}: {v:.0f}" for k, v in c["saw_capacity"].items()) + " pallets/h"],
        ["PLC entry feed", f"{c['entry_feed']*60:.0f} m/min for the first "
                           f"{c['load_control']['entry_length']*1e3:.0f} mm"],
        ["Feed gearmotor", f"{f['motor']['power']/1e3:g} kW 4-pole, helical-bevel i = {f['gear_ratio']:g}, "
                           f"T_out,n {f['output_torque_nominal']:.0f} Nm, gearbox >= "
                           f"{f['gearbox_rated_torque_min']:.0f} Nm"],
        ["Feed reduction", f"motor 1440 rpm -> i {f['gear_ratio']:g} -> sprocket z17 16B "
                           f"Ø{f['sprocket_pitch_diameter']*1e3:.1f}; 2-15 m/min = "
                           f"{f['vfd_freq_min']:.1f}-{f['vfd_freq_max']:.1f} Hz"],
        ["Tension cylinder", f"ISO 15552 Ø{t['bore']*1e3:.0f}/{t['rod']*1e3:.0f} x {t['stroke']*1e3:.0f}, "
                             f"lever 1:{t['ratio']:g}, {t['p_min']/1e5:.1f}-{t['p_max']/1e5:.1f} bar"],
        ["Hold-down cylinders", f"{hd['n_cyl']} x ISO 15552 Ø{hd['bore']*1e3:.0f}/{hd['rod']*1e3:.0f} x "
                                f"{hd['stroke']*1e3:.0f}, {hd['p_op']/1e5:.1f} bar operating"],
        ["Air demand", f"{pn['air']['q_total']/1e3:.2f} m3/min FAD"],
        ["Bed height adjustment", f"{res['bed_adjust']['jacks']} x {res['bed_adjust']['screw']}, stroke "
                                  f"{res['bed_adjust']['stroke']*1e3:.0f} mm, handwheel 1:"
                                  f"{res['bed_adjust']['handwheel_reduction']:g} "
                                  f"({res['bed_adjust']['handwheel_force']:.0f} N)"],
        ["Extraction", f"{res['extraction']['airflow']*3600:.0f} m3/h, outlet "
                       f"Ø{res['extraction']['outlet_d']*1e3:.0f} mm"],
    ])


def main() -> int:
    t_start = time.time()
    rep = Report("FRANK - Phase 1 Sizing Report")
    rep.p(f"Generated {dt.date.today().isoformat()} by `01_sizing_calculations/run_all.py`. "
          "All inputs: `frank_inputs.py` (values tagged ASSUMPTION must be confirmed). "
          f"Process basis: manual machine, max {TARGET_PPH:.0f} pallets/h, 2 passes per pallet "
          f"(top deck, then bottom deck after flipping), pusher pitch {PROCESS.pusher_pitch*1e3:.0f} mm, "
          f"feed {PROCESS.feed_min*60:.0f}-{PROCESS.feed_max*60:.0f} m/min.")
    res: dict = {}
    calc_process.run(rep, res)
    calc_blade_tension.run(rep, res)
    calc_cutting_head.run(rep, res)
    calc_blade_tension.run_load_checks(rep, res)
    calc_pneumatics.run(rep, res)
    calc_feed_drive.run(rep, res)
    calc_bed_and_extraction.run(rep, res)
    summary(rep, res)
    calc_separation.run(rep, res)

    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / "sizing_report.md").write_text(rep.text(), encoding="utf-8")
    (out / "sizing_results.json").write_text(json.dumps(_jsonable(res), indent=2), encoding="utf-8")
    print(rep.text())
    print(f"\n[run_all] done in {time.time()-t_start:.1f} s -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
