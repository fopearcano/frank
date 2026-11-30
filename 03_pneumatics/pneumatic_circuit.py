"""
FRANK - Phase 3: pneumatic circuit definition, sizing, safety functions and I/O.

Component identification per ISO 1219-2: <circuit><code><number>
  circuit 0 supply + safety exhaust, 1 blade tensioner, 2 hold-down rollers,
  3 micro-mist lubrication, 4 blow-off, 5 FD-01 provision (future turnover flipper)
  code A actuator, V valve, S sensor, Z other (FRL, reservoir, gauge, nozzle, silencer)
Inputs: 01_sizing_calculations/frank_inputs.py (PNEU, PNEU_CIRCUIT, FLIPPER) and the computed
sizing results (cylinder bores, strokes, pressures, air demand).
"""
from __future__ import annotations

import json
import math
import re
import pathlib
import sys
from dataclasses import dataclass, field

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "01_sizing_calculations"))

import frank_inputs as FI  # noqa: E402

RES = json.loads((ROOT / "01_sizing_calculations" / "results" / "sizing_results.json").read_text())
PC = FI.PNEU_CIRCUIT
P_ATM = FI.P_ATM_BAR
SUPPLIER = PC.supplier
ELEC = "electrical supplier"
# Reference series per tag (D-18). Final part numbers from the supplier configurator (open point 14).
REFS = {
    "0Z1": (SUPPLIER, "MS6-EM1 on-off valve, lockable"),
    "0Z2": (SUPPLIER, "MS6-LF filter, auto drain"),
    "0V0": (SUPPLIER, "MS6-LR regulator + MA gauge"),
    "0S1": (SUPPLIER, "SPAN pressure sensor, PNP output"),
    "0V1": (SUPPLIER, "MS6-SV-E safety valve (soft start, PL e)"),
    "0Z3": (SUPPLIER, "U-1/2 silencer"),
    "0Z4": (SUPPLIER, "VTUG valve terminal, VUVG-14 valves"),
    "1V6": (SUPPLIER, "MS4-EM1 on-off valve, lockable"),
    "1V1": (SUPPLIER, "H non-return valve"),
    "1Z1": (SUPPLIER, "CRVZS-10 air reservoir"),
    "1V2": (SUPPLIER, "LRP precision regulator, lockable"),
    "1Z2": (SUPPLIER, "MA-63 gauge"),
    "1S1": (SUPPLIER, "SPAN, 4-20 mA analogue variant"),
    "1V4": (SUPPLIER, "MS4-LR regulator"),
    "1V3": (SUPPLIER, "VUVG-L14 M52 in-line (reversible operation, to confirm)"),
    "1V5": (SUPPLIER, "GRLA exhaust flow control"),
    "1Z3": (SUPPLIER, "U-1/4 silencer"),
    "1A1": (SUPPLIER, "DSBG-160-125-PPVA-N3"),
    "1S2": (ELEC, "linear transducer 50 mm, 4-20 mA (e.g. Gefran)"),
    "1S3": (ELEC, "safety position switch (e.g. Pizzato, Schmersal)"),
    "2V1": (SUPPLIER, "MS6-LR regulator + gauge"),
    "2V2": (SUPPLIER, "VUVG-14 M53E on VTUG"),
    "2V3": (SUPPLIER, "VUVG-14 M53E on VTUG"),
    "2V4": (SUPPLIER, "VUVG-14 M53E on VTUG"),
    "2V5": (SUPPLIER, "VUVG-14 M53E on VTUG"),
    "2V6-2V13": (SUPPLIER, "GR-QS-8 in-line flow control"),
    "2A1-2A8": (SUPPLIER, "DSBC-40-125-PPVA-N3 + FENG-40-125-KF"),
    "2S1-2S4": (SUPPLIER, "SMT-8M-A, PNP, M8"),
    "2Z1": (SUPPLIER, "U-3/8 silencer"),
    "3V1": (SUPPLIER, "VUVG-14 3/2 NC on VTUG (used as 2/2)"),
    "3Z1": ("MQL specialist", "e.g. Dropsa Vectolub, Unist"),
    "3Z2-3Z3": ("MQL specialist", "nozzles supplied with 3Z1"),
    "4V1": (SUPPLIER, "MS4-LR regulator"),
    "4V2": (SUPPLIER, "VUVG-14 3/2 NC on VTUG (used as 2/2)"),
    "4Z1-4Z2": ("blow-off nozzles", "safety flat nozzle (e.g. Silvent)"),
    "5V1-5V2": (SUPPLIER, "VTUG blanking plates (spare positions)"),
}


