"""
Cutting head sizing for FRANK:
  blade surface speed and belt reduction, cutting loads per design load case,
  cutting-motor selection (throughput, thermal, flywheel dynamics, traction)
  with the PLC feed controller in the loop, start-up / braking, PLC
  load-control parameters, sensitivity.
"""
from __future__ import annotations

import math
from dataclasses import replace

from frank_inputs import (CAPACITY_MARGIN, CUTTING_MOTORS, DESIGN_BLADE, DESIGN_LOAD_CASES, HEAD,
                          LOAD_CONTROL, MC_QUANTILE, MC_SAMPLES, NAIL_SCATTER_SIGMA, PROCESS,
                          ROBUST_K_SCALE, TARGET_PPH, THROUGHPUT_REQUIRED_PPH)
from cutting_model import (CuttingDrive, engagement_segments, idle_power, pallets_per_hour,
                           pass_time, segment_feed, segment_load, simulate_pass)
from pallet_model import PLANES, build_pass_geometry

M_MIN = 60.0  # m/s -> m/min


def _p_idle_motor() -> float:
    return idle_power(HEAD.blade_speed_nom) / HEAD.belt_efficiency


def _evaluate_motor(motor, geoms, blade, t0, k_scale=1.0, ctrl=LOAD_CONTROL) -> dict:
    drive = CuttingDrive(motor)
    cases = {}
    for p in DESIGN_LOAD_CASES:
        case = {}
        for plane in PLANES:
            g = geoms[(p.key, plane)]
            sim = simulate_pass(g.design, drive, blade, t0, ctrl, k_scale=k_scale)
            case[plane] = dict(sim=sim, t_pass=pass_time(g, sim["t_window"]))
        case["pph"] = pallets_per_hour(case["top"]["t_pass"], case["bottom"]["t_pass"])
        # RMS over a pallet cycle incl. idle running and missed pusher slots
        e2, t_tot = 0.0, 0.0
        for plane in PLANES:
            c = case[plane]
            e2 += c["sim"]["e2_motor"] + _p_idle_motor() ** 2 * (c["t_pass"] - c["sim"]["t_window"])
            t_tot += c["t_pass"]
        t_cycle = t_tot / PROCESS.operator_utilisation
        e2 += _p_idle_motor() ** 2 * (t_cycle - t_tot)
        case["rms_power"] = math.sqrt(e2 / t_cycle)
        case["energy_pallet"] = sum(case[pl]["sim"]["energy_motor"] for pl in PLANES)
        cases[p.key] = case
    c2 = all(cases[k]["pph"] >= req for k, req in THROUGHPUT_REQUIRED_PPH.items())
    c3 = all(cases[p.key][pl]["sim"]["ok"] for p in DESIGN_LOAD_CASES for pl in PLANES)
    c4 = all(cases[p.key]["rms_power"] <= motor.power for p in DESIGN_LOAD_CASES)
    return dict(motor=motor, drive=drive, cases=cases, c2=c2, c3=c3, c4=c4,
                ok=bool(c2 and c3 and c4))


def _entry_speed_scan(drive, geoms, blade, t0, base=LOAD_CONTROL) -> list[tuple[float, bool]]:
    """C3 (dip + traction) of every pass versus the PLC entry feed."""
    out = []
    for v_m_min in base.entry_scan_m_min:
        ctrl = replace(base, v_entry=v_m_min / M_MIN)
        ok = all(simulate_pass(geoms[(p.key, pl)].design, drive, blade, t0, ctrl)["ok"]
                 for p in DESIGN_LOAD_CASES for pl in PLANES)
        out.append((v_m_min / M_MIN, ok))
    return out


def _tuned_entry(scan) -> float | None:
    """Highest entry feed that passes together with the next lower grid value."""
    best = None
    for i, (v, ok) in enumerate(scan):
        if ok and (i == 0 or scan[i - 1][1]):
            best = v
    return best


