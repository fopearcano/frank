"""
Blade geometry, tension forces, stresses, traction capacity and stiffness.

Part 1 (run): static quantities, needed by the cutting-head sizing.
Part 2 (run_load_checks): checks under the cutting loads computed later.
"""
from __future__ import annotations

import math

from frank_inputs import BLADES, DESIGN_BLADE, HEAD, PROCESS, C_VERT_NET, BladeSpec


def wheel_center_distance() -> float:
    """Wheel inner rims must clear the cutting zone plus guide arms on each side."""
    return PROCESS.clear_cutting_width + 2 * PROCESS.guide_margin + HEAD.wheel_diameter


def blade_length() -> float:
    return 2 * wheel_center_distance() + math.pi * HEAD.wheel_diameter


def strand_tension(blade: BladeSpec, sigma: float) -> float:
    return sigma * blade.width * blade.thickness


def euler_factor() -> float:
    return math.exp(HEAD.tyre_friction * math.radians(HEAD.wrap_angle_deg))


def traction_capacity(t0: float) -> float:
    """Max force difference one wheel can transmit with T1 + T2 = 2*T0 (Euler-Eytelwein)."""
    e = euler_factor()
    return 2 * t0 * (e - 1) / (e + 1)


def bending_stress(blade: BladeSpec) -> float:
    return blade.E * blade.thickness / (HEAD.wheel_diameter + blade.thickness)


def run(rep, res) -> None:
    D = HEAD.wheel_diameter
    C, L = wheel_center_distance(), blade_length()
    v = HEAD.blade_speed_nom
    rep.h2("1. Blade, wheels and tension")
    rep.p(f"Wheel centre distance C = {C*1e3:.0f} mm (clear cutting width "
          f"{PROCESS.clear_cutting_width*1e3:.0f} mm + 2 x {PROCESS.guide_margin*1e3:.0f} mm guide "
          f"arms + D {D*1e3:.0f} mm). Blade length L = 2C + pi*D = **{L*1e3:.0f} mm**. "
          f"Flexure rate at {v:.0f} m/s: {2*v/L:.2f} bends/s ({2*v/L*3600:.0f} /h).")
    rows, out = [], {"wheel_center_distance": C, "blade_length": L,
                     "euler_factor": euler_factor(), "flexures_per_hour": 2 * v / L * 3600}
    for b in BLADES:
        A = b.width * b.thickness
        t_min, t_nom, t_max = (strand_tension(b, s) for s in (b.sigma_min, b.sigma_nom, b.sigma_max))
        s_b = bending_stress(b)
        k_vert = 4 * t_nom / PROCESS.guide_span
        cap = traction_capacity(t_nom)
        elong = t_nom * L / (b.E * A)
        out[b.key] = dict(area=A, T_min=t_min, T_nom=t_nom, T_max=t_max,
                          carriage_force_min=2 * t_min, carriage_force_nom=2 * t_nom,
                          carriage_force_max=2 * t_max, sigma_bending=s_b,
                          sigma_static_max=b.sigma_nom + s_b, D_over_t=D / b.thickness,
                          traction_capacity=cap, k_vertical=k_vert, elastic_elongation=elong)
        rows.append([b.key, A * 1e6, f"{t_min/1e3:.2f} / {t_nom/1e3:.2f} / {t_max/1e3:.2f}",
                     2 * t_nom / 1e3, s_b / 1e6, (b.sigma_nom + s_b) / 1e6, D / b.thickness,
                     cap / 1e3, k_vert / 1e3, elong * 1e3])
    rep.table(["Blade", "A [mm2]", "T strand min/nom/max [kN]", "Carriage 2T nom [kN]",
               "sigma_bend [MPa]", "sigma_t+b [MPa]", "D/t", "Traction cap/wheel [kN]",
               "k_vert [N/mm]", "Elastic stretch [mm]"], rows)
    rep.bullets([
        "Tension stress range 175-240 MPa (bi-metal <= 1-1/4\": 25-35 ksi), nominal 210-220 MPa.",
        f"Traction (Euler-Eytelwein) with mu = {HEAD.tyre_friction} on PU tyre, wrap "
        f"{HEAD.wrap_angle_deg:.0f} deg: e^(mu*theta) = {euler_factor():.2f}. Mist oil must be kept "
        "off the tyres (wipers + mist nozzle aiming), untyred cast iron (mu~0.15) would halve traction.",
        "D/t = 545 (1.1 mm) is acceptable for bi-metal bands (common practice D/t >= ~450-500); "
        "the 0.9 mm blade (D/t = 667) gives longer fatigue life.",
        "k_vert = 4T/L_guides: string stiffness of the cutting strand at mid-span (band bending "
        "stiffness about its weak axis is negligible).",
    ])
    res["blade"] = out


def run_load_checks(rep, res) -> None:
    """Back-bow, vertical deflection and peak strand stress under cutting loads."""
    b = DESIGN_BLADE
    bd = res["blade"][b.key]
    cut = res["cutting"]
    L_g = PROCESS.guide_span
    T0 = bd["T_nom"]
    f_c_avg = cut["max_avg_cut_force"]
    f_f_avg = cut["max_avg_feed_force"]
    f_a_peak = cut["max_design_band_force_A"]
    # In-plane back-bow: tensioned string || clamped beam (strong axis), uniform load
    w = f_f_avg / L_g
    d_string = w * L_g ** 2 / (8 * T0)
    I_strong = b.thickness * b.width ** 3 / 12
    d_beam = w * L_g ** 4 / (384 * b.E * I_strong)
    d_bow = 1 / (1 / d_string + 1 / d_beam)
    # Vertical deflection under the NET out-of-plane force, point load at mid-span
    f_v = C_VERT_NET * f_c_avg
    d_v = f_v / bd["k_vertical"]
    f_v_1mm = bd["k_vertical"] * 1e-3
    # Peak stress on the tight side at the drive wheel
    sigma_peak = (T0 + f_a_peak / 2) / bd["area"] + bd["sigma_bending"]
    rep.h3("Blade checks under cutting load (design blade " + b.key + ")")
    rep.table(["Check", "Value", "Note"], [
        ["In-plane back-bow at mid-span", f"{d_bow*1e3:.1f} mm",
         f"avg thrust {f_f_avg:.0f} N spread over guide span {L_g:.2f} m"],
        ["Vertical deflection at mid-span", f"{d_v*1e3:.2f} mm",
         f"F_v,net = {C_VERT_NET} x F_c,avg = {f_v:.0f} N (tooth-set asymmetry)"],
        ["Vertical force for 1 mm deflection", f"{f_v_1mm:.0f} N", "string stiffness 4T/L"],
        ["Peak tight-side stress at drive wheel", f"{sigma_peak/1e6:.0f} MPa",
         "tension + bending + design band-force peak"],
    ])
    rep.bullets([
        "Back-bow of a few mm is tolerated by the back-up rollers of the guides; it is in the "
        "blade plane and does not change cut height. Sharp blades keep it low.",
        "Vertical stiffness of the 1.5 m free strand is low (string effect only): cut-height "
        "accuracy relies on nominal tension, guides close to the pallet edges, symmetric tooth set "
        "and the kerf itself guiding the band between deck board and stringer. Target +/-1.5 mm; "
        "a blade-height laser check at the outfeed is recommended for the PLC (dull-blade alarm).",
    ])
    res["blade_checks"] = dict(back_bow=d_bow, vertical_deflection=d_v,
                               vertical_force_1mm=f_v_1mm, sigma_peak=sigma_peak)