@dataclass
class Component:
    tag: str
    circuit: int
    kind: str              # symbol / family key
    description: str
    spec: str
    qty: int = 1
    connection: str = ""
    setting: str = ""
    io: str = ""
    notes: str = ""


@dataclass
class IOPoint:
    address_hint: str      # signal type: DI, DO, AI, F-DI, F-DO
    tag: str
    description: str
    signal: str
    component: str


def _area(d_m: float) -> float:
    return math.pi * d_m * d_m / 4


def _req_qn(q_nl_min: float, p_g_bar: float) -> float:
    """Required nominal flow QN (6 bar in, 1 bar drop) to pass q at p_g with the allowed drop."""
    p2 = p_g_bar - PC.valve_dp_allow_bar + P_ATM
    return q_nl_min * math.sqrt(PC.qn_ref_p2_abs_bar / (PC.valve_dp_allow_bar * p2))


def _tube_for(q_nl_min: float, p_g_bar: float, v_max: float) -> tuple:
    q_act = q_nl_min / 60 / 1000 * P_ATM / (p_g_bar + P_ATM)       # m3/s at line pressure
    for od, idd in PC.tubes_mm:
        v = q_act / (math.pi * (idd / 1000) ** 2 / 4)
        if v <= v_max:
            return f"{od}/{idd}", v
    od, idd = PC.tubes_mm[-1]
    return f"{od}/{idd}", q_act / (math.pi * (idd / 1000) ** 2 / 4)


def _pipe_for(q_nl_min: float, p_g_bar: float, v_max: float) -> tuple:
    q_act = q_nl_min / 60 / 1000 * P_ATM / (p_g_bar + P_ATM)
    for dn, idd in PC.pipes_mm:
        v = q_act / (math.pi * (idd / 1000) ** 2 / 4)
        if v <= v_max:
            return dn, v
    dn, idd = PC.pipes_mm[-1]
    return dn, q_act / (math.pi * (idd / 1000) ** 2 / 4)