def _tune_and_evaluate(motor, geoms, blade, t0) -> dict:
    """Tune the PLC setpoint (highest first) and entry feed for this motor, evaluate C2-C5."""
    drive = CuttingDrive(motor)
    ev = None
    for sp in LOAD_CONTROL.setpoint_scan:
        base = replace(LOAD_CONTROL, setpoint=sp)
        scan = _entry_speed_scan(drive, geoms, blade, t0, base)
        v_entry = _tuned_entry(scan)
        if v_entry is None:
            ev = dict(motor=motor, drive=drive, scan=scan, ctrl=None, ok=False)
            continue
        ctrl = replace(base, v_entry=v_entry)
        ev = _evaluate_motor(motor, geoms, blade, t0, 1.0, ctrl)
        rob = _evaluate_motor(motor, geoms, blade, t0, ROBUST_K_SCALE, ctrl)
        rob_sims = [rob["cases"][p.key][pl]["sim"] for p in DESIGN_LOAD_CASES for pl in PLANES]
        c5 = (all(rob["cases"][p.key]["pph"] >= TARGET_PPH for p in DESIGN_LOAD_CASES)
              and not any(sm["stalled"] for sm in rob_sims)
              and all(sm["traction_util"] <= 1.0 for sm in rob_sims))
        ev.update(scan=scan, ctrl=ctrl, robust=rob, c5=c5, ok=bool(ev["ok"] and c5))
        if ev["ok"]:
            break
    return ev


