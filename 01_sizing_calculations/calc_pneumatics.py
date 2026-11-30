"""
Pneumatic cylinder sizing for FRANK (6-8 bar line, no hydraulic power unit):
  * blade tensioner (constant-force pneumatic tension through a lever),
  * hold-down pressure rollers,
  * compressed-air consumption.
Cylinders: ISO 15552, double acting, adjustable cushioning, magnetic piston.
"""
from __future__ import annotations

import math

from frank_inputs import (BLADE_27, BLADE_34, BLADES, C_VERT, FLIPPER, G, ISO15552_BORES, TARGET_PPH,
                          ISO15552_STROKES, P_ATM_BAR, PNEU, PROCESS)

BAR = 1e5


def area(d: float) -> float:
    return math.pi * d * d / 4


def next_stroke(s: float) -> float:
    for x in ISO15552_STROKES:
        if x >= s - 1e-9:
            return x
    raise ValueError(f"stroke {s*1e3:.0f} mm exceeds catalogue")


def _tensioner(rep, res) -> dict:
    bd = res["blade"]
    L = bd["blade_length"]
    f_max = bd[BLADE_34.key]["carriage_force_max"]
    f_min = bd[BLADE_27.key]["carriage_force_min"]
    elong = max(bd[b.key]["T_max"] * L / (b.E * b.width * b.thickness) for b in BLADES)
    thermal = BLADE_34.alpha_th * PNEU.tension_delta_temp * L
    s_carr = (PNEU.tension_blade_change_slack + elong / 2 + PNEU.tension_blade_length_tol
              + thermal / 2 + PNEU.tension_stroke_margin)
    p_lim = PNEU.p_design_max_bar * BAR
    rows, options = [], []
    for ratio in PNEU.tension_lever_ratios:
        eta_l = 1.0 if ratio == 1.0 else PNEU.tension_lever_efficiency
        fc_max, fc_min = f_max / (ratio * eta_l), f_min / (ratio * eta_l)
        stroke = next_stroke(s_carr * ratio)
        for d, rod in ISO15552_BORES:
            a = area(d) * PNEU.eta_static
            p_max, p_min = fc_max / a, fc_min / a
            if p_max <= p_lim:
                ok_min = p_min >= PNEU.p_regulator_min_bar * BAR
                options.append(dict(ratio=ratio, bore=d, rod=rod, stroke=stroke, p_max=p_max,
                                    p_min=p_min, f_cyl_max=fc_max, ok=ok_min))
                rows.append([f"1:{ratio:g}" if ratio != 1 else "direct", f"Ø{d*1e3:.0f}/{rod*1e3:.0f}",
                             f"{stroke*1e3:.0f}", fc_max / 1e3, p_max / BAR, p_min / BAR,
                             "ok" if ok_min else "p_min too low"])
                break
    sel = min((o for o in options if o["ok"]), key=lambda o: (o["bore"], o["ratio"]))
    rep.h3("3.1 Blade tensioner")
    rep.p(f"Constant-force pneumatic tension on the idler-wheel carriage (linear guides). Carriage "
          f"force = 2T: {f_min/1e3:.1f} kN ({BLADE_27.key} @ {BLADE_27.sigma_min/1e6:.0f} MPa) to "
          f"{f_max/1e3:.1f} kN ({BLADE_34.key} @ {BLADE_34.sigma_max/1e6:.0f} MPa). Carriage stroke = "
          f"blade-change slack {PNEU.tension_blade_change_slack*1e3:.0f} + stretch/2 {elong/2*1e3:.1f} + "
          f"length tol. {PNEU.tension_blade_length_tol*1e3:.0f} + thermal/2 {thermal/2*1e3:.1f} + margin "
          f"{PNEU.tension_stroke_margin*1e3:.0f} = **{s_carr*1e3:.0f} mm**. Pressure limit for sizing "
          f"{PNEU.p_design_max_bar} bar (line min {PNEU.p_supply_min_bar} bar).")
    rep.table(["Lever", "Smallest bore/rod", "Cyl. stroke [mm]", "F_cyl max [kN]",
               "p @ max tension [bar]", "p @ min tension [bar]", "Status"], rows)
    set_rows = []
    for b in BLADES:
        for label, sig in (("min", b.sigma_min), ("nom", b.sigma_nom), ("max", b.sigma_max)):
            f_c = 2 * sig * b.width * b.thickness / (sel["ratio"] * PNEU.tension_lever_efficiency)
            set_rows.append([b.key, f"{label} {sig/1e6:.0f} MPa", f_c / 1e3,
                             f_c / (area(sel["bore"]) * PNEU.eta_static) / BAR])
    a_sel = area(sel["bore"])
    v_cyl = a_sel * sel["stroke"] / 2
    dv = a_sel * PNEU.tension_carriage_disturbance * sel["ratio"]
    dp_rel = dv / (PNEU.tension_reservoir + v_cyl)
    rep.p(f"**Selected: ISO 15552 Ø{sel['bore']*1e3:.0f}/{sel['rod']*1e3:.0f} x "
          f"{sel['stroke']*1e3:.0f} mm, lever 1:{sel['ratio']:g}** (smallest bore within the pressure "
          "limit). Precision regulator setpoints (manual self-relieving precision regulator, set per "
          "blade from the table shown on the HMI; D-17 replaces the proportional regulator):")
    rep.table(["Blade", "Tension stress", "F_cyl [kN]", "p_set [bar]"], set_rows)
    rep.bullets([
        f"Dedicated {PNEU.tension_reservoir*1e3:.0f} L reservoir behind a check valve: with supply lost, a "
        f"{PNEU.tension_carriage_disturbance*1e3:.0f} mm carriage movement changes tension by "
        f"{dp_rel*100:.1f} % (isothermal) - tension is held during the SS1 stop.",
        "Analogue pressure transducer (tension monitoring, start interlock) + carriage position "
        "sensor (blade-break detection) feed the safety logic.",
        "Blade break: carriage runs to its cushioned end stop; one-way flow control limits speed.",
    ])
    setpoints = {b.key: {lab: 2 * sig * b.width * b.thickness
                         / (sel["ratio"] * PNEU.tension_lever_efficiency)
                         / (area(sel["bore"]) * PNEU.eta_static) / BAR
                         for lab, sig in (("min", b.sigma_min), ("nom", b.sigma_nom), ("max", b.sigma_max))}
                 for b in BLADES}
    sel.update(carriage_stroke=s_carr, reservoir_dp_rel=dp_rel, setpoints_bar=setpoints)
    return sel


