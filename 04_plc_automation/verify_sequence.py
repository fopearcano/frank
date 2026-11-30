"""
FRANK - Phase 4: sequence tests of the complete standard program (OB30 -> FB_Machine and all
sub-FBs, OB1 -> FC_AlarmPack) executed by scl_sim against simple plant models (drives with ramps,
conveyor + encoder, pallets under the height sensor, wheel sensors, hold-down cylinders with UP
sensors, extraction airflow) and the behavioural model of the F-program (safety.FModel).
Each scenario checks states, outputs and alarms. Run: python verify_sequence.py
"""
from __future__ import annotations

import glob
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import automation_spec as AS  # noqa: E402
import safety  # noqa: E402
import scl_sim  # noqa: E402

RAW = 27648


class Bench:
    def __init__(self, fast_runup=True):
        self.sigs = AS.signals()
        self.prog = scl_sim.Program(sorted(glob.glob(str(HERE / "src" / "*.scl"))), AS.sim_tags(self.sigs))
        self.P = self.prog.dbs["DB_Params"]
        self.tag = self.prog.tags
        self.hmi = self.prog.dbs["DB_HMI"]
        self.sif = self.prog.dbs["DB_SafetyIf"]
        self.alarm = self.prog.dbs["DB_Alarms"]["A"]
        self.m = self.prog.dbs["iMachine"]
        rd = safety.rundown()
        self.f = safety.FModel(rd["t_unlock"], rd["t_ss1"])
        self.dt = self.P["Aut"]["PlcCycle"]
        self.t = 0.0
        cut = self.P["Cut"]
        # plant state
        self.cut_rpm = 0.0
        self.cut_nom_rpm = cut["BladeSpeedNom"] / (math.pi * cut["WheelDiameter"]) * 60 * cut["BeltRatio"]
        self.cut_ramp = self.cut_nom_rpm / (3.0 if fast_runup else 15.0)   # rpm/s
        self.cut_down = self.cut_nom_rpm / 8.0
        self.feed_rpm = 0.0
        self.enc = 0.0
        self.wheel = [0.0, 0.0]
        self.slip_b = 0.0
        self.pallets = []          # dicts: x_le, length, height, gaps [(from_le, len)]
        self.roller = [0.0] * 4    # 0 up, 1 down
        self.extra_power = 0.0
        self.c_cut = (cut["Pn"] - self.P["FeedCtrl"]["PIdle"]) / 0.10 ** 0.7   # sustainable ~0.1 m/s
        self.airflow_t = 0.0
        self.estop_ok, self.doors_ok, self.trip_ok, self.break_ok = True, True, True, True
        self.pressure_bar, self.carriage_mm = 3.55, 20.0
        self.log = []
        self.hist = {"rollers_down": [0] * 4, "states": [], "passes": 0}
        self.tag.update({"I_Stop": True, "I_0S1_AirOK": True, "I_DrawerIn": True})
        self.hmi["Set"].vals["BladeType"] = 1          # 34x1.1 blade, tension set to its nominal value

    # ------------------------------------------------------------------ plant + F model + PLC cycle
    def step(self, n=1):
        for _ in range(n):
            self._step()

    def run_for(self, seconds):
        self.step(round(seconds / self.dt))

    def run_until(self, cond, timeout, msg):
        steps = round(timeout / self.dt)
        for _ in range(steps):
            if cond():
                return
            self._step()
        if not cond():
            raise AssertionError(f"timeout ({timeout} s): {msg}; state {self.state}")

    @property
    def state(self):
        return self.m["State"]

    def _step(self):
        dt, tg, P = self.dt, self.tag, self.P
        standstill = self.cut_rpm < 1.0
        st = self.f.step(dt, self.estop_ok, self.doors_ok, self.trip_ok, self.break_ok, tg["I_Reset"],
                         self.sif["Req"]["ReleaseTension"], self.sif["Req"]["UnlockDoors"], standstill)
        for k, v in st.items():
            self.sif["Sts"].vals[k] = v
        # ---- drives
        cut_sto, feed_sto = st["CutSTO"], st["FeedSTO"]
        stw, nsoll = tg["QW_Cut_STW1"], tg["QW_Cut_NSOLL"]
        on = bool(stw & 1) and bool(stw & 2) and bool(stw & 4)
        ss1 = not st["SafetyOK"]
        target = nsoll / 16384 * P["Cut"]["RefSpeed"] if (on and not ss1 and not cut_sto) else 0.0
        if cut_sto:
            self.cut_rpm = max(0.0, self.cut_rpm - self.cut_down * dt)
        elif target > self.cut_rpm:
            self.cut_rpm = min(target, self.cut_rpm + self.cut_ramp * dt)
        else:
            self.cut_rpm = max(target, self.cut_rpm - self.cut_down * dt)
        running_cut = (on and not ss1 and not cut_sto) or self.cut_rpm > 1.0
        zsw = 0b1 | (0b10 if on else 0) | (0b100 if running_cut else 0)
        tg["IW_Cut_ZSW1"] = zsw
        tg["IW_Cut_NIST"] = round(self.cut_rpm / P["Cut"]["RefSpeed"] * 16384)
        stw_f, ns_f = tg["QW_Feed_STW1"], tg["QW_Feed_NSOLL"]
        on_f = bool(stw_f & 1) and not feed_sto
        self.feed_rpm = ns_f / 16384 * P["Feed"]["RefSpeed"] if on_f else 0.0
        tg["IW_Feed_ZSW1"] = 0b1 | (0b110 if on_f else 0)
        tg["IW_Feed_NIST"] = round(self.feed_rpm / P["Feed"]["RefSpeed"] * 16384)
        v_feed = self.feed_rpm / P["Feed"]["GearRatio"] * P["Feed"]["ChainPerRev"] / 60.0
        dx = v_feed * dt
        self.enc += dx / P["Track"]["MetrePerCount"]
        tg["ID_EncCount"] = int(self.enc)
        for p in self.pallets:
            p["x_le"] += dx
        # ---- cutting power: idle + pallet in the kerf (P ~ v^0.7) + injected extra
        v_blade = self.cut_rpm / P["Cut"]["BeltRatio"] * math.pi * P["Cut"]["WheelDiameter"] / 60
        p_idle = P["FeedCtrl"]["PIdle"] * (v_blade / P["Cut"]["BladeSpeedNom"]) ** 1.5
        in_kerf = any(p["x_le"] >= 0.0 and p["x_le"] - p["length"] <= 0.0 for p in self.pallets)
        p_cut = self.c_cut * max(v_feed, 0.0) ** 0.7 if (in_kerf and v_blade > 1.0) else 0.0
        power = min(p_idle + p_cut + self.extra_power, 1.5 * P["Cut"]["Pn"]) if running_cut else 0.0
        tg["IW_Cut_PIST"] = round(power / P["Cut"]["RefPower"] * 16384)
        # ---- wheels
        rev = v_blade * dt / (math.pi * P["Cut"]["WheelDiameter"])
        self.wheel[0] += rev * P["Wheels"]["Ppr"]
        self.wheel[1] += rev * P["Wheels"]["Ppr"] * (1.0 - self.slip_b)
        tg["ID_WheelA"], tg["ID_WheelB"] = int(self.wheel[0]), int(self.wheel[1])
        # ---- height sensor at SensorX
        h = 0.0
        xs = P["Track"]["SensorX"]
        for p in self.pallets:
            rel = p["x_le"] - xs                         # distance of the sensor behind the leading edge
            if 0.0 <= rel <= p["length"] and not any(a <= rel <= a + b for a, b in p.get("gaps", ())):
                h = max(h, p["height"])
        tg["IW_Height"] = round(min(h / P["AI"]["HeightSpan"], 1.0) * RAW)
        tg["IW_1S1_Pressure"] = round(self.pressure_bar / P["AI"]["PressureSpan"] * RAW)
        tg["IW_1S2_Carriage"] = round((1.0 if st["ReleaseOn"] else self.carriage_mm) / P["AI"]["CarriageSpan"] * RAW)
        # ---- pneumatics: rollers (gravity when exhausted), 0V1 monitoring
        air = st["ExhaustOn"]
        tg["I_0V1_Mon"] = air
        stroke = P["Track"]["StrokeTime"]
        for k in range(4):
            down, up = tg[f"Q_2V{k+2}_Y1"], tg[f"Q_2V{k+2}_Y2"]
            old = self.roller[k]
            if air and up and not down:
                self.roller[k] = max(0.0, old - dt / stroke)
            else:
                self.roller[k] = min(1.0, old + dt / stroke)
            if old < 0.5 <= self.roller[k]:
                self.hist["rollers_down"][k] += 1
            tg[f"I_2S{k+1}_Up"] = self.roller[k] < 0.05
        # ---- extraction airflow 1 s after the run request
        self.airflow_t = self.airflow_t + dt if tg["Q_ExtractionOn"] else 0.0
        tg["I_Airflow"] = self.airflow_t >= 1.0
        # ---- PLC
        self.prog.run_ob("OB30_Control")
        self.prog.run_ob("OB1_Main")
        self.t += dt
        if not self.hist["states"] or self.hist["states"][-1] != self.state:
            self.hist["states"].append(self.state)
        self.pallets = [p for p in self.pallets if p["x_le"] - p["length"] < 3.0]

    # ------------------------------------------------------------------ operator actions
    def press(self, tag, seconds=0.1, value=True):
        self.tag[tag] = value
        self.run_for(seconds)
        self.tag[tag] = not value
        self.step(1)

    def hmi_cmd(self, name, seconds=0.1):
        self.hmi["Cmd"].vals[name] = True
        self.run_for(seconds)
        self.hmi["Cmd"].vals[name] = False

    def load_pallet(self, length=0.8, height=0.144, gaps=()):
        """Place a pallet against the next pusher behind the last one (pusher pitch)."""
        pitch = 56 * 0.0254
        x0 = self.P["Track"]["SensorX"] - 0.25
        if self.pallets:
            x0 = min(x0, min(p["x_le"] - p["length"] for p in self.pallets) - (pitch - length))
        self.pallets.append(dict(x_le=x0, length=length, height=height, gaps=gaps))

    def power_up_auto(self):
        self.tag["I_ModeAuto"] = True
        self.run_for(0.5)
        self.press("I_Reset")
        self.run_for(self.P["Tension"]["Settle"] + 0.2)
        assert self.sif["Sts"]["SafetyOK"], "safety not OK after reset"
        assert self.hmi["Sts"]["StartPermit"], "no start permit"

    def start(self):
        self.press("I_Start")
        assert self.state == 10, f"start warning expected, state {self.state}"
        self.run_until(lambda: self.state == 30, 30.0, "run-up to RUN")

    def active_alarms(self):
        return [k for k, v in self.alarm.vals.items() if v]


