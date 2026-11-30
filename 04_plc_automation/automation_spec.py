"""
FRANK - Phase 4: control hardware, I/O list and PLC tag table (single source for the automation).

Signals are defined once here; the allocator assigns them to the CPU / signal modules / F-modules /
PROFINET devices and the outputs (I/O list, hardware list, TIA Portal tag table) are generated.
Device tags: pneumatic devices keep their ISO 1219-2 tags from Phase 3 (0S1, 1S1, 2V2...);
electrical devices use IEC 81346-2 class letters (-SF push buttons, -BG position / presence
sensors, -BF flow, -PF indication, -TA drives, -MA motors, -KF controller).
"""
from __future__ import annotations

import math
import pathlib
import sys
from dataclasses import dataclass

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "01_sizing_calculations"))
sys.path.insert(0, str(ROOT / "03_pneumatics"))

import frank_inputs as FI  # noqa: E402


@dataclass
class Sig:
    tag: str            # PLC tag (standard) or F-I/O tag
    kind: str           # DI, DQ, AI, HSC, FDI (2 channels), FDQ, PNI, PNO
    dtype: str          # Bool, Int, Word, DInt
    device: str
    description: str
    location: str
    sf: str = ""        # safety function(s)
    spare: bool = False


STATIONS = {"IN": "infeed operator station", "OUT": "outfeed operator station", "CAB": "cabinet door",
            "RET": "frame-return table", "M": "machine", "PN": "PROFINET device"}