# ============================================================================ sizing
def sizing() -> dict:
    pn = RES["pneumatics"]
    t, hd, air = pn["tensioner"], pn["hold_down"], pn["air"]
    p_hd = hd["p_op"] / 1e5
    p_hd_set = math.ceil(p_hd * 10) / 10
    # hold-down: free-air flow of one roller (2 cylinders) moving in hd_stroke_time
    v_hd = hd["stroke"] / PC.hd_stroke_time
    ratio = (p_hd_set + P_ATM) / P_ATM
    q_ext = 2 * _area(hd["bore"]) * v_hd * ratio * 60e3
    q_ret = 2 * (_area(hd["bore"]) - _area(hd["rod"])) * v_hd * ratio * 60e3
    q_roller = max(q_ext, q_ret)
    qn_hd = _req_qn(q_roller, p_hd_set)
    tube_hd_valve, v_hd_valve = _tube_for(q_roller, p_hd_set, PC.branch_velocity_max)
    tube_hd_cyl, v_hd_cyl = _tube_for(q_roller / 2, p_hd_set, PC.branch_velocity_max)
    # mist and blow-off
    q_mist = FI.PNEU.mist_nozzles * FI.PNEU.mist_nozzle_NL_min
    q_blow = FI.PNEU.blow_nozzles * FI.PNEU.blow_nozzle_NL_min
    qn_mist = _req_qn(q_mist, PC.main_regulator_bar)
    qn_blow = _req_qn(q_blow, PC.blow_bar)
    # FD-01 provision: one page cylinder moving
    f = FI.FLIPPER
    q_fd = _area(f.bore) * f.stroke / PC.flipper_stroke_time * (f.p_bar + P_ATM) / P_ATM * 60e3
    # peak and average demand
    q_peak = PC.hd_simultaneous_rollers * q_roller + q_mist + q_blow
    q_peak_fd = q_peak + q_fd
    qn_frl = _req_qn(q_peak_fd, PC.main_regulator_bar)
    pipe_main, v_main = _pipe_for(q_peak_fd, PC.main_regulator_bar, PC.main_velocity_max)
    # tension circuit: hold time on supply loss and release pressure check
    t_hold = FI.PNEU.tension_reservoir * 1e3 * (PC.main_regulator_bar - PC.tension_hold_min_bar) \
        / PC.tension_leak_NL_min
    f_release = PC.tension_release_bar * 1e5 * (_area(t["bore"]) - _area(t["rod"]))
    # exhaust time of the circuits behind the safety valve (2..5)
    v_cyl = hd["n_cyl"] * (_area(hd["bore"]) + _area(hd["bore"]) - _area(hd["rod"])) * hd["stroke"]
    idd = {f"{o}/{i}": i for o, i in PC.tubes_mm}[tube_hd_cyl] / 1000
    v_tubes = hd["n_cyl"] * 2 * PC.hd_line_length * _area(idd)
    v_header = PC.header_length * _area(PC.pipes_mm[0][1] / 1000)
    v_dn = v_cyl + v_tubes + v_header
    nl = v_dn * 1e3 * (PC.main_regulator_bar - PC.exhaust_residual_bar)
    t_exh = nl / (0.5 * PC.safety_valve_qn_exhaust) * 60
    return dict(
        p_hd_set=p_hd_set, v_hd=v_hd, q_roller=q_roller, qn_hd=qn_hd,
        tube_hd_valve=tube_hd_valve, v_hd_valve=v_hd_valve, tube_hd_cyl=tube_hd_cyl, v_hd_cyl=v_hd_cyl,
        q_mist=q_mist, q_blow=q_blow, qn_mist=qn_mist, qn_blow=qn_blow, q_fd=q_fd,
        q_peak=q_peak, q_peak_fd=q_peak_fd, qn_frl=qn_frl, pipe_main=pipe_main, v_main=v_main,
        q_avg=air["q_total"], q_avg_fd=air["q_total"] + air["q_flipper_provision"],
        t_hold_min=t_hold, f_release=f_release, v_downstream_l=v_dn * 1e3, t_exhaust=t_exh,
        tension_p_min=t["p_min"] / 1e5, tension_p_max=t["p_max"] / 1e5,
    )


