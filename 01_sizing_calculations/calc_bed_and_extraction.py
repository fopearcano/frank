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


def _extraction(rep, res) -> dict:
    e = EXTRACTION
    q_slot = PROCESS.clear_cutting_width * e.slot_width * e.slot_velocity
    q = q_slot + e.hopper_flow + 2 * e.housing_flow
    d_sel = max(d for d in e.duct_diameters if q / (math.pi * d * d / 4) >= e.duct_velocity_design)
    v_duct = q / (math.pi * d_sel ** 2 / 4)
    p_fan = q * e.system_pressure / e.fan_efficiency
    rep.h3("5.2 Chip and dust extraction")
    rep.table(["Item", "Value", "Note"], [
        ["Slot hood at the cut line", f"{q_slot*3600:.0f} m3/h",
         f"{PROCESS.clear_cutting_width*1e3:.0f} x {e.slot_width*1e3:.0f} mm at {e.slot_velocity:.0f} m/s"],
        ["Chip hopper under the cut", f"{e.hopper_flow*3600:.0f} m3/h", "nail fragments drop into a drawer"],
        ["Wheel housings (2)", f"{2*e.housing_flow*3600:.0f} m3/h", "keeps chips and mist off the tyres"],
        ["Total airflow", f"**{q*3600:.0f} m3/h**", ""],
        ["Machine outlet", f"Ø{d_sel*1e3:.0f} mm, {v_duct:.1f} m/s",
         f"EN 12779: >= {e.duct_velocity_dry:.0f} m/s dry chips, >= {e.duct_velocity_wet:.0f} m/s wet"],
        ["Pressure loss on the machine", f"~{e.machine_pressure_loss:.0f} Pa", "to confirm in Phase 2"],
        ["Dedicated fan (if no central system)", f"~{p_fan/1e3:.1f} kW", f"{e.system_pressure:.0f} Pa total"],
    ])
    rep.bullets(["Hardwood dust (oak/beech) is carcinogenic, EU occupational limit 2 mg/m3: "
                 "extraction must run interlocked with the blade (blade start only with airflow OK)."])
    return dict(airflow=q, outlet_d=d_sel, duct_velocity=v_duct, fan_power=p_fan)


def run(rep, res) -> None:
    rep.h2("5. Bed height adjustment and extraction")
    res["bed_adjust"] = _bed(rep, res)
    res["extraction"] = _extraction(rep, res)
