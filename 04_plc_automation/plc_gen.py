"""
FRANK - Phase 4: generated SCL sources (single source of truth -> PLC).

- DB_Params.scl   : every PLC parameter, computed from frank_inputs.py, sizing_results.json and
                    layout_params.py (never typed by hand in the PLC sources)
- DB_Alarms.scl   : alarm bits (named) + packed words for the HMI discrete alarms
- FC_AlarmPack.scl: copies the named bits into the alarm words
- ALARMS          : alarm list (also exported as output/alarm_list.csv)
"""
from __future__ import annotations

import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "01_sizing_calculations"))
sys.path.insert(0, str(ROOT / "02_parametric_cad"))

import frank_inputs as FI  # noqa: E402
from layout_params import L as LAYOUT  # noqa: E402

RES = json.loads((ROOT / "01_sizing_calculations" / "results" / "sizing_results.json").read_text())
SRC = pathlib.Path(__file__).resolve().parent / "src"
HEADER = "{ S7_Optimized_Access := 'TRUE' }\nVERSION : 0.1\n"

# (name, class, text)   class F = fault (machine stops), W = warning
ALARMS = [
    ("EStop", "F", "Emergency stop pressed"),
    ("SafetyAck", "F", "Safety circuit not acknowledged - press RESET"),
    ("DoorOpen", "F", "Wheel-housing door open or not locked"),
    ("TripFlap", "F", "Infeed trip flap actuated"),
    ("BladeBreak", "F", "Blade break / tension carriage over-travel (1S3)"),
    ("AirLow", "F", "Compressed air supply low (0S1)"),
    ("ExhaustValve", "F", "Safety exhaust valve 0V1 not switched"),
    ("TensionWindow", "F", "Blade tension outside the window of the selected blade (1S1)"),
    ("CarriageRange", "F", "Tension carriage outside its working range (1S2)"),
    ("BandSlip", "F", "Band slip or blade stopped on the idler wheel"),
    ("CutDrive", "F", "Cutting drive fault"),
    ("FeedDrive", "F", "Feed drive fault"),
    ("Runup", "F", "Blade did not reach the set speed"),
    ("Extraction", "F", "Extraction airflow not confirmed or lost"),
    ("Jam", "F", "Feed jam / blade stall - feed reversed, clear the pallet and press RESET"),
    ("HoldDown", "F", "Hold-down roller does not move (2S1-2S4)"),
    ("PalletHeight", "F", "Pallet height outside the admissible range"),
    ("PalletLength", "F", "Pallet length implausible (stacked or overlapping pallets)"),
    ("Tracking", "F", "Too many pallets on the conveyor"),
    ("Drawer", "F", "Nail drawer not in place"),
    ("FD01", "F", "FD-01 turnover flipper fault"),
    ("Overload", "W", "Cutting motor overload - feed at minimum"),
    ("OilLow", "W", "MQL oil level low (3Z1)"),
    ("FeedHold", "W", "Feed hold from the outfeed station - press START to resume"),
    ("Released", "W", "Blade tension released (blade-change mode)"),
    ("TensionSet", "W", "Set the blade tension on 1V2 to the value shown for the selected blade"),
]


def _fmt(v) -> str:
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, int):
        return str(v)
    r = f"{v:.6g}"
    return r if any(c in r for c in ".e") else r + ".0"