# ============================================================================ components
def components(sz: dict) -> list[Component]:
    pn = RES["pneumatics"]
    t, hd = pn["tensioner"], pn["hold_down"]
    tb, ts = t["bore"] * 1e3, t["stroke"] * 1e3
    hb, hr, hs = hd["bore"] * 1e3, hd["rod"] * 1e3, hd["stroke"] * 1e3
    main = f"G1/2 ({sz['pipe_main']} distribution)"
    c = [
        # ---- 0: supply and safety exhaust
        Component("0Z1", 0, "shutoff_lock", "Main shut-off valve, manual, lockable, exhausting (3/2)",
                  "padlockable in OFF, downstream exhausted when OFF (EN ISO 4414, EN ISO 14118)", 1, main,
                  notes="energy isolation for maintenance"),
        Component("0Z2", 0, "filter", "Filter / water separator with automatic drain", "5 µm, metal bowl guard",
                  1, main),
        Component("0V0", 0, "regulator", "Main pressure regulator with gauge", "0.5-10 bar, relieving",
                  1, main, setting=f"{PC.main_regulator_bar:g} bar"),
        Component("0S1", 0, "pressure_switch", "Pressure switch, supply low", "adjustable, PNP 24 V DC",
                  1, "G1/4", setting=f"OFF below {PC.supply_low_bar:g} bar", io="DI"),
        Component("0V1", 0, "safety_valve",
                  "Safety exhaust valve with soft start, redundant, internally monitored",
                  "Cat. 4 / PL e capable, 2 x 24 V DC coils, 2 monitoring outputs, exhaust QN "
                  f">= {PC.safety_valve_qn_exhaust:.0f} NL/min", 1, main,
                  io="2 x F-DO, 1-2 x DI (monitoring)", notes="supplies circuits 2-5 (not the tensioner)"),
        Component("0Z3", 0, "silencer", "Silencer, safety-valve exhaust", "high-flow, G1/2", 1, "G1/2"),
        # ---- 1: blade tensioner (supplied upstream of 0V1, held by check valve + reservoir)
        Component("1V6", 1, "shutoff_lock", "Tension circuit shut-off, manual, lockable, exhausting (3/2)",
                  "exhausts reservoir and tension cylinder for blade change / maintenance", 1, "G3/8"),
        Component("1V1", 1, "check", "Check valve", "cracking <= 0.2 bar", 1, "G3/8",
                  notes="keeps tension if supply pressure drops"),
        Component("1Z1", 1, "reservoir", f"Air reservoir {FI.PNEU.tension_reservoir*1e3:.0f} L",
                  "simple pressure vessel Dir. 2014/29/EU (CE), PS 11 bar (PS x V = 110 bar L), drain valve", 1, "G3/8"),
        Component("1V2", 1, "regulator", "Precision pressure regulator, self-relieving, reverse-flow function",
                  "0.5-6 bar, hysteresis <= 0.02 bar, lockable knob", 1, "G3/8",
                  setting=f"{sz['tension_p_min']:.1f}-{sz['tension_p_max']:.1f} bar per blade (table)",
                  notes="replaces the proportional regulator of D-09: no pressure loss on power failure"),
        Component("1Z2", 1, "gauge", "Pressure gauge Ø63, class 1.0", "0-10 bar", 1, "G1/4"),
        Component("1S1", 1, "transducer", "Pressure transducer, blade tension", "0-10 bar, 4-20 mA, 0.5 % FS",
                  1, "G1/4", io="AI"),
        Component("1V4", 1, "regulator", "Pressure regulator, carriage release", "0.5-6 bar", 1, "G1/4",
                  setting=f"{PC.tension_release_bar:g} bar", notes=f"retracts carriage with "
                  f"{sz['f_release']/1e3:.1f} kN for blade change"),
        Component("1V3", 1, "valve_52_dual", "Solenoid valve 5/2 monostable, dual-pressure supply (ports 3/5)",
                  "24 V DC, de-energised = TENSION (fail-safe), energised = RELEASE; manual override "
                  "locked", 1, "G1/4", io="F-DO (PM switching, SF-06)",
                  notes="stand-alone (not on the valve terminal); switched by the F-program only with the "
                        "cutting drive in STO for the worst-case run-down time"),
        Component("1V5", 1, "flow_control", "One-way flow control, meter-out, rod side",
                  "limits carriage speed after a blade break", 1, "G1/4"),
        Component("1Z3", 1, "silencer", "Silencer", "G1/4", 1, "G1/4"),
        Component("1A1", 1, "cylinder", f"Cylinder ISO 15552 Ø{tb:.0f}/{t['rod']*1e3:.0f} x {ts:.0f}",
                  "double acting, adjustable cushioning both ends, magnetic piston, rod clevis + rear "
                  "trunnion/flange", 1, "G3/8", notes="acts through the 1:2.5 lever on the idler carriage"),
        Component("1S2", 1, "position_sensor", "Linear position sensor, tension carriage",
                  "50 mm stroke, 4-20 mA (blade stretch/wear, blade break)", 1, "", io="AI"),
        Component("1S3", 1, "limit_switch", "Safety position switch, carriage over-travel (blade break)",
                  "positive opening, 2 NC", 1, "", io="F-DI"),
        # ---- 2: hold-down rollers (behind the safety valve)
        Component("2V1", 2, "regulator", "Pressure regulator, hold-down zone of the valve terminal",
                  "0.5-6 bar, relieving, gauge", 1, "G1/2", setting=f"{sz['p_hd_set']:.1f} bar (2.5-4.5)"),
        Component("2V2", 2, "valve_53_ec", "Solenoid valve 5/3 exhaust centre (APB), roller 1",
                  f"on valve terminal, 24 V DC, QN >= {sz['qn_hd']:.0f} NL/min", 1, "", io="2 x DO"),
        Component("2V3", 2, "valve_53_ec", "Solenoid valve 5/3 exhaust centre (APB), roller 2",
                  f"on valve terminal, 24 V DC, QN >= {sz['qn_hd']:.0f} NL/min", 1, "", io="2 x DO"),
        Component("2V4", 2, "valve_53_ec", "Solenoid valve 5/3 exhaust centre (APB), roller 3",
                  f"on valve terminal, 24 V DC, QN >= {sz['qn_hd']:.0f} NL/min", 1, "", io="2 x DO"),
        Component("2V5", 2, "valve_53_ec", "Solenoid valve 5/3 exhaust centre (APB), roller 4",
                  f"on valve terminal, 24 V DC, QN >= {sz['qn_hd']:.0f} NL/min", 1, "", io="2 x DO"),
        Component("2V6-2V13", 2, "flow_control", "One-way flow control, meter-out (2 per roller)",
                  "push-in, on the valve outlets", 8, f"tube {sz['tube_hd_valve']}"),
        Component("2A1-2A8", 2, "cylinder", f"Cylinder ISO 15552 Ø{hb:.0f}/{hr:.0f} x {hs:.0f} with guide unit "
                  "(2 per roller)", "double acting, cushioning, magnetic piston, FENG-type guide unit",
                  8, "G1/4", notes="axle block on the guide yoke"),
        Component("2S1-2S4", 2, "reed", "Cylinder sensor, roller UP (1 per roller)", "PNP 24 V DC, M8", 4, "",
                  io="4 x DI"),
        Component("2Z1", 2, "silencer", "Silencer, valve terminal exhaust", "G3/8", 1, "G3/8"),
        # ---- 3: micro-mist lubrication
        Component("3V1", 3, "valve_22", "Solenoid valve 2/2 NC (on valve terminal), micro-mist",
                  f"QN >= {sz['qn_mist']:.0f} NL/min", 1, "", io="DO"),
        Component("3Z1", 3, "mql", "Minimum-quantity lubrication unit (MQL), external mixing",
                  "oil reservoir 1 L with level switch, 2 outlets, adjustable oil and air", 1, "G1/4",
                  io="DI (oil level)", notes="nozzles aimed at the band only, never at the tyres"),
        Component("3Z2-3Z3", 3, "nozzle", "MQL nozzle, flexible arm", "blade entry, above / below", 2, ""),
        # ---- 4: blow-off
        Component("4V1", 4, "regulator", "Pressure regulator, blow-off", "0.5-6 bar", 1, "G1/4",
                  setting=f"{PC.blow_bar:g} bar"),
        Component("4V2", 4, "valve_22", "Solenoid valve 2/2 NC (on valve terminal), blow-off",
                  f"QN >= {sz['qn_blow']:.0f} NL/min, pulsed", 1, "", io="DO"),
        Component("4Z1-4Z2", 4, "nozzle", "Flat jet nozzle, wheel tyres / guides", "safety nozzle EN ISO 4414", 2, ""),
        # ---- 5: FD-01 provision
        Component("5V1-5V2", 5, "spare", "Spare 5/3 positions + blanking plates on the valve terminal (FD-01)",
                  "reserved for the future turnover flipper", 2, "", io="4 x DO spare"),
        # ---- common
        Component("0Z4", 0, "terminal", "Valve terminal", "8 positions, 2 pressure zones (hold-down / "
                  "auxiliary), 24 V DC, PROFINET or multipin", 1, "G1/2 supply"),
    ]
    return c