def signals() -> list[Sig]:
    S = []
    add = lambda *a, **k: S.append(Sig(*a, **k))  # noqa: E731
    # ---- safety inputs (2-channel, F-DI)
    for i, loc in enumerate(("IN", "OUT", "CAB", "RET"), 1):
        add(f"F_EStop{i}", "FDI", "Bool", f"-SF{i}", f"Emergency stop {STATIONS[loc]} (2 NC)", loc, "SF-01")
    add("F_Door1", "FDI", "Bool", "-BG1", "Wheel-housing door drive side: closed and locked (guard locking, "
        "2 OSSD)", "M", "SF-02")
    add("F_Door2", "FDI", "Bool", "-BG2", "Wheel-housing door idler side: closed and locked (2 OSSD)", "M", "SF-02")
    add("F_TripFlap", "FDI", "Bool", "-BG3", "Infeed trip flap (2 safety hinge switches, positive opening)", "M", "SF-04")
    add("F_1S3", "FDI", "Bool", "1S3", "Tension carriage over-travel / blade break (2 NC)", "M", "SF-05")
    add("F_5S9", "FDI", "Bool", "5S9", "FD-01 flipping-zone protective device (spare)", "M", "FD-01", spare=True)
    # ---- safety outputs (F-DQ, PM switching)
    add("F_0V1_Y1", "FDQ", "Bool", "0V1", "Safety exhaust valve coil 1", "M", "SF-01..05")
    add("F_0V1_Y2", "FDQ", "Bool", "0V1", "Safety exhaust valve coil 2", "M", "SF-01..05")
    add("F_Lock1", "FDQ", "Bool", "-BG1", "Guard-locking solenoid door 1 (power to unlock)", "M", "SF-03")
    add("F_Lock2", "FDQ", "Bool", "-BG2", "Guard-locking solenoid door 2 (power to unlock)", "M", "SF-03")
    add("F_1V3_Y1", "FDQ", "Bool", "1V3", "Blade tension RELEASE (only cutting drive in STO + run-down time)",
        "M", "SF-06")
    # ---- fast counters (CPU on-board HSC)
    add("ID_EncCount", "HSC", "DInt", "-BG10", "Conveyor encoder A/B x4 (idler sprocket shaft), HSC1", "M")
    add("ID_WheelA", "HSC", "DInt", "-BG12", "Drive-wheel speed sensor (hub disc), HSC2", "M")
    add("ID_WheelB", "HSC", "DInt", "-BG13", "Idler-wheel speed sensor (hub disc), HSC3", "M")
    # ---- standard digital inputs
    for tag, dev, desc, loc in (
            ("I_Start", "-SF10", "START (illuminated)", "IN"),
            ("I_Stop", "-SF11", "STOP (NC, TRUE = not pressed)", "IN"),
            ("I_Reset", "-SF12", "RESET / acknowledge (illuminated)", "IN"),
            ("I_ModeAuto", "-SF13", "Mode key selector: AUTO", "IN"),
            ("I_ModeBlade", "-SF13", "Mode key selector: BLADE CHANGE (neither = MANUAL)", "IN"),
            ("I_JogFwd", "-SF14", "Feed jog forward (hold to run, MANUAL)", "IN"),
            ("I_JogRev", "-SF15", "Feed jog reverse (hold to run, MANUAL)", "IN"),
            ("I_FeedHold", "-SF16", "Feed hold / resume", "OUT"),
            ("I_UnlockReq", "-SF17", "Door unlock request", "M"),
            ("I_0S1_AirOK", "0S1", "Supply pressure OK", "M"),
            ("I_0V1_Mon", "0V1", "Safety exhaust valve switched (circuits 2-5 pressurised)", "M"),
            ("I_2S1_Up", "2S1", "Hold-down roller 1 UP", "M"),
            ("I_2S2_Up", "2S2", "Hold-down roller 2 UP", "M"),
            ("I_2S3_Up", "2S3", "Hold-down roller 3 UP", "M"),
            ("I_2S4_Up", "2S4", "Hold-down roller 4 UP", "M"),
            ("I_Airflow", "-BF1", "Extraction airflow OK (differential pressure switch, outlet duct)", "M"),
            ("I_3Z1_OilLow", "3Z1", "MQL oil level low", "M"),
            ("I_DrawerIn", "-BG5", "Nail drawer in place", "M")):
        add(tag, "DI", "Bool", dev, desc, loc)
    for k in range(1, 9):
        add(f"I_5S{k}", "DI", "Bool", f"5S{k}", "FD-01 spare input" + (" (frame on page A)" if k == 1 else ""),
            "M", spare=True)
    # ---- analogue inputs (4-20 mA)
    add("IW_1S1_Pressure", "AI", "Int", "1S1", "Blade tension pressure 0-10 bar", "M")
    add("IW_1S2_Carriage", "AI", "Int", "1S2", "Tension carriage position 0-50 mm", "M")
    add("IW_Height", "AI", "Int", "-BG11", "Infeed laser height sensor 0-250 mm (pallet detection + height)", "M")
    # ---- standard digital outputs
    for tag, dev, desc in (
            ("Q_LampRed", "-PF1", "Stack light red"),
            ("Q_LampAmber", "-PF1", "Stack light amber"),
            ("Q_LampGreen", "-PF1", "Stack light green"),
            ("Q_Horn", "-PF1", "Start-up warning buzzer"),
            ("Q_LampStart", "-SF10", "START lamp"),
            ("Q_LampReset", "-SF12", "RESET lamp"),
            ("Q_ExtractionOn", "-KF2", "Extraction unit run request (interface relay)")):
        add(tag, "DQ", "Bool", dev, desc, "CAB" if dev == "-KF2" else "IN")
    # ---- PROFINET: drives (SIEMENS telegram 352 + PROFIsafe telegram 30)
    for drv, dev, name in (("Cut", "-TA1", "cutting"), ("Feed", "-TA2", "feed")):
        for w, dt, d in (("ZSW1", "Word", "status word 1"), ("NIST", "Int", "actual speed (smoothed)"),
                         ("IAIST", "Int", "actual current (smoothed)"), ("MIST", "Int", "actual torque (smoothed)"),
                         ("PIST", "Int", "actual active power (smoothed)"), ("MELD", "Word", "fault / warning word")):
            add(f"IW_{drv}_{w}", "PNI", dt, dev, f"{name.capitalize()} drive {d}", "PN")
        for w, dt, d in (("STW1", "Word", "control word 1"), ("NSOLL", "Int", "speed setpoint")):
            add(f"QW_{drv}_{w}", "PNO", dt, dev, f"{name.capitalize()} drive {d}", "PN")
        add(f"F_{drv}_STO", "PNF", "Bool", dev, f"{name.capitalize()} drive STO / SS1 (PROFIsafe telegram 30)",
            "PN", "SF-01..05")
    # ---- PROFINET: valve terminal 0Z4 coils
    for k in range(4):
        add(f"Q_2V{k+2}_Y1", "PNO", "Bool", f"2V{k+2}", f"Hold-down roller {k+1} DOWN", "PN")
        add(f"Q_2V{k+2}_Y2", "PNO", "Bool", f"2V{k+2}", f"Hold-down roller {k+1} UP", "PN")
    add("Q_3V1_Y1", "PNO", "Bool", "3V1", "Micro-mist ON", "PN")
    add("Q_4V2_Y1", "PNO", "Bool", "4V2", "Blow-off", "PN")
    for v in (1, 2):
        for y in (1, 2):
            add(f"Q_5V{v}_Y{y}", "PNO", "Bool", f"5V{v}", "FD-01 spare valve coil", "PN", spare=True)
    return S


# ============================================================================ hardware allocation
CPU = dict(name="CPU 1215FC DC/DC/DC", di=14, dq=10, ai=2)
HSC_PINS = {"ID_EncCount": ("%I0.0/%I0.1", "%ID1000"), "ID_WheelA": ("%I0.2", "%ID1004"),
            "ID_WheelB": ("%I0.4", "%ID1008")}
