"""
FRANK - Phase 4: safety functions (safety requirements specification), PL verification,
cause-and-effect matrix, F-program design and a behavioural model of the F-program for the tests.

PL_r from the EN ISO 13849-1 risk graph (S, F, P). PL verification is a preliminary, simplified
calculation: subsystem PFHd with the IEC 62061 formulas (1oo2 with diagnostics), MTTFd per channel
capped as in EN ISO 13849-1, B10d -> MTTFd with the operating profile; certified subsystems (F-CPU,
F-modules, drives) with their PFHd. Final verification in SISTEMA with the manufacturers' libraries
(open point). The F-program itself is built in F-FBD (TIA Portal Safety): see FPROGRAM.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "01_sizing_calculations"))

import frank_inputs as FI  # noqa: E402

RES = json.loads((ROOT / "01_sizing_calculations" / "results" / "sizing_results.json").read_text())
SF_, CMP = FI.SAFETY, FI.SAFETY_COMPONENTS
PL_BANDS = [("e", 1e-8, 1e-7), ("d", 1e-7, 1e-6), ("c", 1e-6, 3e-6), ("b", 3e-6, 1e-5), ("a", 1e-5, 1e-4)]
PLR_GRAPH = {("S1", "F1", "P1"): "a", ("S1", "F1", "P2"): "b", ("S1", "F2", "P1"): "b", ("S1", "F2", "P2"): "c",
             ("S2", "F1", "P1"): "c", ("S2", "F1", "P2"): "d", ("S2", "F2", "P1"): "d", ("S2", "F2", "P2"): "e"}


# ============================================================================ run-down / guard locking
def rundown() -> dict:
    """Worst-case run-down of the blade after a stop request (single fault: drive does not brake)."""
    cut = RES["cutting"]
    ratio = cut["belt_ratio"]
    j_m = cut["inertia"]["J_total_motor"]
    w_max = FI.HEAD.blade_speed_max / (FI.HEAD.wheel_diameter / 2) * ratio          # motor rad/s at 22 m/s
    # OFF3 / SS1 ramp at constant deceleration: braking_time from the nominal speed, longer from 22 m/s
    t_ramp_max = cut["braking_time"] * FI.HEAD.blade_speed_max / FI.HEAD.blade_speed_nom
    t_ss1 = t_ramp_max + FI.AUTOMATION.ss1_margin                                   # STO after p9652
    t_brake = j_m * w_max / cut["brake_torque_motor"]
    t_worst = t_ss1 + t_brake
    t_unlock = math.ceil(SF_.guard_lock_margin * t_worst)
    # trip flap: conveyor stopping distance after STO (response + friction stop), ASSUMPTION values
    t_resp, a_stop = 0.10, FI.FEED.mu_chain_guide * FI.G
    s_stop = FI.PROCESS.feed_max * t_resp + FI.PROCESS.feed_max ** 2 / (2 * a_stop)
    return dict(t_ss1=t_ss1, t_ramp_max=t_ramp_max, t_brake=t_brake, t_worst=t_worst, t_unlock=float(t_unlock),
                omega_motor_max=w_max, flap_response=t_resp, flap_stop_distance=s_stop,
                flap_overtravel_min=2 * s_stop)


# ============================================================================ safety functions
SAFETY_FUNCTIONS = [
    dict(id="SF-01", name="Emergency stop (EN ISO 13850, stop category 1)",
         trigger="-SF1..-SF4 (infeed, outfeed, cabinet, frame-return table)",
         reaction="cutting drive SS1 (ramp, then STO); feed drive STO; 0V1 exhausts circuits 2-5 when "
                  "the cutting drive reaches STO; restart only after RESET",
         risk=("S2", "F1", "P2"), risk_note="complementary measure; amputation by the band / crushing at "
                                             "the conveyor",
         chain=["estop", "f_di", "f_cpu", "drive_sto", "drive_sto", "f_dq", "safety_valve"]),
    dict(id="SF-02", name="Interlocking of the wheel-housing doors",
         trigger="-BG1, -BG2 door not closed and locked",
         reaction="as SF-01; start prevented while a door is open",
         risk=("S2", "F1", "P2"), risk_note="access to band and wheels at 10-22 m/s; blade change and "
                                             "cleaning a few times per shift",
         chain=["door_lock", "f_di", "f_cpu", "drive_sto", "drive_sto", "f_dq", "safety_valve"]),
    dict(id="SF-03", name="Guard locking until the blade has stopped",
         trigger="unlock request (-SF17 / HMI) with machine stopped",
         reaction="lock solenoids energised (power to unlock) only after the cutting drive has been in "
                  "STO for t_unlock (worst-case run-down) and the wheels are at standstill (standard, "
                  "additional)",
         risk=("S2", "F1", "P2"), risk_note="run-down 8 s (SS1) > access time: EN ISO 14119 guard locking",
         chain=["drive_sto", "f_cpu", "f_dq", "door_lock"]),
    dict(id="SF-04", name="Infeed lintel trip flap",
         trigger="-BG3 flap pushed (hand between pallet and tunnel lintel)",
         reaction="feed drive STO (stop category 0) + cutting drive SS1; RESET required",
         risk=("S2", "F2", "P1"), risk_note="crushing / shearing at the tunnel entry by the conveyor "
                                             "thrust; operator loads continuously; feed <= 0.25 m/s",
         chain=["trip_switch", "f_di", "f_cpu", "drive_sto", "drive_sto"]),
    dict(id="SF-05", name="Blade-break detection",
         trigger="1S3 tension carriage over-travel (positive opening)",
         reaction="cutting drive SS1 + feed drive STO; RESET required",
         risk=("S2", "F1", "P1"), risk_note="broken band inside closed housings / tunnel; reduces whipping "
                                             "time and damage",
         chain=["break_switch", "f_di", "f_cpu", "drive_sto", "drive_sto"]),
    dict(id="SF-06", name="No blade-tension release while the blade can move",
         trigger="tension RELEASE request (blade-change mode)",
         reaction="1V3 switched by an F-DQ (PM switching) only with the cutting drive in STO for t_unlock",
         risk=("S2", "F1", "P2"), risk_note="slack band on running wheels: band runs off / breaks",
         chain=["drive_sto", "f_cpu", "f_dq"],
         note="fault exclusion: spontaneous switching of the spring-returned 1V3 without its coil "
              "(EN ISO 13849-2 Annex B) - to justify with the valve data"),
]


def _pl(pfh: float) -> str:
    for pl, lo, hi in PL_BANDS:
        if pfh < hi:
            return pl
    return "-"


def _subsystem(key: str) -> dict:
    c = CMP[key]
    demands = dict(SF_.demands)
    if c["kind"] == "PFHd":
        return dict(key=key, pfh=c["value"], mttfd=None, dc=None, arch="certified", pl_cap=c.get("pl"))
    d_day = demands[c["demand"]]
    nop = d_day * SF_.days_per_year
    mttfd = min(c["value"] / (0.1 * nop), SF_.mttfd_cap_years)
    lam = 1.0 / (mttfd * 8760.0)
    t1 = SF_.mission_time_years * 8760.0
    t2 = SF_.hours_per_day / d_day
    dc, b = c["dc"], SF_.beta_ccf
    if dc > 0:            # 1oo2 with diagnostics (two channels, cross-monitored in the F-DI / valve)
        pfh = (1 - b) ** 2 * lam ** 2 * (dc * t2 + (1 - dc) * t1) + b * lam
        arch = "1oo2 (Cat. 3)"
    else:
        pfh, arch = lam, "1oo1"
    return dict(key=key, pfh=pfh, mttfd=mttfd, dc=dc, arch=arch, pl_cap=None, nop=nop)


def verify() -> list[dict]:
    out = []
    order = "abcde"
    for sf in SAFETY_FUNCTIONS:
        subs = [_subsystem(k) for k in sf["chain"]]
        pfh = sum(s["pfh"] for s in subs)
        plr = PLR_GRAPH[sf["risk"]]
        caps = [s["pl_cap"] for s in subs if s["pl_cap"]]
        pl = _pl(pfh)
        if caps:
            pl = min([pl] + caps, key=order.index)
        out.append(dict(id=sf["id"], name=sf["name"], plr=plr, pfh=pfh, pl=pl,
                        ok=order.index(pl) >= order.index(plr), subsystems=subs))
    return out


# ============================================================================ cause and effect
EFFECTS = ["Cutting drive", "Feed drive", "0V1 exhaust 2-5", "Doors locked", "1V3 release blocked",
           "RESET needed"]
CAUSES = [
    ("E-stop -SF1..-SF4", ["SS1", "STO", "X (after SS1)", "X", "X", "X"]),
    ("Door -BG1/-BG2 not closed+locked", ["SS1", "STO", "X (after SS1)", "-", "X", "X"]),
    ("Trip flap -BG3", ["SS1", "STO", "X (after SS1)", "X", "X", "X"]),
    ("Blade break 1S3", ["SS1", "STO", "X (after SS1)", "X", "X", "X"]),
    ("F-I/O or PROFIsafe fault (passivation)", ["STO", "STO", "X", "X", "X", "X"]),
    ("0V1 feedback discrepancy", ["SS1", "STO", "X", "X", "X", "X"]),
    ("Safe-stop request (unlock / release), before t_unlock", ["SS1", "STO", "X (after SS1)", "X", "X", "X"]),
    ("Unlock request, cutting drive STO >= t_unlock", ["STO", "STO", "X", "unlock", "X", "X"]),
    ("Release request (blade change), STO >= t_unlock", ["STO", "STO", "X", "X", "release", "X"]),
]


# ============================================================================ F-program design (F-FBD)
FPROGRAM = [
    ("F-runtime group", "Main safety OB (cyclic, ~50 ms) with one F-runtime group; F-I/O passivation and "
                        "reintegration with ACK_REI via the RESET button (-SF12)."),
    ("NW1 E-stop", "ESTOP1 per E-stop pair (F_EStop1..4) -> AND -> EStopOK; ESTOP1 delay input = 0, "
                   "acknowledgement via ACK_GL."),
    ("NW2 Doors", "SFDOOR per door (F_Door1, F_Door2; 'closed and locked' OSSD pair) -> DoorsOK; "
                  "start-up test not required (electronic interlock with OSSD)."),
    ("NW3 Trip flap / blade break", "F_TripFlap and F_1S3 (1oo2 evaluation in the F-DI, discrepancy "
                                    "time 50 ms) -> TripOK, BreakOK."),
    ("NW4 Safety OK", "SafetyOK = EStopOK AND DoorsOK AND TripOK AND BreakOK AND NOT ValveFault AND "
                      "acknowledged (ACK_GL restart interlock) -> DB_SafetyIf.Sts.SafetyOK."),
    ("NW5 Safe-stop request", "Req.UnlockDoors OR Req.ReleaseTension (standard requests, they can only "
                              "make the state safer) -> SafetyOK FALSE + restart interlock (ACK_GL)."),
    ("NW6 Drives", "Cutting drive: PROFIsafe telegram 30 SS1 = NOT SafetyOK (drive: OFF3 ramp, STO after "
                   "the SS1 delay p9652, section 7); feed drive: STO = NOT SafetyOK."),
    ("NW7 Safety exhaust", "0V1 Y1/Y2 (two F-DQ channels) = SafetyOK OR NOT CutSTO (air kept during "
                           "the blade run-down, exhausted at STO); FDBACK on the 0V1 switching feedback "
                           "(standard DI I_0V1_Mon via the valve's monitoring output) -> ValveFault."),
    ("NW8 Release timer", "TON (F) t_unlock started by CutSTO status (PROFIsafe) -> ReleasePermitted."),
    ("NW9 Guard locking", "F_Lock1/2 = ReleasePermitted AND Req.UnlockDoors AND wheels at standstill "
                          "(standard condition, additional)."),
    ("NW10 Tension release", "F_1V3_Y1 = ReleasePermitted AND Req.ReleaseTension (mode BLADE CHANGE)."),
    ("NW11 Status", "Copy of the F status bits to DB_SafetyIf.Sts for the standard program and HMI."),
    ("FD-01", "Spare pair F_5S9 reserved for the flipping-zone protective device (FD-01)."),
]


# ============================================================================ behavioural F-model (tests)
class FModel:
    """Behaviour of the F-program (FPROGRAM) for the standard-program test benches."""

    def __init__(self, t_unlock: float, t_ss1: float):
        self.t_unlock, self.t_ss1 = t_unlock, t_ss1
        self.ack_required = True        # after power-up
        self.reset_old = False
        self.t_stop = 0.0               # time since the stop request
        self.t_sto = 0.0
        self.sts = {}

    def step(self, dt, estop_ok, doors_ok, trip_ok, break_ok, reset, req_release, req_unlock,
             standstill, valve_fault=False):
        inputs_ok = estop_ok and doors_ok and trip_ok and break_ok and not valve_fault
        safe_stop = req_release or req_unlock          # NW5: standard requests of a safe stop
        if not inputs_ok or safe_stop:
            self.ack_required = True
        if inputs_ok and not safe_stop and self.ack_required and reset and not self.reset_old:
            self.ack_required = False
        self.reset_old = reset
        safety_ok = inputs_ok and not self.ack_required and not safe_stop
        self.t_stop = 0.0 if safety_ok else self.t_stop + dt
        cut_sto = not safety_ok and self.t_stop >= self.t_ss1
        self.t_sto = self.t_sto + dt if cut_sto else 0.0
        permitted = cut_sto and self.t_sto >= self.t_unlock
        self.sts = dict(SafetyOK=safety_ok, EStopOK=estop_ok, DoorsLocked=doors_ok, TripFlapOK=trip_ok,
                        BladeBreakOK=break_ok, ExhaustOn=safety_ok or not cut_sto, ValveFault=valve_fault,
                        CutSTO=cut_sto, FeedSTO=not safety_ok, ReleasePermitted=permitted,
                        ReleaseOn=permitted and req_release,
                        UnlockPermitted=permitted and standstill, AckRequired=self.ack_required,
                        FD01ZoneOK=True)
        self.lock_open = permitted and req_unlock and standstill
        return self.sts