def sort_key(c: Component) -> tuple:
    """Parts-list order: circuit, code letter, first number."""
    m = re.match(r"(\d)([A-Z])(\d+)", c.tag)
    return (c.circuit, m.group(2), int(m.group(3)))


def io_points(comps: list[Component]) -> list[IOPoint]:
    io = [
        IOPoint("F-DO", "0V1-Y1", "Safety exhaust valve, channel 1", "24 V DC", "0V1"),
        IOPoint("F-DO", "0V1-Y2", "Safety exhaust valve, channel 2", "24 V DC", "0V1"),
        IOPoint("DI", "0V1-S1", "Safety exhaust valve monitoring (switched)", "PNP", "0V1"),
        IOPoint("DI", "0S1", "Supply pressure OK", "PNP", "0S1"),
        IOPoint("F-DO", "1V3-Y1", "Tension carriage RELEASE (blade change only, blade in STO)", "24 V DC", "1V3"),
        IOPoint("AI", "1S1", "Blade tension pressure", "4-20 mA", "1S1"),
        IOPoint("AI", "1S2", "Tension carriage position", "4-20 mA", "1S2"),
        IOPoint("F-DI", "1S3", "Carriage over-travel / blade break (2 NC)", "2 x 24 V DC", "1S3"),
    ]
    for k in range(4):
        io += [IOPoint("DO", f"2V{k+2}-Y1", f"Hold-down roller {k+1} DOWN", "24 V DC", f"2V{k+2}"),
               IOPoint("DO", f"2V{k+2}-Y2", f"Hold-down roller {k+1} UP", "24 V DC", f"2V{k+2}"),
               IOPoint("DI", f"2S{k+1}", f"Hold-down roller {k+1} is UP", "PNP", f"2S{k+1}")]
    io += [IOPoint("DO", "3V1-Y1", "Micro-mist ON", "24 V DC", "3V1"),
           IOPoint("DI", "3Z1-S1", "MQL oil level low", "PNP", "3Z1"),
           IOPoint("DO", "4V2-Y1", "Blow-off pulse", "24 V DC", "4V2")]
    io += [IOPoint("DO", f"5V1-Y{k+1}", "FD-01 spare valve coil", "24 V DC", f"5V{k//2+1}") for k in range(4)]
    io += [IOPoint("DI", f"5S{k+1}", "FD-01 spare input", "PNP", "-") for k in range(8)]
    io += [IOPoint("F-DI", "5S9", "FD-01 spare safety input (flipping-zone protective device)", "2 x 24 V DC", "-")]
    return io