def params() -> dict:
    """Nested dict section -> [(name, type, value, comment)]."""
    A, lc, cut, feed = FI.AUTOMATION, RES["cutting"]["load_control"], RES["cutting"], RES["feed"]
    v_max, v_min = FI.PROCESS.feed_max, FI.PROCESS.feed_min
    sp = RES["pneumatics"]["tensioner"]["setpoints_bar"]
    blades = [b.key for b in FI.BLADES]
    m_per_count = FI.FEED.sprocket_teeth * FI.FEED.chain_pitch / (A.encoder_ppr * A.encoder_quad)
    approach = (v_max ** 2 - lc["v_entry"] ** 2) / (2 * lc["a_dec"]) + A.approach_margin
    R = "Real"
    return {
        "Aut": [("PlcCycle", R, A.plc_cycle, "[s] OB30 cyclic interrupt")],
        "Cut": [
            ("Pn", R, cut["motor"]["power"], "[W] rated power cutting motor"),
            ("RefSpeed", R, A.cut_ref_speed_rpm, "[rpm] VFD p2000"),
            ("RefPower", R, cut["motor"]["power"], "[W] VFD p2004"),
            ("RefTorque", R, cut["motor"]["torque"], "[Nm] VFD p2003"),
            ("RefCurrent", R, cut["motor"]["current"], "[A] VFD p2002"),
            ("BeltRatio", R, cut["belt_ratio"], "wheel / motor pulley"),
            ("WheelDiameter", R, FI.HEAD.wheel_diameter, "[m]"),
            ("BladeSpeedNom", R, FI.HEAD.blade_speed_nom, "[m/s]"),
            ("BladeSpeedMin", R, FI.HEAD.blade_speed_min, "[m/s]"),
            ("BladeSpeedMax", R, FI.HEAD.blade_speed_max, "[m/s]"),
            ("RunupTimeout", R, A.runup_timeout_factor * A.cut_ramp_up, "[s]"),
            ("SpeedTol", R, A.blade_speed_tol, "'at speed' band"),
        ],
        "Feed": [
            ("RefSpeed", R, A.feed_ref_speed_rpm, "[rpm] VFD p2000"),
            ("RefPower", R, feed["motor"]["power"], "[W] VFD p2004"),
            ("RefCurrent", R, feed["motor"]["current"], "[A] VFD p2002"),
            ("RefTorque", R, feed["motor"]["power"] / (feed["motor"]["rpm"] * math.pi / 30), "[Nm] p2003"),
            ("GearRatio", R, feed["gear_ratio"], ""),
            ("ChainPerRev", R, FI.FEED.sprocket_teeth * FI.FEED.chain_pitch, "[m] chain travel per sprocket rev"),
            ("VJog", R, A.jog_feed, "[m/s] hold-to-run feed"),
        ],
        "FeedCtrl": [
            ("Setpoint", R, lc["setpoint"], "[x P_n] power setpoint"),
            ("PIdle", R, lc["p_idle_motor"], "[W] idle motor power (initial value, auto-tare)"),
            ("VEntry", R, lc["v_entry"], "[m/s] entry feed"),
            ("EntryLength", R, lc["entry_length"], "[m]"),
            ("TauFilter", R, lc["tau_filter"], "[s] PT1"),
            ("Ki", R, lc["ki"], "[m/s2] per unit power error"),
            ("ADec", R, lc["a_dec"], "[m/s2]"),
            ("AAcc", R, lc["a_acc"], "[m/s2]"),
            ("MemoryFactor", R, lc["memory_factor"], "feed cap / learnt sustainable feed"),
            ("LearnThreshold", R, lc["learn_threshold"], "'in cut' gate"),
            ("LearnSettle", R, lc["learn_settle"], "x TauFilter"),
            ("Exponent", R, lc["power_feed_exponent"], "P_cut ~ v^n"),
            ("SpeedGuard", R, lc["speed_guard"], "pre-stall guard: filtered blade-speed drop"),
            ("OverloadLevel", R, lc["overload_level"], "[x P_n]"),
            ("OverloadTime", R, lc["overload_time"], "[s]"),
            ("JamLevel", R, lc["jam_level"], "[x P_n]"),
            ("JamTime", R, lc["jam_time"], "[s]"),
            ("JamSpeed", R, lc["jam_speed"], "blade speed fraction = stall"),
            ("JamReverse", R, lc["jam_reverse"], "[m]"),
            ("VMin", R, v_min, "[m/s]"),
            ("VMax", R, v_max, "[m/s]"),
            ("IdleTau", R, A.idle_tau, "[s]"),
        ],
        "Track": [
            ("SensorX", R, A.sensor_x, "[m] height sensor, X from the blade"),
            ("ExitX", R, A.exit_x, "[m]"),
            ("MetrePerCount", R, m_per_count, "[m] encoder count (x4)"),
            ("PresenceHeight", R, A.presence_height, "[m]"),
            ("GapBridge", R, A.gap_bridge, "[m]"),
            ("ApproachDist", R, approach, "[m] entry feed reached before the blade"),
            ("StopMargin", R, A.approach_margin, "[m]"),
            ("CycleStopClearance", R, A.cycle_stop_clearance, "[m]"),
            ("RollerX", "Array[1..4] of Real", [x / 1000 for x in LAYOUT.roller_x], "[m] roller axes"),
            ("RollerOn", R, A.roller_on_offset, "[m]"),
            ("RollerOff", R, A.roller_off_offset, "[m]"),
            ("StrokeTime", R, FI.PNEU_CIRCUIT.hd_stroke_time, "[s] roller up/down"),
            ("HeightMin", R, FI.PROCESS.pallet_height_min - A.height_tolerance, "[m]"),
            ("HeightMax", R, FI.PROCESS.pallet_height_max + A.height_tolerance, "[m]"),
            ("LengthMin", R, A.length_range[0], "[m]"),
            ("LengthMax", R, A.length_range[1], "[m]"),
        ],
        "Tension": [
            ("PMin", "Array[0..1] of Real", [sp[b]["min"] for b in blades], "[bar] per blade " + "/".join(blades)),
            ("PNom", "Array[0..1] of Real", [sp[b]["nom"] for b in blades], "[bar]"),
            ("PMax", "Array[0..1] of Real", [sp[b]["max"] for b in blades], "[bar]"),
            ("Settle", R, A.tension_settle, "[s]"),
            ("CarMin", R, A.carriage_window_mm[0], "[mm]"),
            ("CarMax", R, A.carriage_window_mm[1], "[mm]"),
            ("CarRelease", R, A.carriage_release_mm, "[mm]"),
            ("LostDelay", R, A.tension_lost_delay, "[s]"),
        ],
        "Wheels": [
            ("Ppr", R, float(A.wheel_ppr), "targets per revolution"),
            ("Window", R, A.wheel_window, "[s]"),
            ("SlipLimit", R, lc["slip_limit"], ""),
            ("SlipDelay", R, A.slip_delay, "[s]"),
            ("SlipMinSpeed", R, A.slip_min_speed, "x set blade speed"),
        ],
        "AI": [
            ("PressureSpan", R, A.ai_span_pressure_bar, "[bar] 1S1 at 20 mA"),
            ("CarriageSpan", R, A.ai_span_carriage_mm, "[mm] 1S2 at 20 mA"),
            ("HeightSpan", R, A.ai_span_height, "[m] height sensor at 20 mA"),
        ],
        "Aux": [
            ("HornTime", R, A.start_warning, "[s]"),
            ("ExtractionTimeout", R, A.extraction_timeout, "[s]"),
            ("ExtractionRunon", R, A.extraction_runon, "[s]"),
            ("AirflowLostDelay", R, A.airflow_lost_delay, "[s]"),
            ("BlowInterval", R, A.blow_interval, "[s]"),
            ("BlowPulse", R, A.blow_pulse, "[s]"),
        ],
        "Options": [("FD01", "Bool", A.fd01_installed, "FD-01 turnover flipper installed")],
    }