# ============================================================================ scenarios
def t_auto_cycle(b: Bench):
    b.power_up_auto()
    b.press("I_Start", 0.2)
    assert b.tag["Q_Horn"], "start-up warning horn"
    b.run_until(lambda: b.state == 30, 30.0, "RUN")
    assert b.tag["Q_ExtractionOn"] and b.tag["Q_LampGreen"] and b.tag["Q_3V1_Y1"]
    for _ in range(4):
        b.load_pallet(0.8, 0.144)
    b.run_until(lambda: b.m["Track"]["PassesDone"] >= 4, 120.0, "4 passes")
    b.run_for(3.0)
    assert all(n >= 4 for n in b.hist["rollers_down"]), f"rollers lowered {b.hist['rollers_down']}"
    assert b.m["Track"]["LastLength"] > 0.75 and abs(b.m["Track"]["LastHeight"] - 0.144) < 0.005
    b.hmi_cmd("CycleStop")
    b.run_until(lambda: b.state == 0, 30.0, "cycle stop -> STOPPED")
    assert b.tag["Q_ExtractionOn"], "extraction run-on"
    b.run_for(b.P["Aux"]["ExtractionRunon"] + 0.5)
    assert not b.tag["Q_ExtractionOn"], "extraction off after run-on"
    assert not b.active_alarms(), b.active_alarms()
    return f"4 passes, rollers lowered {b.hist['rollers_down']}, states {b.hist['states']}"