CPU_DI_FREE = ["%I0.3", "%I0.5", "%I0.6", "%I0.7"] + [f"%I1.{b}" for b in range(6)]
MODULES = {"DI": ("SM 1221 DI 16 x 24 V DC", 16), "AI": ("SM 1231 AI 4 x 13 bit (4-20 mA)", 4),
           "FDI": ("SM 1226 F-DI 16 x 24 V DC (8 two-channel sensors)", 8),
           "FDQ": ("SM 1226 F-DQ 4 x 24 V DC (PM switching)", 4)}
SPARE_MIN = 0.15          # at least 15 % spare channels per signal class


def allocate(sigs: list[Sig]) -> dict:
    """Assign addresses; returns modules list and fills sig.address / sig.module."""
    mods, slot = [], 2
    count = {k: sum(1 for s in sigs if s.kind == k) for k in ("DI", "DQ", "AI", "FDI", "FDQ")}

    def n_mod(kind, onboard=0):
        need = math.ceil(count[kind] * (1 + SPARE_MIN))
        return max(0, math.ceil((need - onboard) / MODULES[kind][1]))

    plan = [("DI", n_mod("DI", len(CPU_DI_FREE))), ("AI", n_mod("AI")), ("FDI", n_mod("FDI")),
            ("FDQ", n_mod("FDQ"))]
    if math.ceil(count["DQ"] * (1 + SPARE_MIN)) > CPU["dq"]:
        raise RuntimeError("DQ module needed: extend allocate()")
    addr = {}
    for kind, n in plan:
        for _ in range(n):
            base = 8 + (slot - 2) * 4
            mods.append(dict(slot=slot, kind=kind, name=MODULES[kind][0], channels=MODULES[kind][1],
                             base=base if kind != "AI" else 96 + (slot - 2) * 16))
            slot += 1
    if slot - 2 > 8:
        raise RuntimeError("more than 8 signal modules on the CPU")
    di_addr = list(CPU_DI_FREE) + [f"%I{m['base'] + c // 8}.{c % 8}" for m in mods if m["kind"] == "DI"
                                   for c in range(16)]
    di_mod = ["CPU on-board"] * len(CPU_DI_FREE) + [f"slot {m['slot']} {m['name']}" for m in mods
                                                    if m["kind"] == "DI" for c in range(16)]
    dq_addr = [f"%Q0.{b}" for b in range(8)] + ["%Q1.0", "%Q1.1"]
    ai_addr = [(f"%IW{m['base'] + 2 * c}", f"slot {m['slot']} {m['name']} ch{c}") for m in mods
               if m["kind"] == "AI" for c in range(4)]
    fdi = [(m, p) for m in mods if m["kind"] == "FDI" for p in range(8)]
    fdq = [(m, c) for m in mods if m["kind"] == "FDQ" for c in range(4)]
    it = {k: 0 for k in ("DI", "DQ", "AI", "FDI", "FDQ")}
    pn = {"Cut": 256, "Feed": 268}
    for s in sigs:
        if s.kind == "HSC":
            s.module, s.address = f"CPU on-board HSC, inputs {HSC_PINS[s.tag][0]}", HSC_PINS[s.tag][1]
        elif s.kind == "DI":
            i = it["DI"]
            s.module, s.address = di_mod[i], di_addr[i]
        elif s.kind == "DQ":
            i = it["DQ"]
            s.module, s.address = "CPU on-board", dq_addr[i]
        elif s.kind == "AI":
            i = it["AI"]
            s.address, s.module = ai_addr[i]
        elif s.kind == "FDI":
            m, p = fdi[it["FDI"]]
            s.module = f"slot {m['slot']} {m['name']} ch{p}+ch{p + 8} (1oo2)"
            s.address = f"%I{m['base'] + p // 8}.{p % 8}"
        elif s.kind == "FDQ":
            m, c = fdq[it["FDQ"]]
            s.module, s.address = f"slot {m['slot']} {m['name']} ch{c}", f"%Q{m['base']}.{c}"
        elif s.kind in ("PNI", "PNO", "PNF"):
            drv = s.tag.split("_")[1] if s.tag.split("_")[1] in pn else None
            if drv and s.kind != "PNF":
                words = ["ZSW1", "NIST", "IAIST", "MIST", "PIST", "MELD"] if s.kind == "PNI" else ["STW1", "NSOLL"]
                w = words.index(s.tag.split("_")[2])
                s.address = f"%{'I' if s.kind == 'PNI' else 'Q'}W{pn[drv] + 2 * w}"
                s.module = f"{s.device} G120 CU240E-2 PN-F, telegram 352"
            elif s.kind == "PNF":
                s.address, s.module = "PROFIsafe", f"{s.device} G120 CU240E-2 PN-F, telegram 30"
            else:
                k = [x.tag for x in sigs if x.kind == "PNO" and x.tag.startswith("Q_")].index(s.tag)
                s.address, s.module = f"%Q{300 + k // 8}.{k % 8}", "0Z4 valve terminal (PROFINET bus node)"
            continue
        else:
            continue
        if s.kind in it:
            it[s.kind] += 1
    cap = {"DI": len(di_addr), "DQ": CPU["dq"], "AI": len(ai_addr), "FDI": len(fdi), "FDQ": len(fdq)}
    used = {k: count[k] for k in cap}
    return dict(modules=mods, capacity=cap, used=used)