def _hold_down(rep, res) -> dict:
    cut = res["cutting"]
    fc_peak, fc_avg = cut["max_design_cut_force_peak"], cut["max_avg_cut_force"]
    n_near = PNEU.hd_rollers_near_blade
    f1 = PNEU.hd_safety * C_VERT * fc_peak / n_near
    f2 = (PNEU.hd_safety * (1 - 0.5) * fc_avg / (PNEU.hd_mu_top + PNEU.hd_mu_bottom)) / n_near
    f3 = PNEU.hd_min_roller_force
    f_roll = max(f1, f2, f3)
    w_roll = PNEU.hd_roller_mass * G
    f_cyl = max((f_roll - w_roll) / PNEU.hd_cyl_per_roller, 0.0)
    p_lim = PNEU.p_design_max_bar * BAR
    sel = None
    for d, rod in ISO15552_BORES:
        if f_cyl / (area(d) * PNEU.eta_dynamic) <= p_lim:
            f_up = p_lim * (area(d) - area(rod)) * PNEU.eta_dynamic
            if f_up >= PNEU.hd_lift_safety * w_roll / PNEU.hd_cyl_per_roller:
                sel = dict(bore=d, rod=rod)
                break
    if sel is None:
        raise RuntimeError("no hold-down bore found")
    d, rod = sel["bore"], sel["rod"]
    p_op = f_cyl / (area(d) * PNEU.eta_dynamic)
    stroke_req = ((PROCESS.pallet_height_max + PNEU.hd_clearance_up)
                  - (PROCESS.pallet_height_min - PNEU.hd_overtravel_down))
    stroke = next_stroke(stroke_req * 1.1)
    f_roll_max = PNEU.hd_cyl_per_roller * p_lim * area(d) * PNEU.eta_dynamic + w_roll
    f_up = p_lim * (area(d) - area(rod)) * PNEU.eta_dynamic
    rep.h3("3.2 Hold-down pressure rollers")
    rep.p(f"{PNEU.hd_rollers} PU-coated rollers Ø150 mm (2 before, 2 after the blade), "
          f"{PNEU.hd_cyl_per_roller} cylinders each on guided arms. Rollers are lifted by the PLC "
          "before the pallet arrives (height measured at infeed) and lowered once the leading "
          "edge is underneath: no impact, no wedge-up.")
    rep.table(["Requirement per roller (near blade)", "Force [N]"], [
        [f"R1 vertical cutting force: SF {PNEU.hd_safety} x {C_VERT} x F_c,peak {fc_peak:.0f} N / {n_near}", f1],
        [f"R2 lateral drag (50 % by friction): SF x 0.5 x F_c,avg {fc_avg:.0f} N / (mu_top+mu_bot) / {n_near}", f2],
        ["R3 practical minimum (warped boards, vibration)", f3],
        ["Required roller force (max)", f_roll],
        [f"Roller + arm weight ({PNEU.hd_roller_mass:.0f} kg) contributes", w_roll],
        ["Required force per cylinder", f_cyl],
    ])
    rep.p(f"**Selected: {PNEU.hd_rollers*PNEU.hd_cyl_per_roller} x ISO 15552 Ø{d*1e3:.0f}/{rod*1e3:.0f} "
          f"x {stroke*1e3:.0f} mm.** Required stroke {stroke_req*1e3:.0f} mm (pallet height "
          f"{PROCESS.pallet_height_min*1e3:.0f}-{PROCESS.pallet_height_max*1e3:.0f} mm + clearances). "
          f"Operating pressure {p_op/BAR:.1f} bar (adjustable up to {PNEU.p_design_max_bar} bar -> "
          f"{f_roll_max:.0f} N per roller); lift force {f_up:.0f} N per cylinder vs. "
          f"{w_roll/PNEU.hd_cyl_per_roller:.0f} N weight share.")
    sel.update(stroke=stroke, stroke_req=stroke_req, p_op=p_op, roller_force_req=f_roll,
               roller_force_max=f_roll_max, total_force_max=PNEU.hd_rollers * f_roll_max,
               n_cyl=PNEU.hd_rollers * PNEU.hd_cyl_per_roller)
    return sel