def t_estop(b: Bench):
    b.power_up_auto()
    b.start()
    b.load_pallet()
    b.run_until(lambda: b.m["Track"]["PassActive"] and b.m["Track"]["S"] > 0.2, 30.0, "pallet in the cut")
    b.estop_ok = False
    b.step(2)
    assert b.state == 90 and b.tag["QW_Feed_NSOLL"] == 0 and b.tag["Q_LampRed"]
    assert b.alarm["EStop"]
    b.run_until(lambda: b.sif["Sts"]["CutSTO"], b.f.t_ss1 + 1.0, "SS1 -> STO")
    b.step(2)
    assert not b.tag["I_0V1_Mon"], "0V1 exhausted at STO"
    b.run_until(lambda: b.state == 91, 15.0, "FAULT after run-down")
    b.press("I_Reset")
    assert b.state == 91, "reset with E-stop still pressed must not restart"
    b.estop_ok = True
    b.run_for(0.2)
    b.press("I_Reset")
    assert b.state == 0 and b.sif["Sts"]["SafetyOK"]
    b.start()
    b.run_until(lambda: b.m["Track"]["PassesDone"] >= 1, 60.0, "pass completed after restart")
    return "SS1 -> STO, 0V1 exhausted, reset/restart and the interrupted pass completed"


