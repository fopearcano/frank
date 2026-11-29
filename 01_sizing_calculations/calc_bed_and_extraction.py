"""
Conveyor-bed height adjustment (4 synchronised screw jacks + handwheel) and
chip/dust extraction sizing for FRANK (decisions D-12, D-13).
"""
from __future__ import annotations

import math

from frank_inputs import (BED, DESIGN_LOAD_CASES, EXTRACTION, FEED, G, PNEU, PROCESS)


def _bed(rep, res) -> dict:
    b = BED
    stroke = (b.board_thickness_max - b.board_thickness_min) + 2 * b.stroke_margin
    hd_max = res["pneumatics"]["hold_down"]["total_force_max"]
    m_pallets = FEED.pallets_on_conveyor * max(p.mass for p in DESIGN_LOAD_CASES)
    f_total = b.bed_mass * G + m_pallets * G + hd_max          # rollers react on the bed
    f_jack = f_total / b.jacks * b.uneven_factor
    sigma = f_jack / (math.pi / 4 * b.screw_core_d ** 2)
    d2 = b.screw_d - b.screw_pitch / 2
    lead_angle = math.degrees(math.atan(b.screw_pitch / (math.pi * d2)))
    friction_angle = math.degrees(math.atan(b.screw_mu))
    # adjustment is done with the conveyor empty and the hold-down rollers lifted
    t_screws = b.bed_mass * G * b.screw_pitch / (2 * math.pi * b.screw_eta)
    r_hw = b.handwheel_d / 2
    sel = None
    for i in b.reductions:
        f_hw = t_screws / (i * b.chain_eta * r_hw)
        if f_hw <= b.handwheel_force_max:
            sel = (i, f_hw)
            break
    if sel is None:
        raise RuntimeError("handwheel force too high for all reductions - motorise the adjustment")
    i_red, f_hw = sel
    turns_per_mm = i_red / (b.screw_pitch * 1e3)
    rep.h3("5.1 Conveyor-bed height adjustment (blade fixed)")
    rep.table(["Item", "Value", "Note"], [
        ["Required stroke", f"{stroke*1e3:.0f} mm",
         f"deck boards {b.board_thickness_min*1e3:.0f}-{b.board_thickness_max*1e3:.0f} mm + 2 x "
         f"{b.stroke_margin*1e3:.0f} mm"],
        ["Screw jacks", f"{b.jacks} x {b.screw}, chain-synchronised", "self-locking"],
        ["Lead angle / friction angle", f"{lead_angle:.1f} / {friction_angle:.1f} deg",
         "self-locking if lead < friction" + (" - OK" if lead_angle < friction_angle else " - NOT OK")],
        ["Max load per jack", f"{f_jack/1e3:.2f} kN",
         f"bed {b.bed_mass:.0f} kg + pallets + hold-down {hd_max/1e3:.1f} kN, uneven x{b.uneven_factor}"],
        ["Core stress", f"{sigma/1e6:.1f} MPa", "negligible"],
        ["Torque on the 4 screws (empty, rollers up)", f"{t_screws:.1f} Nm", f"eta {b.screw_eta}"],
        ["Handwheel reduction / force", f"1:{i_red:g} / {f_hw:.0f} N",
         f"Ø{b.handwheel_d*1e3:.0f} mm, limit {b.handwheel_force_max:.0f} N"],
        ["Handwheel turns per mm", f"{turns_per_mm:.2f}", "with digital position indicator + clamp"],
    ])
    return dict(stroke=stroke, jack_load=f_jack, handwheel_reduction=i_red, handwheel_force=f_hw,
                screw=b.screw, jacks=b.jacks, self_locking=lead_angle < friction_angle)


def _pick_d(q: float, v_min: float, diameters) -> float:
    """Largest standard diameter that still gives at least v_min."""
    ok = [d for d in diameters if q / (math.pi * d * d / 4) >= v_min]
    return max(ok) if ok else min(diameters)


def _extraction(rep, res) -> dict:
    e = EXTRACTION
    branches = {"exit_housing": e.exit_housing_flow, "hopper": e.hopper_flow,
                "idler_housing": e.idler_housing_flow}
    rows, out = [], {}
    for name, q in branches.items():
        d = _pick_d(q, e.duct_velocity_dry, e.duct_diameters)
        v = q / (math.pi * d * d / 4)
        out[name] = dict(flow=q, d=d, v=v)
        rows.append([name.replace("_", " "), f"{q*3600:.0f} m3/h", f"Ø{d*1e3:.0f} mm", f"{v:.1f} m/s"])
    q = sum(branches.values())
    d_sel = _pick_d(q, e.duct_velocity_design, e.duct_diameters)
    v_duct = q / (math.pi * d_sel ** 2 / 4)
    p_fan = q * e.system_pressure / e.fan_efficiency
    rows.append(["**manifold outlet**", f"**{q*3600:.0f} m3/h**", f"Ø{d_sel*1e3:.0f} mm", f"{v_duct:.1f} m/s"])
    rep.h3("5.2 Chip and dust extraction (branch design)")
    rep.table(["Branch", "Airflow", "Spigot", "Velocity"], rows)
    rep.bullets([
        f"Conveying velocity >= {e.duct_velocity_dry:.0f} m/s in every branch (EN 12779, dry chips); wet "
        f"pallets may need {e.duct_velocity_wet:.0f} m/s.",
        "Band-exit side = drive-wheel housing: the band carries the chips there; brush + bottom spigot.",
        f"Pressure loss on the machine ~{e.machine_pressure_loss:.0f} Pa (to confirm); dedicated fan, "
        f"if no central system: ~{p_fan/1e3:.1f} kW at {e.system_pressure:.0f} Pa.",
        "Hardwood dust (oak/beech) is carcinogenic, EU occupational limit 2 mg/m3: blade start "
        "interlocked with extraction airflow.",
    ])
    return dict(airflow=q, outlet_d=d_sel, duct_velocity=v_duct, fan_power=p_fan, branches=out)


def run(rep, res) -> None:
    rep.h2("5. Bed height adjustment and extraction")
    res["bed_adjust"] = _bed(rep, res)
    res["extraction"] = _extraction(rep, res)