SAFETY_FUNCTIONS = [
    ("PSF-1", "Safe exhaust of circuits 2-5 (hold-down, mist, blow-off, FD-01)",
     "E-stop (after SS1 of the blade), wheel-housing doors not closed and locked, blade break, valve "
     "feedback fault (Phase 4: SF-01, SF-02, SF-05)",
     "0V1 redundant monitored safety valve, 2 x F-DO from the safety PLC, monitoring feedback",
     "PL d, Cat. 3 (valve Cat. 4 capable)"),
    ("PSF-2", "Blade tension monitoring and blade-break detection",
     "tension pressure outside the window of the selected blade, carriage over-travel",
     "1S1 (AI), 1S2 (AI) in the standard PLC; 1S3 positive-opening switch on F-DI -> SS1 of the "
     "cutting drive + feed stop", "PL c target (1S3 channel), to confirm in the risk assessment"),
    ("PSF-3", "Tension held during the stopping of the blade",
     "any stop including power or supply failure",
     "1V1 check valve + 1Z1 reservoir + 1V2 manual self-relieving regulator (no electronics), 1V3 "
     "de-energised = TENSION", "design measure (no PL), verified at commissioning"),
    ("PSF-4", "Energy isolation and dissipation (EN ISO 14118, EN ISO 4414)",
     "maintenance, blade change, cleaning",
     "0Z1 lockable exhausting shut-off (whole machine), 1V6 lockable exhausting shut-off of the "
     "tension circuit incl. reservoir; hold-down rollers rest on the bed when exhausted",
     "procedure in the operator manual (lock-out / tag-out)"),
]