def t_jam(b: Bench):
    b.power_up_auto()
    b.start()
    b.load_pallet()
    b.run_until(lambda: b.m["Track"]["S"] > 0.3, 30.0, "pallet in the cut")
    b.extra_power = 30e3
    b.run_until(lambda: b.state == 36, 2.0, "jam -> reverse")
    b.extra_power = 0.0
    c0 = b.tag["ID_EncCount"]
    b.run_until(lambda: b.state == 37, 6.0, "jam hold")
    rev = (c0 - b.tag["ID_EncCount"]) * b.P["Track"]["MetrePerCount"]
    assert rev >= b.P["FeedCtrl"]["JamReverse"] - 0.005, f"reversed {rev:.3f} m"
    b.press("I_Reset")
    b.run_until(lambda: b.m["Track"]["PassesDone"] >= 1, 60.0, "pass completed after the jam")
    return f"jam detected, feed reversed {rev*1000:.0f} mm, resumed with RESET"


def t_slip(b: Bench):
    b.power_up_auto()
    b.start()
    b.slip_b = 0.06
    b.run_until(lambda: b.state == 90, 2.0, "band slip -> fault stop")
    assert b.alarm["BandSlip"] and b.m["QuickStop"]
    b.slip_b = 0.0
    b.run_until(lambda: b.state == 91, 15.0, "stopped")
    return "slip 6 % -> OFF3 quick stop"


def t_tension_lost(b: Bench):
    b.power_up_auto()
    b.start()
    b.pressure_bar = 2.0          # below the window of the 34x1.1 blade
    b.run_until(lambda: b.state == 90, 1.5, "tension lost -> fault stop")
    assert b.alarm["TensionWindow"] and b.m["QuickStop"]
    b.pressure_bar = 3.55
    b.run_until(lambda: b.state == 91, 15.0, "stopped")
    b.press("I_Reset")
    assert b.state == 0
    return "tension below the window for 0.5 s -> quick stop, reset after correction"


def t_blade_change(b: Bench):
    b.tag["I_ModeBlade"] = True
    b.run_for(0.2)
    b.press("I_Reset")
    assert b.sif["Sts"]["SafetyOK"]
    t_req = b.t
    b.hmi_cmd("ReleaseTension")
    assert b.sif["Req"]["ReleaseTension"], "release requested"
    assert not b.sif["Sts"]["SafetyOK"], "release request = safe-stop request (STO)"
    assert not b.sif["Sts"]["ReleaseOn"], "no release before t_unlock"
    b.run_until(lambda: b.sif["Sts"]["ReleaseOn"], 40.0, "release after STO + t_unlock")
    t_rel = b.t
    assert b.tag["IW_1S2_Carriage"] < round(2.0 / 50 * 27648) and b.m["Tension"]["Released"]
    b.hmi_cmd("ApplyTension")
    assert not b.sif["Req"]["ReleaseTension"] and not b.sif["Sts"]["ReleaseOn"]
    b.press("I_Reset")
    assert b.sif["Sts"]["SafetyOK"], "re-acknowledged after the blade change"
    b.tag["I_ModeBlade"] = False
    b.tag["I_ModeAuto"] = True
    b.run_for(0.2)
    b.press("I_Reset")
    b.run_for(2.5)
    assert b.hmi["Sts"]["StartPermit"]
    return (f"release request -> STO, 1V3 released after {t_rel - t_req:.1f} s (SS1 {b.f.t_ss1:.1f} s + t_unlock "
            f"{b.f.t_unlock:.0f} s), re-tensioned, reset, start permit")