def write_params(path: pathlib.Path) -> dict:
    P = params()
    out = ['DATA_BLOCK "DB_Params"', HEADER + "NON_RETAIN", "   VAR"]
    for sec, items in P.items():
        out.append(f"      {sec} : Struct")
        for name, typ, val, com in items:
            v = "[" + ", ".join(_fmt(x) for x in val) + "]" if isinstance(val, list) else _fmt(val)
            out.append(f"         {name} : {typ} := {v};" + (f"   // {com}" if com else ""))
        out.append("      END_STRUCT;")
    out += ["   END_VAR", "", "BEGIN", "", "END_DATA_BLOCK", ""]
    path.write_text("// GENERATED by 04_plc_automation/plc_gen.py - do not edit\n" + "\n".join(out),
                    encoding="utf-8")
    return P


def write_alarms(db_path: pathlib.Path, fc_path: pathlib.Path) -> list[dict]:
    n_words = math.ceil(len(ALARMS) / 16)
    db = ['DATA_BLOCK "DB_Alarms"', HEADER + "NON_RETAIN", "   VAR", "      A : Struct"]
    db += [f"         {n} : Bool;   // {c} {t}" for n, c, t in ALARMS]
    db += ["      END_STRUCT;", f"      W : Array[0..{n_words - 1}] of Word;   // HMI discrete alarms",
           "   END_VAR", "", "BEGIN", "", "END_DATA_BLOCK", ""]
    fc = ['FUNCTION "FC_AlarmPack" : Void', HEADER + "BEGIN"]
    rows = []
    for i, (n, c, t) in enumerate(ALARMS):
        w, b = divmod(i, 16)
        fc.append(f'   "DB_Alarms".W[{w}].%X{b} := "DB_Alarms".A.{n};')
        rows.append(dict(index=i, word=w, bit=b, name=n, cls="Fault" if c == "F" else "Warning", text=t))
    fc += ["END_FUNCTION", ""]
    gen = "// GENERATED by 04_plc_automation/plc_gen.py - do not edit\n"
    db_path.write_text(gen + "\n".join(db), encoding="utf-8")
    fc_path.write_text(gen + "\n".join(fc), encoding="utf-8")
    return rows


def generate() -> tuple[dict, list]:
    SRC.mkdir(exist_ok=True)
    P = write_params(SRC / "DB_Params.scl")
    rows = write_alarms(SRC / "DB_Alarms.scl", SRC / "FC_AlarmPack.scl")
    return P, rows


if __name__ == "__main__":
    generate()
