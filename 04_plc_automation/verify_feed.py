"""
FRANK - Phase 4 verification of the delivered SCL feed load control (FB_FeedLoadControl.scl).

The SCL source is executed by scl_sim (float32 REAL) every PLC cycle inside the Phase 1 plant model
(flywheels + VFD speed loop + cutting loads of the design nail profiles), with the measurement delay
of the drive values and the feed-VFD ramp. Two consecutive pallets at pusher pitch are run so that
the cycle time includes the gap transport and the approach deceleration of the real program.
Compared with the Phase 1 continuous-time controller (cutting_model.simulate_pass).
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import sys
from dataclasses import replace

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "01_sizing_calculations"))
sys.path.insert(0, str(HERE))

import frank_inputs as FI  # noqa: E402
import scl_sim  # noqa: E402
from calc_blade_tension import traction_capacity  # noqa: E402
from cutting_model import CuttingDrive, idle_power, k_nail, k_wood, simulate_pass  # noqa: E402
from pallet_model import PLANES, build_pass_geometry  # noqa: E402

RES = json.loads((ROOT / "01_sizing_calculations" / "results" / "sizing_results.json").read_text())
DT_PLANT = 2.0e-4          # [s] plant integration step (nail impacts last 15-40 ms)


def _ctrl():
    lc = RES["cutting"]["load_control"]
    keys = {f for f in FI.LoadControlSpec.__dataclass_fields__}
    return replace(FI.LOAD_CONTROL, **{k: v for k, v in lc.items() if k in keys})


def _drive():
    m = next(m for m in FI.CUTTING_MOTORS if m.power == RES["cutting"]["motor"]["power"])
    return CuttingDrive(m)


def run_plc_pass(prog, profile, drive, blade, t0, k_scale=1.0) -> dict:
    """Pallet 1 (profile) then the leading edge of pallet 2 at the next pusher (pitch)."""
    A, P = FI.AUTOMATION, prog.dbs["DB_Params"]
    head = drive.head
    r, w_ref, eta = drive.r, drive.omega_ref, head.belt_efficiency
    t_lim = drive.T_lim_wheel
    kp = t_lim / (head.speed_loop_sat_error * w_ref)
    ki = kp * head.speed_loop_ki
    J, JB = drive.J_total, drive.J_B
    pal = profile.pallet
    wood, nail, L = pal.wood, pal.nail, pal.length_x
    kerf, pitch_t, ds, s0 = blade.kerf, blade.pitch, profile.ds, float(profile.s[0])
    cw_arr, cn_arr = profile.wood_chord.tolist(), profile.nail_chord.tolist()
    n_prof = len(cw_arr)
    cap = traction_capacity(t0)
    pitch = FI.PROCESS.pusher_pitch
    approach = P["Track"]["ApproachDist"]
    a_feed = FI.PROCESS.feed_max / A.feed_ramp_time
    v_set = head.blade_speed_nom

    inst = prog.new_instance("FB_FeedLoadControl")
    n_delay = max(1, round(A.power_delay / DT_PLANT))
    meas = collections.deque([(idle_power(v_set) / eta, v_set)] * n_delay, maxlen=n_delay)
    steps_per_cycle = round(A.plc_cycle / DT_PLANT)

    s = -approach - 0.30          # pallet 1 leading edge, gap transport before the approach zone
    v, v_ref = FI.PROCESS.feed_max, FI.PROCESS.feed_max
    w = w_ref
    integ = idle_power(head.blade_speed_nom) / w_ref
    t = 0.0
    t_le1 = t_te1 = t_le2 = None
    w_min, fa_max, fb_max, stalled, jam, guard_n = w, 0.0, 0.0, False, False, 0
    # settle the PLC in the gap (idle tare, filters)
    for _ in range(300):
        prog.call(inst, Ts=A.plc_cycle, Enable=True, PassActive=False, PassId=0, S=-5.0,
                  PMotor=idle_power(v_set) / eta, BladeSpeed=v_set, BladeSpeedSet=v_set, Reset=False)
    step = 0
    while t < 120.0:
        if step % steps_per_cycle == 0:
            p_meas, w_meas = meas[0]
            if t_te1 is None:
                S, pid = s, 1
            else:
                S, pid = s - pitch, 2
            prog.call(inst, Ts=A.plc_cycle, Enable=True, PassActive=S >= -approach, PassId=pid, S=S,
                      PMotor=p_meas, BladeSpeed=w_meas, BladeSpeedSet=v_set, Reset=False)
            v_ref = inst["FeedRef"]
            jam = jam or inst["Jam"]
            guard_n += inst["Guard"]
        step += 1
        v += max(-a_feed * DT_PLANT, min(a_feed * DT_PLANT, v_ref - v))
        v = max(v, 0.0)
        idx = int((s - s0) / ds)
        cw = cw_arr[idx] if 0 <= idx < n_prof else 0.0
        cn = cn_arr[idx] if 0 <= idx < n_prof else 0.0
        vc = w * r
        f_w = f_n = 0.0
        if v > 0.0 and (cw > 0.0 or cn > 0.0):
            h = v * pitch_t / vc
            q = kerf * v / vc
            f_w = k_wood(wood, h, k_scale) * q * cw if cw > 0.0 else 0.0
            f_n = k_nail(nail, h, k_scale) * q * cn if cn > 0.0 else 0.0
        t_load = (f_w + f_n + idle_power(vc) / vc) * r
        e = w_ref - w
        t_cmd = kp * e + integ
        t_m = min(max(t_cmd, -t_lim), t_lim)
        if t_m == t_cmd:
            integ += ki * e * DT_PLANT
        alpha = (t_m - t_load) / J
        w += alpha * DT_PLANT
        if w < 0.3 * w_ref:
            stalled = True
            break
        f_b = -JB * alpha / r
        f_a = t_load / r - f_b
        meas.append((t_m * w / eta, w * r))
        s_old = s
        s += v * DT_PLANT
        t += DT_PLANT
        if s_old < 0.0 <= s and t_le1 is None:
            t_le1 = t
        if 0.0 <= s <= L:
            w_min = min(w_min, w)
            fa_max, fb_max = max(fa_max, f_a), max(fb_max, f_b)
        if s_old <= L < s and t_te1 is None:
            t_te1 = t
        if s_old < pitch <= s:
            t_le2 = t
            break
    dip = 1.0 if stalled else 1.0 - w_min / w_ref
    util = max(fa_max, fb_max) / cap
    ok = (not stalled) and (not jam) and dip <= head.max_speed_dip and util <= 1.0 / head.traction_safety
    return dict(stalled=stalled, jam=jam, t_window=(t_te1 - t_le1) if t_te1 else float("inf"),
                t_cycle=(t_le2 - t_le1) if t_le2 else float("inf"), dip=dip, util=util, ok=ok,
                guard_cycles=guard_n)


def run(prog) -> dict:
    drive, ctrl = _drive(), _ctrl()
    blade = FI.DESIGN_BLADE
    t0 = RES["blade"][blade.key]["T_nom"]
    out = {"rows": [], "cases": {}}
    for k_scale in (1.0, FI.ROBUST_K_SCALE):
        for p in FI.DESIGN_LOAD_CASES:
            cyc_plc, cyc_ref = {}, {}
            for plane in PLANES:
                g = build_pass_geometry(p, plane)
                ref = simulate_pass(g.design, drive, blade, t0, ctrl, k_scale=k_scale)
                plc = run_plc_pass(prog, g.design, drive, blade, t0, k_scale)
                cyc_ref[plane] = ref["t_window"] + (FI.PROCESS.pusher_pitch - p.length_x) / FI.PROCESS.feed_max
                cyc_plc[plane] = plc["t_cycle"]
                out["rows"].append(dict(
                    k=k_scale, case=f"{p.key}/{plane}",
                    t_win_ref=ref["t_window"], t_win_plc=plc["t_window"], t_cycle_plc=plc["t_cycle"],
                    dip_ref=ref["speed_dip"], dip_plc=plc["dip"], util_ref=ref["traction_util"],
                    util_plc=plc["util"], ok_ref=ref["ok"], ok_plc=plc["ok"], jam=plc["jam"],
                    stalled=plc["stalled"], guard_cycles=plc["guard_cycles"]))
            util = FI.PROCESS.operator_utilisation
            out["cases"][(k_scale, p.key)] = dict(
                pph_ref=3600 * util / sum(cyc_ref.values()), pph_plc=3600 * util / sum(cyc_plc.values()))
    return out


if __name__ == "__main__":
    import glob
    prog = scl_sim.Program(sorted(glob.glob(str(HERE / "src" / "*.scl"))))
    res = run(prog)
    for r in res["rows"]:
        print(f"k{r['k']:.2f} {r['case']:10s} win ref {r['t_win_ref']:5.2f} plc {r['t_win_plc']:5.2f} "
              f"cyc {r['t_cycle_plc']:5.2f} dip {r['dip_ref']*100:4.1f}/{r['dip_plc']*100:4.1f} % "
              f"util {r['util_ref']*100:3.0f}/{r['util_plc']*100:3.0f} % ok {r['ok_ref']}/{r['ok_plc']} "
              f"jam {r['jam']} guard {r['guard_cycles']}")
    for k, v in res["cases"].items():
        print(k, f"pph ref {v['pph_ref']:.0f} plc {v['pph_plc']:.0f}")
