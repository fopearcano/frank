"""
Cutting-load model and closed-loop cutting dynamics for FRANK.

Cutting power   P = k * kerf * chord * v_feed       (specific energy x removal rate)
  nails : Kienzle  k = kc11 * h^-mc * K_SAW * K_WEAR
  wood  : size-effect law k = k_ref * (h/h_ref)^-exp * K_WEAR
  chip thickness per tooth h = v_feed * pitch / v_cut

Dynamics: two flywheels + motor (reflected through the belt) under a VFD
speed loop (PI with torque limit), and the PLC feed controller that reads the
cutting-motor power (PT1 filtered) and modulates the feed speed (integral
action with rate limits, fixed entry speed, load learning: while in the
cut, the severity c = P_cut / v^0.7 gives the sustainable feed, which caps
the feed across block gaps).
The simulation advances one profile cell (PROFILE_DS) per step, so every
nail impact is resolved whatever the feed speed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from calc_blade_tension import traction_capacity
from frank_inputs import (C_FEED_NAIL, C_FEED_WOOD, HEAD, K_SAW, K_WEAR, LOAD_CONTROL, PROCESS,
                          BladeSpec, CuttingHeadSpec, LoadControlSpec, Motor, NailSpec, WoodSpec)
from pallet_model import CutProfile, PassGeometry

H_MIN_MM = 0.01        # below this the Kienzle/size-effect laws are not extrapolated
STALL_FRACTION = 0.3   # blade speed fraction treated as stall in the simulation


def chip_thickness(v_feed: float, v_cut: float, pitch: float) -> float:
    return v_feed * pitch / v_cut


def k_nail(nail: NailSpec, h: float, k_scale: float = 1.0) -> float:
    """Specific cutting energy for nails [Pa = J/m^3]."""
    h_mm = max(h * 1e3, H_MIN_MM)
    return k_scale * nail.kc11 * h_mm ** (-nail.mc) * K_SAW * K_WEAR * 1e6


def k_wood(wood: WoodSpec, h: float, k_scale: float = 1.0) -> float:
    """Specific cutting energy for wood [Pa = J/m^3]."""
    h_mm = max(h * 1e3, H_MIN_MM)
    return k_scale * wood.k_ref * (h_mm / wood.h_ref_mm) ** (-wood.exponent) * K_WEAR * 1e6


def idle_power(v_cut: float, head: CuttingHeadSpec = HEAD) -> float:
    return head.idle_power_ref * (v_cut / head.blade_speed_nom) ** head.idle_power_exp


@dataclass(frozen=True)
class CuttingDrive:
    motor: Motor
    head: CuttingHeadSpec = HEAD

    @property
    def r(self) -> float:
        return self.head.wheel_diameter / 2

    @property
    def ratio(self) -> float:
        return self.head.wheel_pulley_d / self.head.motor_pulley_d

    @property
    def J_wheel(self) -> float:
        return self.head.wheel_gyration_factor * self.head.wheel_mass * self.r ** 2

    @property
    def J_A(self) -> float:
        """Drive side, referred to the wheel shaft: wheel + pulley + motor reflected."""
        return (self.J_wheel + self.head.wheel_pulley_inertia
                + (self.motor.inertia + self.head.motor_pulley_inertia) * self.ratio ** 2)

    @property
    def J_B(self) -> float:
        return self.J_wheel

    @property
    def J_total(self) -> float:
        return self.J_A + self.J_B

    @property
    def T_n(self) -> float:
        return self.motor.power / (self.motor.rpm * 2 * math.pi / 60)

    @property
    def T_lim_wheel(self) -> float:
        return self.head.vfd_overload * self.T_n * self.ratio * self.head.belt_efficiency

    @property
    def omega_ref(self) -> float:
        return self.head.blade_speed_nom / self.r


# ----------------------------------------------------------------------------- quasi-static
def segment_load(pallet, cw_mean: float, cn_mean: float, v_feed: float, blade: BladeSpec,
                 k_scale: float = 1.0) -> dict:
    """Steady loads for a stretch of constant engagement (nominal blade speed)."""
    vc = HEAD.blade_speed_nom
    h = chip_thickness(v_feed, vc, blade.pitch)
    p_w = k_wood(pallet.wood, h, k_scale) * blade.kerf * cw_mean * v_feed
    p_n = k_nail(pallet.nail, h, k_scale) * blade.kerf * cn_mean * v_feed
    p_i = idle_power(vc)
    return dict(v_feed=v_feed, h=h, p_wood=p_w, p_nail=p_n, p_idle=p_i,
                p_motor=(p_w + p_n + p_i) / HEAD.belt_efficiency, f_cut=(p_w + p_n) / vc)


def segment_feed(pallet, cw_mean: float, cn_mean: float, blade: BladeSpec, p_set: float,
                 k_scale: float = 1.0) -> float:
    """Feed at which a segment's steady motor power equals p_set (bisection)."""
    vmin, vmax = PROCESS.feed_min, PROCESS.feed_max

    def p(v):
        return segment_load(pallet, cw_mean, cn_mean, v, blade, k_scale)["p_motor"]

    if p(vmax) <= p_set:
        return vmax
    if p(vmin) > p_set:
        return vmin
    lo, hi = vmin, vmax
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if p(mid) <= p_set else (lo, mid)
    return lo