def _air(rep, res, tens, hd) -> dict:
    passes_h = res["cutting"]["passes_per_hour_design"]
    p_abs_ratio = (PNEU.p_design_max_bar + P_ATM_BAR) / P_ATM_BAR
    d, rod = hd["bore"], hd["rod"]
    v_double = (2 * area(d) - area(rod)) * hd["stroke"]
    q_hd = hd["n_cyl"] * v_double * p_abs_ratio * PNEU.dead_volume_factor * passes_h / 60 * 1e3
    q_mist = PNEU.mist_nozzles * PNEU.mist_nozzle_NL_min
    q_blow = PNEU.blow_nozzles * PNEU.blow_nozzle_NL_min * PNEU.blow_duty
    q_tens = (2 * area(tens["bore"]) - area(tens["rod"])) * tens["stroke"] * p_abs_ratio * 1e3 * 4 / 60
    q_sum = q_hd + q_mist + q_blow + q_tens
    q_tot = q_sum * PNEU.leakage_factor
    p_comp = q_tot / 1e3 * PNEU.compressor_kW_per_m3_min
    rep.h3("3.3 Compressed-air consumption")
    rep.table(["Consumer", "NL/min", "Basis"], [
        ["Hold-down cylinders", q_hd, f"{hd['n_cyl']} cyl., 1 double stroke/pass, {passes_h:.0f} passes/h (target x margin), "
                                      f"{PNEU.p_design_max_bar} bar, dead volume x{PNEU.dead_volume_factor}"],
        ["Micro-mist blade lubrication", q_mist, f"{PNEU.mist_nozzles} nozzles x {PNEU.mist_nozzle_NL_min:.0f} NL/min"],
        ["Chip blow-off (wheel tyres / guides)", q_blow, f"{PNEU.blow_duty*100:.0f} % duty"],
        ["Blade tensioner", q_tens, "4 strokes/h (blade changes, start-ups)"],
        ["Total incl. leakage", q_tot, f"x{PNEU.leakage_factor}"],
    ])
    f = FLIPPER
    v_cyc = (2 * area(f.bore) - area(f.rod)) * f.stroke * (f.p_bar + P_ATM_BAR) / P_ATM_BAR
    q_fd = f.cylinders * v_cyc * PNEU.dead_volume_factor * TARGET_PPH / 60 * 1e3 * PNEU.leakage_factor
    rep.p(f"Provision for the future turnover flipper FD-01 (not installed): {f.cylinders} x ISO 15552 "
          f"Ø{f.bore*1e3:.0f} x {f.stroke*1e3:.0f}, 1 flip per pallet -> +{q_fd:.0f} NL/min; with FD-01 "
          f"the demand becomes {(q_tot + q_fd)/1e3:.2f} m3/min. Keep {f.spare_valves} spare valve positions "
          "on the valve terminal.")
    rep.p(f"Air demand ≈ **{q_tot/1e3:.2f} m3/min FAD** -> ~{p_comp:.1f} kW of compressor power "
          f"at 7-8 bar (existing workshop line 6-8 bar).")
    return dict(q_hold_down=q_hd, q_mist=q_mist, q_blow=q_blow, q_total=q_tot, compressor_kW=p_comp,
                q_flipper_provision=q_fd)


def run(rep, res) -> None:
    rep.h2("3. Pneumatic cylinders and air consumption")
    tens = _tensioner(rep, res)
    hd = _hold_down(rep, res)
    air = _air(rep, res, tens, hd)
    res["pneumatics"] = dict(tensioner=tens, hold_down=hd, air=air)