def hardware(alloc: dict) -> list[dict]:
    """Control hardware list (input for the Phase 5 BOM)."""
    A = FI.AUTOMATION
    cut, feed = FI.CUTTING_MOTORS, FI.FEED_MOTORS
    rows = [dict(tag="-KF1", item="Siemens S7-1200 F-CPU", spec=CPU["name"] + " (14 DI, 10 DQ, 2 AI, "
                 "6 HSC, 2 PROFINET ports, Safety Advanced)", qty=1)]
    for m in alloc["modules"]:
        rows.append(dict(tag="-KF1", item=m["name"], spec=f"slot {m['slot']}", qty=1))
    rows += [
        dict(tag="-PF2", item="HMI panel 7\" PROFINET (KTP700 Basic PN class)", spec="alarms, blade table, "
             "settings", qty=1),
        dict(tag="-KF3", item="PROFINET switch, unmanaged 4-port (CSM 1277 class)", spec="", qty=1),
        dict(tag="-TA1", item="SINAMICS G120: CU240E-2 PN-F + PM240-2",
             spec="18.5 kW high-overload rating, integrated brake chopper + braking resistor, Safety "
                  "Integrated STO/SS1 via PROFIsafe", qty=1),
        dict(tag="-TA2", item="SINAMICS G120: CU240E-2 PN-F + PM240-2",
             spec="1.5 kW, STO via PROFIsafe", qty=1),
        dict(tag="-BG10", item="Incremental encoder HTL 24 V", spec=f"{A.encoder_ppr} ppr A/B, on the idler "
             "sprocket shaft", qty=1),
        dict(tag="-BG11", item="Laser distance sensor 4-20 mA", spec="0-250 mm above the conveyor, "
             "response <= 5 ms", qty=1),
        dict(tag="-BG12/-BG13", item="Inductive sensor PNP M18 + target disc",
             spec=f"{A.wheel_ppr} targets per revolution, >= 1 kHz", qty=2),
        dict(tag="-BG1/-BG2", item="Interlock with guard locking (power to unlock), 2 OSSD",
             spec="EN ISO 14119 type 2/4, PL d, with escape release", qty=2),
        dict(tag="-BG3", item="Safety hinge switch, positive opening (trip flap TF-01)",
             spec="flap hangs on the 2 hinge switches, switching angle <= 5 deg (CAD TF-01 / TG-06)", qty=2),
        dict(tag="-BG5", item="Position switch, nail drawer", spec="", qty=1),
        dict(tag="-BF1", item="Differential pressure switch, extraction duct", spec="airflow OK", qty=1),
        dict(tag="-SF1..-SF4", item="Emergency stop, 2 NC, positive opening", spec="EN ISO 13850", qty=4),
        dict(tag="-SF10..-SF17", item="Push buttons / key selector / illuminated buttons", spec="infeed, "
             "outfeed stations", qty=8),
        dict(tag="-PF1", item="Stack light red / amber / green + buzzer", spec="", qty=1),
        dict(tag="-KF2", item="Interface relay, extraction unit", spec="", qty=1),
        dict(tag="-GF1", item="24 V DC power supply 10 A (SITOP class)", spec="", qty=1),
    ]
    return rows


def tag_table(sigs: list[Sig]) -> list[dict]:
    """TIA Portal 'PLC tags' import sheet (standard tags; F-I/O tags are created by the F-modules)."""
    rows = []
    for s in sigs:
        if not getattr(s, "address", "").startswith("%"):
            continue
        rows.append({"Name": s.tag, "Path": "FRANK_IO", "Data Type": s.dtype, "Logical Address": s.address,
                     "Comment": f"{s.device} {s.description}", "Hmi Visible": "True",
                     "Hmi Accessible": "True", "Hmi Writeable": "False", "Typeobject ID": "", "Version ID": ""})
    return rows


def sim_tags(sigs: list[Sig]) -> dict:
    """Standard tags with their initial values, for the SCL test benches."""
    out = {}
    for s in sigs:
        if s.kind in ("FDI", "FDQ", "PNF"):
            continue
        out[s.tag] = False if s.dtype == "Bool" else 0
    return out