def report(sz: dict, comps, io) -> str:
    pn = RES["pneumatics"]
    t = pn["tensioner"]
    L_ = ["# FRANK - Phase 3 Pneumatics Report", "",
          "Generated by `03_pneumatics/run_pneumatics.py` from `frank_inputs.py` and "
          "`sizing_results.json`. Drawing: `output/pneumatic_schematic.svg|dxf|png` (ISO 1219-1). "
          "BOM: `output/pneumatic_bom.xlsx|csv`. I/O: `output/pneumatic_io.csv`.", "",
          "## Circuit description", "",
          f"- **Supply (0):** workshop line 6-8 bar -> lockable exhausting shut-off 0Z1 -> filter / water "
          f"separator 0Z2 -> main regulator 0V0 at {PC.main_regulator_bar:g} bar -> supply-low switch 0S1. "
          "Circuit 1 branches off here; circuits 2-5 are fed through the redundant, monitored safety "
          "exhaust valve 0V1 (soft start) and the valve terminal 0Z4.",
          "- **Blade tensioner (1):** 1V6 lockable shut-off -> check valve 1V1 -> 10 L reservoir 1Z1 -> "
          "manual precision regulator 1V2 (self-relieving, reverse flow) -> 5/2 valve 1V3 with dual "
          "pressure: de-energised the piston side gets the tension pressure and the rod side exhausts "
          f"through the meter-out 1V5; energised (blade change, blade stopped) the rod side gets "
          f"{PC.tension_release_bar:g} bar from 1V4 and retracts the carriage. Tension is held on any "
          "stop, power failure or supply failure.",
          f"- **Hold-down (2):** zone regulator 2V1 at {sz['p_hd_set']:.1f} bar; one 5/3 exhaust-centre "
          "valve per roller drives its two guided cylinders in parallel; meter-out flow controls set the "
          "lowering speed; one UP sensor per roller. Exhausted, the rollers rest on the pallet/bed.",
          "- **Micro-mist (3)** and **blow-off (4):** 2/2 valves on the valve terminal; MQL nozzles aimed "
          "at the band only (tyre traction).",
          "- **FD-01 provision (5):** 2 spare 5/3 positions with blanking plates.", "",
          "## Design change vs. Phase 1", "",
          "- **D-17 (proposed):** the blade tension is set with a manual precision regulator instead of "
          "the proportional regulator of D-09.",
          "  - *Why:* after an E-stop the flywheels still store 16 kJ (at 18 m/s) and need up to 8 s (SS1) to stop. A "
          "proportional regulator follows its PLC setpoint: when the PLC output drops (E-stop, PLC STOP, "
          "24 V loss) it lowers the pressure or vents, and many types vent on loss of supply voltage. A "
          "slack band on wheels still turning at up to 22 m/s can run off the wheels or break.",
          "  - *Solution:* check valve 1V1 + 10 L reservoir 1Z1 + manual self-relieving precision "
          "regulator 1V2 + 5/2 valve 1V3 spring-returned to TENSION. No electrical signal is needed to "
          "keep the tension; with the supply lost it is held for about "
          f"{sz['t_hold_min']:.0f} min.",
          "  - *Operation:* the pneumatic cylinder gives a constant force, so blade stretch and wear are "
          "compensated automatically. The knob is set (and locked) only when the blade type changes, "
          f"reading the table on the HMI ({sz['tension_p_min']:.1f}-{sz['tension_p_max']:.1f} bar). "
          "The PLC compares 1S1 with the window of the blade selected on the HMI and does not start the "
          "blade if it is outside.",
          "  - *Alternative rejected:* proportional regulator + pilot-operated check valve locking the "
          "cylinder: more parts, the trapped air drifts with leakage and temperature, and the setting "
          "still depends on the PLC.", "",
          f"## Supplier (D-18)", "",
          f"Single pneumatic supplier **{SUPPLIER}** (choice delegated by the owner): the FENG guide units "
          "already in the CAD (D-16) are Festo; one source gives the safety valve with PL e data for the "
          f"SISTEMA verification (Phase 4), the precision regulator and the valve terminal. "
          f"{PC.supplier_alt} is the priced alternative in Phase 5. Reference series are in the BOM; final "
          "part numbers come from the supplier configurator. Not from the pneumatic supplier: MQL unit, "
          "blow-off nozzles, 1S2 position transducer and 1S3 safety switch (electrical supplier).", "",
          "## Sizing", "",
          "| Item | Value | Basis |", "|---|---|---|",
          f"| Hold-down roller (2 cyl.) peak flow | {sz['q_roller']:.0f} NL/min | stroke in {PC.hd_stroke_time:g} s "
          f"({sz['v_hd']:.2f} m/s) at {sz['p_hd_set']:.1f} bar |",
          f"| Valve QN required, hold-down 5/3 | >= {sz['qn_hd']:.0f} NL/min | Δp {PC.valve_dp_allow_bar:g} bar at "
          "peak flow |",
          f"| Tube valve -> tee / tee -> cylinder | {sz['tube_hd_valve']} ({sz['v_hd_valve']:.0f} m/s) / "
          f"{sz['tube_hd_cyl']} ({sz['v_hd_cyl']:.0f} m/s) | <= {PC.branch_velocity_max:g} m/s |",
          f"| Valve QN required, mist / blow-off | >= {sz['qn_mist']:.0f} / {sz['qn_blow']:.0f} NL/min | |",
          f"| Peak demand (2 rollers + mist + blow-off) | {sz['q_peak']:.0f} NL/min | with FD-01 "
          f"{sz['q_peak_fd']:.0f} NL/min |",
          f"| Average demand (FAD) | {sz['q_avg']:.0f} NL/min | with FD-01 {sz['q_avg_fd']:.0f} NL/min |",
          f"| FRL / safety valve QN required | >= {sz['qn_frl']:.0f} NL/min | G1/2 size |",
          f"| Main distribution | {sz['pipe_main']} ({sz['v_main']:.0f} m/s at peak incl. FD-01) | <= "
          f"{PC.main_velocity_max:g} m/s |",
          f"| Tension hold time on supply loss | {sz['t_hold_min']:.0f} min | 10 L from {PC.main_regulator_bar:g} to "
          f"{PC.tension_hold_min_bar:g} bar, leakage {PC.tension_leak_NL_min:g} NL/min (SS1 needs 8 s) |",
          f"| Tension pressure per blade | {sz['tension_p_min']:.1f}-{sz['tension_p_max']:.1f} bar | Phase 1 table |",
          f"| Carriage release force | {sz['f_release']/1e3:.1f} kN at {PC.tension_release_bar:g} bar | rod side |",
          f"| Volume exhausted by 0V1 | {sz['v_downstream_l']:.1f} L | cylinders + lines + header |",
          f"| Exhaust time to {PC.exhaust_residual_bar:g} bar | ~{sz['t_exhaust']:.1f} s | mean flow 50 % of "
          f"{PC.safety_valve_qn_exhaust:.0f} NL/min |",
          "",
          "## Pneumatic safety functions (input for Phase 4 and the risk assessment)", "",
          "| ID | Function | Trigger | Realisation | Target |", "|---|---|---|---|---|",
          *[f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in SAFETY_FUNCTIONS],
          "",
          "## Settings at commissioning", "",
          "| Component | Setting |", "|---|---|",
          *[f"| {x.tag} {x.description} | {x.setting} |" for x in comps if x.setting],
          "| 1V5, 2V6-2V13 flow controls | lowering speed <= 0.25 m/s, no bounce on the pallet |",
          "| 1A1, 2A1-2A8 cushioning | adjust at first run, no end-stop impact |",
          "",
          f"## I/O summary ({len(io)} points, detail in `output/pneumatic_io.csv`)", "",
          "| Type | Count |", "|---|---|",
          *[f"| {k} | {sum(1 for p in io if p.address_hint == k)} |" for k in ("DI", "DO", "AI", "F-DI", "F-DO")],
          ""]
    return "\n".join(L_)