def t_height_fault(b: Bench):
    b.power_up_auto()
    b.start()
    b.load_pallet(0.8, 0.20)
    b.run_until(lambda: b.state == 35, 30.0, "height fault -> feed hold")
    assert b.alarm["PalletHeight"]
    b.press("I_Reset")
    b.press("I_Start")
    assert b.state == 30, "resume after reset + start"
    return "pallet 200 mm -> feed hold, reset + start resumes"


def t_gap_bridge(b: Bench):
    b.power_up_auto()
    b.start()
    b.load_pallet(0.8, 0.144, gaps=((0.30, 0.12),))
    b.load_pallet(0.8, 0.144)
    b.run_until(lambda: b.m["Track"]["PassesDone"] >= 2, 60.0, "2 passes")
    assert not b.alarm["PalletLength"] and abs(b.m["Track"]["LastLength"] - 0.8) < 0.02
    return f"120 mm internal gap bridged, 2 pallets tracked (last length {b.m['Track']['LastLength']:.3f} m)"


def t_feed_hold(b: Bench):
    b.power_up_auto()
    b.start()
    b.press("I_FeedHold")
    assert b.state == 35 and b.tag["QW_Feed_NSOLL"] == 0
    b.press("I_FeedHold")
    assert b.state == 30
    b.tag["I_Stop"] = False
    b.step(1)
    b.tag["I_Stop"] = True
    assert b.state == 50
    b.run_until(lambda: b.state == 0, 15.0, "stop")
    return "outfeed hold / resume, STOP button -> ramp stop"


def t_manual_jog(b: Bench):
    b.run_for(0.2)
    b.press("I_Reset")
    b.tag["I_JogFwd"] = True
    b.run_for(1.0)
    v = b.hmi["Sts"]["FeedSpeed"]
    b.tag["I_JogFwd"] = False
    b.run_for(0.2)
    assert abs(v - b.P["Feed"]["VJog"] * 60) < 0.05 and b.tag["QW_Feed_NSOLL"] == 0
    b.hmi_cmd("RollersDown")
    b.run_for(1.0)
    assert all(b.tag[f"Q_2V{k+2}_Y1"] for k in range(4))
    b.press("I_Start")
    assert b.state == 0, "no blade start in MANUAL"
    assert not any(b.tag[f"Q_5V{v}_Y{y}"] for v in (1, 2) for y in (1, 2)), "FD-01 inactive"
    return f"jog {v:.1f} m/min (hold to run), rollers down manually, no blade start, FD-01 inactive"


SCENARIOS = [t_auto_cycle, t_estop, t_jam, t_slip, t_tension_lost, t_blade_change, t_height_fault,
             t_gap_bridge, t_feed_hold, t_manual_jog]


def run_all() -> list[dict]:
    out = []
    for fn in SCENARIOS:
        b = Bench()
        try:
            msg, ok = fn(b), True
        except (AssertionError, scl_sim.SCLError) as e:
            msg, ok = f"{type(e).__name__}: {e}", False
        out.append(dict(test=fn.__name__[2:], ok=ok, result=msg, sim_time=round(b.t, 1)))
        print(f"{'PASS' if ok else 'FAIL'} {fn.__name__[2:]:14s} {b.t:6.1f} s  {msg}")
    return out


if __name__ == "__main__":
    res = run_all()
    sys.exit(0 if all(r["ok"] for r in res) else 1)