def engagement_segments(profile: CutProfile) -> list[dict]:
    """Contiguous stretches with wood in the kerf, with their mean chords."""
    wc, nc, s, ds = profile.wood_chord, profile.nail_chord, profile.s, profile.ds
    segs, i, n = [], 0, len(s)
    while i < n:
        if wc[i] > 0:
            j = i
            while j < n and wc[j] > 0:
                j += 1
            segs.append(dict(s0=float(s[i]), s1=float(s[j - 1]), cw=float(wc[i:j].mean()),
                             cn=float(nc[i:j].sum() * ds / max((j - i) * ds, ds))))
            i = j
        else:
            i += 1
    return segs


# ----------------------------------------------------------------------------- dynamics
def simulate_pass(profile: CutProfile, drive: CuttingDrive, blade: BladeSpec, t0: float,
                  ctrl: LoadControlSpec | None = LOAD_CONTROL, v_const: float | None = None,
                  k_scale: float = 1.0) -> dict:
    """Closed-loop simulation of one pass.

    ctrl=None -> constant feed v_const. Band-force split: the idler wheel B
    delivers -J_B*alpha/r from its inertia, the drive wheel A the rest; each
    must stay below the traction capacity of its wrap.
    """
    head = drive.head
    r, w_ref = drive.r, drive.omega_ref
    eta = head.belt_efficiency
    t_lim = drive.T_lim_wheel
    kp = t_lim / (head.speed_loop_sat_error * w_ref)
    ki = kp * head.speed_loop_ki
    J, JB = drive.J_total, drive.J_B
    pal = profile.pallet
    wood, nail, L = pal.wood, pal.nail, pal.length_x
    kerf, pitch, ds = blade.kerf, blade.pitch, profile.ds
    cap = traction_capacity(t0)
    t_motor_wheel_n = drive.T_n * drive.ratio * eta
    vmin, vmax = PROCESS.feed_min, PROCESS.feed_max
    p_set = ctrl.setpoint * drive.motor.power if ctrl else None

    v = ctrl.v_entry if ctrl else v_const
    w = w_ref
    integ = idle_power(head.blade_speed_nom) / w_ref
    p_f = integ * w_ref / eta
    v_est, v_f, t_in, w_f, guard_seen = None, v, 0.0, w_ref, False
    n_exp = ctrl.power_feed_exponent if ctrl else 1.0
    p_idle_m = idle_power(head.blade_speed_nom) / eta
    stalled = False
    t_win = e_m = e2_m = i_fc = i_ff = 0.0
    w_min, tm_max, fa_max, fb_max, fc_max, ff_max, pc_max, v_lo = w, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, v
    for s, cw, cn in zip(profile.s.tolist(), profile.wood_chord.tolist(), profile.nail_chord.tolist()):
        dt = ds / v
        vc = w * r
        h = v * pitch / vc
        q = kerf * v / vc
        f_w = k_wood(wood, h, k_scale) * q * cw if cw > 0.0 else 0.0
        f_n = k_nail(nail, h, k_scale) * q * cn if cn > 0.0 else 0.0
        t_load = (f_w + f_n + idle_power(vc) / vc) * r
        e = w_ref - w
        t_cmd = kp * e + integ
        t_m = min(max(t_cmd, -t_lim), t_lim)
        if t_m == t_cmd:
            integ += ki * e * dt
        alpha = (t_m - t_load) / J
        w += alpha * dt
        if w < STALL_FRACTION * w_ref:           # blade stalled: abort, candidate fails
            stalled = True
            break
        f_b = -JB * alpha / r
        f_a = t_load / r - f_b
        p_m = t_m * w / eta                      # motor shaft power
        f_feed = C_FEED_WOOD * f_w + C_FEED_NAIL * f_n
        if 0.0 <= s <= L:
            t_win += dt
            e_m += p_m * dt
            e2_m += p_m * p_m * dt
            i_fc += (f_w + f_n) * dt
            i_ff += f_feed * dt
        w_min = min(w_min, w)
        tm_max = max(tm_max, t_m)
        fa_max = max(fa_max, f_a)
        fb_max = max(fb_max, f_b)
        fc_max = max(fc_max, f_w + f_n)
        ff_max = max(ff_max, f_feed)
        pc_max = max(pc_max, (f_w + f_n) * vc)
        if ctrl is not None:
            p_f += (p_m - p_f) * dt / ctrl.tau_filter
            v_f += (v - v_f) * dt / ctrl.tau_filter
            w_f += (w - w_f) * dt / ctrl.tau_filter
            # load learning: while the blade is in the cut (instantaneous power gate) and
            # the filters have settled, severity c = P_cut,f / v_f^n gives the sustainable
            # feed v_est = ((P_set - P_idle) / c)^(1/n); it is frozen across block gaps.
            in_cut = p_m - p_idle_m > ctrl.learn_threshold * (p_set - p_idle_m)
            t_in = t_in + dt if in_cut else 0.0
            p_cut_f = p_f - p_idle_m
            if t_in >= ctrl.learn_settle * ctrl.tau_filter and p_cut_f > 0.0:
                v_est = ((p_set - p_idle_m) / (p_cut_f / v_f ** n_exp)) ** (1.0 / n_exp)
            guard = w_f < (1.0 - ctrl.speed_guard) * w_ref   # pre-stall guard, always active
            if guard:
                guard_seen = True
            if guard or s >= ctrl.entry_length or guard_seen:
                v_cap = vmax if v_est is None else min(vmax, ctrl.memory_factor * v_est)
                dv = -ctrl.a_dec * dt if guard else ctrl.ki * (p_set - p_f) / p_set * dt
                dv = min(max(dv, -ctrl.a_dec * dt), ctrl.a_acc * dt)
                v = min(max(v + dv, vmin), max(v_cap, vmin))
                v_lo = min(v_lo, v)
    dip = 1.0 if stalled else 1.0 - w_min / w_ref
    util = max(fa_max, fb_max) / cap
    t_win = t_win if not stalled else float("inf")
    return dict(
        stalled=stalled, t_window=t_win, v_mean=L / t_win, v_min=v_lo, energy_motor=e_m,
        p_motor_mean=e_m / t_win, p_motor_rms=math.sqrt(e2_m / t_win), e2_motor=e2_m,
        f_cut_mean=i_fc / t_win, f_feed_mean=i_ff / t_win,
        speed_dip=dip, motor_torque_peak_pct=100.0 * tm_max / t_motor_wheel_n,
        band_force_A=fa_max, band_force_B=fb_max, traction_cap=cap, traction_util=util,
        cut_force_peak=fc_max, feed_force_peak=ff_max, cut_power_peak=pc_max,
        ok=(not stalled) and (dip <= head.max_speed_dip) and (util <= 1.0 / head.traction_safety))


def pass_time(geom: PassGeometry, t_window: float) -> float:
    """Pusher-pitch cycle: cut window (simulated) + remainder of the pitch at max feed."""
    return t_window + (PROCESS.pusher_pitch - geom.pallet.length_x) / PROCESS.feed_max


def pallets_per_hour(t_top: float, t_bottom: float) -> float:
    return 3600.0 * PROCESS.operator_utilisation / (t_top + t_bottom)
