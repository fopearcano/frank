"""
Feed conveyor and gearmotor sizing for FRANK.

Lower chain conveyor (2 strands ISO 606 16B-1 with pushers) carries the
pallet into the blade; the separated frame rides on a synchronous upper
outfeed conveyor driven by the same gearmotor. The feed VFD speed (2-15
m/min) is set by the PLC load controller of the cutting motor.
"""
from __future__ import annotations

import math

from frank_inputs import (DESIGN_LOAD_CASES, FEED, FEED_MOTORS, G, HEAD, PROCESS)

M_MIN = 60.0


def thermal_derating(f_hz: float) -> float:
    """Self-ventilated motor on VFD: permissible continuous torque fraction (typical curve)."""
    return min(1.0, 0.55 + 0.45 * f_hz / 50.0)


def run(rep, res) -> None:
    rep.h2("4. Feed conveyor and gearmotor")
    z, p = FEED.sprocket_teeth, FEED.chain_pitch
    d_p = p / math.sin(math.pi / z)
    r_s = d_p / 2
    n_out_vmax = PROCESS.feed_max / (math.pi * d_p) * 60
    i_req = FEED.motor_rpm_50hz / n_out_vmax
    i_sel = max(i for i in FEED.gear_ratios if i <= i_req)
    v_50 = FEED.motor_rpm_50hz / i_sel * math.pi * d_p / 60

    def f_of(v):
        return v / v_50 * 50.0

    # Chain layout: pushers at fixed pitch -> loop length = n * pusher pitch
    loop = FEED.pushers_per_strand * PROCESS.pusher_pitch
    c_lower = (loop - math.pi * d_p) / 2
    links = round(loop / p)
    eta_line = FEED.eta_chain * (FEED.eta_outfeed if FEED.upper_strands else 1.0)
    chain_len = FEED.lower_strands * loop + FEED.upper_strands * (2 * FEED.upper_length + math.pi * d_p)
    f_chain = FEED.mu_chain_guide * chain_len * FEED.chain_mass * G   # carrying + return strands
    n_hd = res["pneumatics"]["hold_down"]["total_force_max"]
    f_hd = FEED.mu_chain_guide * n_hd
    cut = res["cutting"]

    rep.h3("4.1 Kinematics and reduction ratio")
    rep.table(["Item", "Value"], [
        ["Chain / sprocket", f"{FEED.chain}, z = {z}, pitch Ø {d_p*1e3:.1f} mm"],
        ["Sprocket speed at 15 m/min", f"{n_out_vmax:.1f} rpm"],
        ["Gear ratio required / selected", f"{i_req:.1f} / **{i_sel:g}** (helical-bevel)"],
        ["Feed at 50 Hz", f"{v_50*M_MIN:.2f} m/min"],
        ["VFD frequency 2 / 15 m/min", f"{f_of(PROCESS.feed_min):.1f} / {f_of(PROCESS.feed_max):.1f} Hz"],
        ["Pusher pitch", f"{PROCESS.pusher_pitch*1e3:.0f} mm ({PROCESS.pusher_pitch/p:.0f} links), "
                         f"{FEED.pushers_per_strand} pushers/strand"],
        ["Lower conveyor", f"{links} links/strand, sprocket centres {c_lower*1e3:.0f} mm"],
        ["Outfeed (frame) conveyor",
         (f"{FEED.upper_strands} strands, {FEED.upper_length*1e3:.0f} mm, 1:1 chain-coupled"
          if FEED.upper_strands else
          "none: after the cut the frame rests on the released deck boards, which the lower "
          "chains carry out (outfeed hold-down rollers keep it in place)")],
    ])

    # Forces per DLC (governing = top pass at controlled feed)
    rows, worst = [], None
    for pal in DESIGN_LOAD_CASES:
        top = cut["cases"][pal.key]["top"]
        v = top["v"]
        f_pal = FEED.mu_chain_guide * FEED.pallets_on_conveyor * pal.mass * G
        f_side = FEED.mu_side_guide * FEED.side_guide_share * top["f_cut"]
        f_fric = f_chain + f_pal + f_hd
        f_cont = f_fric + f_side + top["f_feed"]
        m_move = FEED.pallets_on_conveyor * pal.mass + chain_len * FEED.chain_mass
        f_acc = m_move * PROCESS.feed_max / FEED.accel_time
        f_start = FEED.static_factor * f_fric + f_side + top["f_feed"] + f_acc
        f_peak = f_fric + f_side + max(cut["cases"][pal.key][pl]["f_feed_peak"] for pl in ("top", "bottom"))
        t_cont = f_cont * r_s / eta_line
        case = dict(v=v, f_hz=f_of(v), f_cont=f_cont, f_start=f_start, f_peak=f_peak,
                    t_cont=t_cont, t_start=f_start * r_s / eta_line, t_peak=f_peak * r_s / eta_line,
                    p_out=f_cont * v / eta_line)
        rows.append([pal.key, v * M_MIN, f_chain, f_pal, f_hd, f_side, top["f_feed"], f_cont,
                     f_start, f_peak])
        if worst is None or case["t_cont"] > worst["t_cont"]:
            worst = case
        res.setdefault("feed_cases", {})[pal.key] = case
    rep.h3("4.2 Feed forces (top-deck pass at controlled feed)")
    rep.table(["DLC", "Feed [m/min]", "Chains [N]", "Pallets [N]", "Hold-down [N]", "Side guide [N]",
               "Cutting thrust [N]", "Continuous [N]", "Break-away [N]", "Design peak [N]"], rows)

    # Gearmotor selection
    sel_rows, sel = [], None
    a_case = res["feed_cases"]["DLC-A"]
    p_a_vmax = a_case["f_cont"] * PROCESS.feed_max / eta_line / FEED.eta_gear
    for m in FEED_MOTORS:
        t_out_n = m.power / (m.rpm * 2 * math.pi / 60) * i_sel * FEED.eta_gear
        checks = []
        for k, c in res["feed_cases"].items():
            checks.append(c["t_cont"] <= t_out_n * thermal_derating(c["f_hz"]))
        c_cont = all(checks)
        c_start = max(c["t_start"] for c in res["feed_cases"].values()) <= HEAD.vfd_overload * t_out_n
        c_peak = max(c["t_peak"] for c in res["feed_cases"].values()) <= HEAD.vfd_overload * t_out_n
        c_pow = p_a_vmax <= m.power
        ok = c_cont and c_start and c_peak and c_pow
        sel_rows.append([f"{m.power/1e3:g} kW {m.frame}", t_out_n, "ok" if c_cont else "fail",
                         "ok" if c_start else "fail", "ok" if c_peak else "fail",
                         "ok" if c_pow else "fail", "PASS" if ok else "fail"])
        if ok and sel is None:
            sel = dict(motor=m, t_out_n=t_out_n)
    if sel is None:
        raise RuntimeError("no feed gearmotor satisfies the criteria")
    m, t_out_n = sel["motor"], sel["t_out_n"]
    t_peak = max(c["t_peak"] for c in res["feed_cases"].values())
    m_a_req = max(FEED.gear_service_factor * t_out_n, t_peak)
    rep.h3("4.3 Feed gearmotor selection")
    rep.p("Checks: continuous torque at controlled feed within the self-ventilated thermal derating "
          "at that VFD frequency; break-away start under load and design nail-peak torque within "
          f"{HEAD.vfd_overload*100:.0f} % VFD overload; power at 15 m/min (DLC-A).")
    rep.table(["Motor", "T_out,n [Nm]", "Continuous", "Start", "Peak", "Power", "Result"], sel_rows)

    # Chain strength
    f_jam = HEAD.vfd_overload * t_out_n * eta_line / r_s
    f_peak_max = max(c["f_peak"] for c in res["feed_cases"].values())
    sf_peak = FEED.chain_breaking_load / (FEED.chain_strand_share * f_peak_max)
    sf_jam = FEED.chain_breaking_load / (FEED.chain_strand_share * f_jam)
    rep.p(f"**Selected feed gearmotor: {m.power/1e3:g} kW 4-pole IE3 ({m.frame}), helical-bevel "
          f"i = {i_sel:g}, n_out = {FEED.motor_rpm_50hz/i_sel:.1f} rpm @ 50 Hz, T_out,n = "
          f"{t_out_n:.0f} Nm; gearbox rated M_a >= {m_a_req:.0f} Nm (f_B {FEED.gear_service_factor}); "
          "hollow shaft + shrink disc on the drive-sprocket shaft; VFD with sensorless vector control.**")
    rep.table(["Chain check (per strand, share " + f"{FEED.chain_strand_share})", "Force [kN]", "SF",
               "Required"], [
        ["Design nail peak", FEED.chain_strand_share * f_peak_max / 1e3, sf_peak, FEED.chain_sf_continuous],
        ["Jam at VFD torque limit (pusher design force)", FEED.chain_strand_share * f_jam / 1e3,
         sf_jam, FEED.chain_sf_jam],
    ])
    if sf_peak < FEED.chain_sf_continuous or sf_jam < FEED.chain_sf_jam:
        rep.p("**WARNING: chain safety factor below requirement - select larger chain.**")
    res["feed"] = dict(
        sprocket_pitch_diameter=d_p, gear_ratio=i_sel, gear_ratio_required=i_req,
        feed_at_50hz=v_50, vfd_freq_min=f_of(PROCESS.feed_min), vfd_freq_max=f_of(PROCESS.feed_max),
        lower_center_distance=c_lower, chain_links_per_strand=links,
        motor=dict(power=m.power, rpm=m.rpm, frame=m.frame, current=m.current),
        output_torque_nominal=t_out_n, gearbox_rated_torque_min=m_a_req,
        jam_force=f_jam, chain_sf_peak=sf_peak, chain_sf_jam=sf_jam)