def run(rep, res) -> None:
    blade = DESIGN_BLADE
    t0 = res["blade"][blade.key]["T_nom"]
    geoms = {(p.key, pl): build_pass_geometry(p, pl) for p in DESIGN_LOAD_CASES for pl in PLANES}
    lc = LOAD_CONTROL

    rep.h2("2. Cutting head")
    # ------------------------------------------------------------------ 2.1 speed / belt
    D = HEAD.wheel_diameter
    ratio = HEAD.wheel_pulley_d / HEAD.motor_pulley_d
    n_wheel = HEAD.blade_speed_nom / (math.pi * D) * 60
    rep.h3("2.1 Blade surface speed and belt reduction")
    rep.p(f"Ø{D*1e3:.0f} mm wheels, {HEAD.belt_section} V-belt drive Ø{HEAD.motor_pulley_d*1e3:.0f}/"
          f"Ø{HEAD.wheel_pulley_d*1e3:.0f} mm -> **i = {ratio:.2f}**. Nominal blade speed "
          f"{HEAD.blade_speed_nom:.0f} m/s ({HEAD.blade_speed_nom*196.85:.0f} ft/min) -> wheel "
          f"{n_wheel:.0f} rpm, motor {n_wheel*ratio:.0f} rpm. Adjustable "
          f"{HEAD.blade_speed_min:.0f}-{HEAD.blade_speed_max:.0f} m/s by VFD. Market reference: "
          "dismantlers run 11-21 m/s (2200-4200 ft/min) with 7.5-11 kW for softwood EPAL work.")
    res["cutting"] = {"belt_ratio": ratio, "wheel_rpm_nom": n_wheel}

    # ------------------------------------------------------------------ 2.2 load model
    rep.h3("2.2 Cutting loads per design load case (steady state at 15 m/min)")
    rep.p(f"Design blade {blade.key}, kerf {blade.kerf*1e3:.1f} mm, mean pitch {blade.pitch*1e3:.2f} mm "
          f"({blade.tpi}). Kerf placed fully in the stringer boards (top pass) / blocks (bottom pass). "
          f"Design nail peaks = P{MC_QUANTILE*100:.0f} of {MC_SAMPLES} Monte Carlo samples with "
          f"sigma = {NAIL_SCATTER_SIGMA*1e3:.0f} mm nail-position scatter along the feed.")
    rows = []
    for p in DESIGN_LOAD_CASES:
        for pl in PLANES:
            g = geoms[(p.key, pl)]
            segs = engagement_segments(g.nominal)
            loads = [segment_load(p, s["cw"], s["cn"], PROCESS.feed_max, blade) for s in segs]
            heavy = max(loads, key=lambda x: x["p_motor"])
            rows.append([g.key, g.n_nails, len(segs), g.wood_contact_area * 100,
                         g.peak_nominal * 1e3, g.peak_design * 1e3, heavy["h"] * 1e3,
                         heavy["p_wood"] / 1e3, heavy["p_nail"] / 1e3, heavy["p_motor"] / 1e3])
    rep.table(["Pass", "Nails", "Wood segments", "Wood area in kerf [dm2]",
               "Peak nail chord nominal [mm]", "Peak nail chord design [mm]", "h [mm]",
               "P_wood [kW]", "P_nails [kW]", "P_motor heaviest segment [kW]"], rows)
    rep.bullets([
        "Wood cutting dominates the mean power; nails dominate the PEAKS (15-40 ms impulses "
        "absorbed by the flywheels).",
        "Top-deck pass: one segment over the full stringer-board length. Bottom pass: one "
        "segment per block row with free gaps in between (load steps every row).",
    ])

    # ------------------------------------------------------------------ 2.3 selection
    rep.h3("2.3 Cutting-motor selection (closed-loop simulation)")
    rep.p(f"Target line rate **{TARGET_PPH:.0f} pallets/h** (manual handling, "
          f"{PROCESS.operators} operators). Every candidate is simulated pass by pass with the PLC "
          f"load controller in the loop (PT1 {lc.tau_filter} s, "
          f"ramps -{lc.a_dec}/+{lc.a_acc} m/s2, load learning with feed cap x{lc.memory_factor}, "
          f"pre-stall guard at {lc.speed_guard*100:.0f} % filtered blade-speed drop). Per motor the "
          "PLC setpoint is tuned (highest of " + ", ".join(f"{x*100:.0f}" for x in lc.setpoint_scan)
          + " % P_n that passes all criteria) together with the entry feed (highest grid value "
          "passing C3 together with the next lower one). "
          f"Criteria: C2 saw capacity >= {TARGET_PPH:.0f} x {CAPACITY_MARGIN} = "
          f"{TARGET_PPH*CAPACITY_MARGIN:.1f} pallets/h for every DLC; C3 design nail peaks: "
          f"blade-speed dip <= {HEAD.max_speed_dip*100:.0f} % and band force <= traction capacity / "
          f"{HEAD.traction_safety} on both wheels; C4 RMS power over the pallet cycle <= P_n; "
          f"C5 robustness with cutting energy x{ROBUST_K_SCALE}: capacity >= {TARGET_PPH:.0f} "
          "pallets/h, no stall, no band slip.")
    evals, rows = [], []
    for m in CUTTING_MOTORS:
        ev = _tune_and_evaluate(m, geoms, blade, t0)
        evals.append(ev)
        if ev["ctrl"] is None:
            rows.append([f"{m.power/1e3:g} kW {m.frame}", "-", "none", "-", "-", "-", "-", "-", "-",
                         "-", "fail (no admissible entry feed)"])
            continue
        sims = [ev["cases"][p.key][pl]["sim"] for p in DESIGN_LOAD_CASES for pl in PLANES]
        rob = ev["robust"]
        rows.append([f"{m.power/1e3:g} kW {m.frame}", f"{ev['ctrl'].setpoint*100:.0f} %",
                     f"{ev['ctrl'].v_entry*M_MIN:.0f}",
                     *(f"{ev['cases'][p.key]['pph']:.0f}" for p in DESIGN_LOAD_CASES),
                     f"{max(sm['speed_dip'] for sm in sims)*100:.1f} %",
                     f"{max(sm['traction_util'] for sm in sims)*100:.0f} %",
                     f"{max(ev['cases'][p.key]['rms_power'] for p in DESIGN_LOAD_CASES)/m.power*100:.0f} %",
                     f"{min(rob['cases'][p.key]['pph'] for p in DESIGN_LOAD_CASES):.0f}"
                     + ("" if ev["c5"] else " (fail)"),
                     "PASS" if ev["ok"] else "fail"])
    rep.table(["Motor", "PLC setpoint", "Entry feed [m/min]", "Capacity A", "Capacity B", "Capacity C",
               "C3 max speed dip", "C3 max traction util.", "C4 max RMS/P_n",
               f"C5 min capacity @x{ROBUST_K_SCALE}", "Result"], rows)
    sel = next((ev for ev in evals if ev["ok"]), None)
    if sel is None:
        raise RuntimeError("no cutting motor in the catalogue satisfies all criteria")
    m, drive, lc = sel["motor"], sel["drive"], sel["ctrl"]
    rep.p(f"**Selected cutting motor: {m.power/1e3:g} kW, 4-pole IE3, {m.frame}, {m.rpm:.0f} rpm, "
          f"I_n = {m.current:.1f} A @ 400 V, T_n = {drive.T_n:.0f} Nm, on a heavy-duty VFD "
          f"({HEAD.vfd_overload*100:.0f} % / 60 s) with brake chopper.** PLC setpoint "
          f"{lc.setpoint*100:.0f} % P_n, entry feed {lc.v_entry*M_MIN:.0f} m/min. The motor size is "
          "governed by the nail-impact dynamics of hardwood pallets with hardened nails (flywheel "
          "energy vs. motor headroom), not by the line rate: heavier flywheels (to be confirmed "
          "with the supplier) would allow the next smaller motor.")

    # ------------------------------------------------------------------ 2.4 operating points
    rep.h3("2.4 Operating points with the selected motor")
    p_set = lc.setpoint * m.power
    rows, peak_rows = [], []
    agg = dict(fc_avg=0.0, ff_avg=0.0, fband=0.0, fc_peak=0.0, ff_peak=0.0)
    for p in DESIGN_LOAD_CASES:
        c = sel["cases"][p.key]
        for pl in PLANES:
            g = geoms[(p.key, pl)]
            s = c[pl]["sim"]
            v_steady = min(segment_feed(p, sg["cw"], sg["cn"], blade, p_set)
                           for sg in engagement_segments(g.nominal))
            c[pl]["feed_force_peak"] = s["feed_force_peak"]
            rows.append([f"{p.key}/{pl}", v_steady * M_MIN, s["v_mean"] * M_MIN, s["v_min"] * M_MIN,
                         s["p_motor_mean"] / 1e3, s["p_motor_rms"] / 1e3, s["f_cut_mean"],
                         s["f_feed_mean"], c[pl]["t_pass"]])
            peak_rows.append([f"{p.key}/{pl}", s["cut_power_peak"] / 1e3, s["cut_force_peak"] / 1e3,
                              s["speed_dip"] * 100, s["motor_torque_peak_pct"],
                              s["band_force_A"] / 1e3, s["band_force_B"] / 1e3,
                              s["traction_util"] * 100, s["feed_force_peak"] / 1e3])
            agg["fc_avg"] = max(agg["fc_avg"], s["f_cut_mean"])
            agg["ff_avg"] = max(agg["ff_avg"], s["f_feed_mean"])
            agg["fband"] = max(agg["fband"], s["band_force_A"], s["band_force_B"])
            agg["fc_peak"] = max(agg["fc_peak"], s["cut_force_peak"])
            agg["ff_peak"] = max(agg["ff_peak"], s["feed_force_peak"])
    rep.table(["Pass", "Steady feed heaviest segment [m/min]", "Mean feed (sim) [m/min]",
               "Min feed (sim) [m/min]", "P_motor mean [kW]", "P_motor RMS [kW]", "F_c mean [N]",
               "F_feed mean [N]", "t_pass [s]"], rows)
    thr_rows = [[p.key, sel["cases"][p.key]["pph"], THROUGHPUT_REQUIRED_PPH[p.key],
                 sel["cases"][p.key]["rms_power"] / 1e3,
                 f"{sel['cases'][p.key]['rms_power']/m.power*100:.0f} %",
                 sel["cases"][p.key]["energy_pallet"] / 3.6e6] for p in DESIGN_LOAD_CASES]
    rep.table(["DLC", "Saw capacity [pallets/h]", "Required", "RMS motor power [kW]", "RMS / P_n",
               "Cutting energy [kWh/pallet]"], thr_rows)
    rep.p(f"Saw capacity = pallets/h the saw could cut with {PROCESS.operator_utilisation*100:.0f} % "
          f"of the pusher slots loaded. The line runs at <= {TARGET_PPH:.0f} pallets/h, set by "
          "manual handling (section 0), so the saw is never the bottleneck.")

    rep.h3("2.5 Nail-impact dynamics (design peaks, flywheels + VFD speed loop + feed control)")
    j_m = drive.J_total / drive.ratio ** 2
    e_kin = 0.5 * drive.J_total * drive.omega_ref ** 2
    rep.p(f"Inertia at wheel shaft: wheel {drive.J_wheel:.2f} kg m2 each; drive side J_A = "
          f"{drive.J_A:.2f}, idler J_B = {drive.J_B:.2f}, total {drive.J_total:.2f} kg m2 "
          f"({j_m:.2f} kg m2 at motor shaft). Kinetic energy at {HEAD.blade_speed_nom:.0f} m/s: "
          f"{e_kin/1e3:.1f} kJ.")
    rep.table(["Pass", "P_cut peak [kW]", "F_c peak [kN]", "Speed dip [%]",
               "Motor torque peak [% T_n]", "Band force A [kN]", "Band force B [kN]",
               "Traction util. [%]", "Feed thrust peak [kN]"], peak_rows)
    ub_rows = []
    for p in DESIGN_LOAD_CASES:
        for pl in PLANES:
            s = simulate_pass(geoms[(p.key, pl)].nominal, drive, blade, t0)
            ub_rows.append([f"{p.key}/{pl}", s["cut_force_peak"] / 1e3, s["speed_dip"] * 100,
                            s["traction_util"] * 100, "no slip" if s["traction_util"] <= 1 else "SLIP"])
    rep.p("Upper bound - nominal nail positions without scatter (rows exactly parallel to the blade):")
    rep.table(["Pass", "F_c peak [kN]", "Speed dip [%]", "Traction util. [%]", "Result"], ub_rows)
    rep.bullets([
        "Peak powers of 50-250 kW last 15-40 ms per nail row: they come from the flywheel "
        "kinetic energy while the VFD holds its current limit.",
        "Traction utilisation = max band force on one wheel / Euler capacity at nominal tension.",
    ])

    # ------------------------------------------------------------------ 2.6 entry speed
    scan = sel["scan"]
    ok_speeds = [v for v, ok in scan if ok]
    v_entry_max = max(ok_speeds) if ok_speeds else 0.0
    rep.h3("2.6 Entry feed speed (PLC parameter)")
    rep.p("C3 result of all passes versus the entry feed: "
          + ", ".join(f"{v*M_MIN:.0f}{'' if ok else ' (fail)'}" for v, ok in scan)
          + f" m/min. Parameter set to **{lc.v_entry*M_MIN:.0f} m/min** for the first "
          f"{lc.entry_length*1e3:.0f} mm of every pass (pallet class unknown to the PLC).")

    # ------------------------------------------------------------------ 2.7 start / brake
    w_m = drive.omega_ref * drive.ratio
    t_idle_m = _p_idle_motor() / w_m
    t_acc = j_m * w_m / (HEAD.accel_torque_fraction * drive.T_n - t_idle_m)
    t_b = HEAD.braking_time_target
    t_coast = drive.J_total * drive.omega_ref / (idle_power(HEAD.blade_speed_nom) / drive.omega_ref)
    brake_torque = HEAD.brake_safety * j_m * w_m / t_b
    p_br_peak, p_br_avg = 2 * e_kin / t_b, e_kin / t_b
    n_belts = math.ceil(m.power * HEAD.belt_service_factor
                        / (HEAD.belt_power_per_belt * HEAD.belt_correction))
    belt_speed = HEAD.motor_pulley_d / 2 * w_m
    freq = {v: (v / (math.pi * D) * 60 * drive.ratio) / m.rpm * 50
            for v in (HEAD.blade_speed_min, HEAD.blade_speed_nom, HEAD.blade_speed_max)}
    rep.h3("2.7 Start-up, braking, belts, VFD")
    rep.table(["Item", "Value", "Note"], [
        ["Run-up time 0 -> 18 m/s", f"{t_acc:.1f} s",
         f"at {HEAD.accel_torque_fraction*100:.0f} % T_n; set VFD ramp ~15 s (belt life)"],
        ["Unbraked run-down (friction only)", f"~{t_coast:.0f} s", "> 10 s -> braking required"],
        ["SS1 braking time target", f"{t_b:.0f} s", "EN ISO 19085-1 / EN 1807-1 practice: <= 10 s"],
        ["Kinetic energy per stop", f"{e_kin/1e3:.1f} kJ", ""],
        ["Braking resistor peak / mean power", f"{p_br_peak/1e3:.1f} / {p_br_avg/1e3:.1f} kW",
         "VFD brake chopper + resistor"],
        ["Spring-applied motor brake torque", f">= {brake_torque:.0f} Nm",
         f"fail-safe stop on power loss within {t_b:.0f} s (SF {HEAD.brake_safety})"],
        ["VFD frequency at 10 / 18 / 22 m/s",
         " / ".join(f"{f:.1f}" for f in freq.values()) + " Hz", "22 m/s in field weakening"],
        ["V-belts", f"{n_belts} x {HEAD.belt_section}, v = {belt_speed:.1f} m/s",
         "preliminary - verify with belt-supplier software"],
    ])

    # ------------------------------------------------------------------ 2.8 load control
    rep.h3("2.8 PLC load-control parameters (input for /04_plc_automation)")
    rep.table(["Parameter", "Value"], [
        ["Feedback signal", "cutting-VFD active power / torque via PROFINET (preferred to raw "
                            "current: magnetising current masks light loads); current as fallback"],
        ["Setpoint", f"{lc.setpoint*100:.0f} % P_n = {m.power/1e3:g} kW (≈ I_n {m.current:.0f} A)"],
        ["Filter", f"PT1 {lc.tau_filter} s"],
        ["Controller", f"integral, {lc.ki} m/s2 per unit power error, feed 2-15 m/min, ramps "
                       f"-{lc.a_dec} / +{lc.a_acc} m/s2"],
        ["Entry", f"{lc.v_entry*M_MIN:.0f} m/min for the first {lc.entry_length*1e3:.0f} mm "
                  f"(admissible up to {v_entry_max*M_MIN:.0f} m/min)"],
        ["Load learning", f"in cut (instantaneous cutting power > {lc.learn_threshold*100:.0f} % of "
                          f"setpoint) for > {lc.learn_settle*lc.tau_filter:.1f} s: severity "
                          f"c = P_cut,f / v_f^{lc.power_feed_exponent} -> v_sust = "
                          f"((P_set-P_idle)/c)^(1/{lc.power_feed_exponent}); feed cap "
                          f"{lc.memory_factor} x v_sust held across block gaps, reset per pass"],
        ["Pre-stall guard", f"filtered blade speed < {100-lc.speed_guard*100:.0f} % -> feed "
                            f"deceleration at -{lc.a_dec} m/s2 (active also during entry)"],
        ["Overload warning", f"> {lc.overload_level*100:.0f} % P_n for {lc.overload_time:g} s -> feed to "
                             "minimum"],
        ["Jam / stall", f"> {lc.jam_level*100:.0f} % P_n for {lc.jam_time:g} s OR blade speed < "
                        f"{lc.jam_speed*100:.0f} % -> feed stop + reverse {lc.jam_reverse*1e3:.0f} mm"],
        ["Band slip / breakage", f"speed sensors on both wheels, deviation > {lc.slip_limit*100:.0f} % -> "
                                 "blade stop"],
    ])

    # ------------------------------------------------------------------ 2.9 sensitivity
    rep.h3("2.9 Sensitivity to the specific cutting energy (selected motor)")
    rows = []
    for ks in (0.8, 1.0, 1.25):
        ev = _evaluate_motor(m, geoms, blade, t0, k_scale=ks, ctrl=lc)
        sims = [ev["cases"][p.key][pl]["sim"] for p in DESIGN_LOAD_CASES for pl in PLANES]
        rows.append([f"x{ks:.2f}", *(f"{ev['cases'][p.key]['pph']:.0f}" for p in DESIGN_LOAD_CASES),
                     f"{max(s['speed_dip'] for s in sims)*100:.1f} %",
                     f"{max(s['traction_util'] for s in sims)*100:.0f} %"])
    rep.table(["k_wood & k_nail", "Capacity A", "Capacity B", "Capacity C", "Max speed dip",
               "Max traction util."],
              rows)

    res["cutting"].update(
        motor=dict(power=m.power, rpm=m.rpm, current=m.current, frame=m.frame,
                   torque=drive.T_n, inertia=m.inertia),
        inertia=dict(J_wheel=drive.J_wheel, J_A=drive.J_A, J_B=drive.J_B,
                     J_total_wheel=drive.J_total, J_total_motor=j_m),
        kinetic_energy=e_kin, run_up_time=t_acc, braking_time=t_b, brake_torque_motor=brake_torque,
        braking_power_peak=p_br_peak, v_belts=n_belts, vfd_frequency=freq,
        entry_feed_max=v_entry_max, entry_feed=lc.v_entry,
        load_control=dict(setpoint=lc.setpoint, v_entry=lc.v_entry, entry_length=lc.entry_length,
                          tau_filter=lc.tau_filter, ki=lc.ki, a_dec=lc.a_dec, a_acc=lc.a_acc,
                          memory_factor=lc.memory_factor, learn_threshold=lc.learn_threshold,
                          learn_settle=lc.learn_settle, power_feed_exponent=lc.power_feed_exponent,
                          speed_guard=lc.speed_guard, p_idle_motor=_p_idle_motor(),
                          overload_level=lc.overload_level, overload_time=lc.overload_time,
                          jam_level=lc.jam_level, jam_time=lc.jam_time, jam_speed=lc.jam_speed,
                          jam_reverse=lc.jam_reverse, slip_limit=lc.slip_limit),
        target_pph=TARGET_PPH,
        saw_capacity={p.key: sel["cases"][p.key]["pph"] for p in DESIGN_LOAD_CASES},
        rms_power={p.key: sel["cases"][p.key]["rms_power"] for p in DESIGN_LOAD_CASES},
        max_avg_cut_force=agg["fc_avg"], max_avg_feed_force=agg["ff_avg"],
        max_design_band_force_A=agg["fband"], max_design_cut_force_peak=agg["fc_peak"],
        max_design_feed_force_peak=agg["ff_peak"],
        passes_per_hour_design=PROCESS.passes_per_pallet * TARGET_PPH * CAPACITY_MARGIN,
        cases={p.key: {pl: dict(v=sel["cases"][p.key][pl]["sim"]["v_mean"],
                                f_cut=sel["cases"][p.key][pl]["sim"]["f_cut_mean"],
                                f_feed=sel["cases"][p.key][pl]["sim"]["f_feed_mean"],
                                f_feed_peak=sel["cases"][p.key][pl]["sim"]["feed_force_peak"],
                                p_motor=sel["cases"][p.key][pl]["sim"]["p_motor_mean"])
                       for pl in PLANES} for p in DESIGN_LOAD_CASES},
    )
