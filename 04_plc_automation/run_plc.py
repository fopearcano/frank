"""
FRANK - Phase 4 driver: generated PLC sources, I/O list, control hardware, TIA tag table, safety
functions (SRS, PL verification, cause and effect), verification of the SCL program in the plant
models, report.

Usage (from the repository root):
  .venv/bin/python 04_plc_automation/run_plc.py            # full run incl. sequence tests (~1 min)
"""
from __future__ import annotations

import glob
import json
import math
import pathlib
import re
import sys

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import automation_spec as AS  # noqa: E402
import plc_gen  # noqa: E402
import safety  # noqa: E402
import scl_sim  # noqa: E402
import verify_feed  # noqa: E402
import verify_sequence  # noqa: E402

FI, RES = plc_gen.FI, plc_gen.RES
OUT = HERE / "output"
STATES = [(0, "STOPPED", "blade and feed stopped; MANUAL jog / tests, BLADE CHANGE release"),
          (10, "START WARNING", "horn, extraction start, airflow must be confirmed"),
          (20, "BLADE RUN-UP", "cutting drive ramps to the set blade speed"),
          (30, "RUN", "feed load control, tracking, hold-down, micro-mist, blow-off"),
          (35, "FEED HOLD", "feed stopped, blade running (outfeed button, pallet plausibility)"),
          (36, "JAM REVERSE", "feed reversed by the jam distance"),
          (37, "JAM HOLD", "operator clears the pallet, RESET resumes with the entry feed"),
          (40, "CYCLE STOP", "finish the pass in the blade, then stop"),
          (50, "BLADE STOP", "OFF1 ramp of the cutting drive"),
          (90, "FAULT STOP", "feed stopped, blade OFF1 (OFF3 for blade problems)"),
          (91, "FAULT", "RESET with the cause removed")]
BLOCKS = [("OB30_Control", "cyclic interrupt 10 ms: calls iMachine"),
          ("OB1_Main", "HMI alarm words (FC_AlarmPack)"),
          ("FB_Machine / iMachine", "modes, states, faults, outputs; multi-instances below"),
          ("FB_FeedLoadControl", "D-08 feed load control (verified against Phase 1)"),
          ("FB_PalletTracking", "height sensor + encoder tracking, pass at the blade, hold-down requests"),
          ("FB_HoldDown", "5/3 valves of the 4 rollers, UP-sensor supervision"),
          ("FB_BladeTension", "tension window per blade, release request (D-17)"),
          ("FB_WheelSpeed", "wheel speeds, band slip / band stopped"),
          ("FB_G120", "SINAMICS G120 telegram 352 (control / actual values)"),
          ("FB_FD01Flipper", "FD-01 provision, inactive unless installed"),
          ("DB_Params", "GENERATED parameters (plc_gen.py)"),
          ("DB_Alarms / FC_AlarmPack", "GENERATED alarm bits and HMI words"),
          ("DB_HMI", "HMI commands, settings, status"),
          ("DB_SafetyIf", "F-program status / standard requests"),
          ("UDT_Pallet", "tracked pallet")]
HMI = ["Overview: state, mode, blade speed, feed, motor load %, tension (actual / window), slip, pallets",
       "Blade table: blade type selection, tension to set on 1V2 (min / nominal / max), blade speed",
       "Manual: hold-down up/down, mist and blow-off tests, clear tracking",
       "Blade change: release / apply tension (enabled by the F-program), door unlock",
       "Alarms: active alarms and history (DB_Alarms words)", "Diagnostics: I/O, drives, F-status"]


def drive_params(rd: dict) -> list[list]:
    cut, feed, A = RES["cutting"], RES["feed"], FI.AUTOMATION
    n_nom = FI.HEAD.blade_speed_nom / (math.pi * FI.HEAD.wheel_diameter) * 60 * cut["belt_ratio"]
    n_max = FI.HEAD.blade_speed_max / (math.pi * FI.HEAD.wheel_diameter) * 60 * cut["belt_ratio"]
    p1082 = math.ceil(n_max / 10) * 10
    nf_max = FI.PROCESS.feed_max / (FI.FEED.sprocket_teeth * FI.FEED.chain_pitch) * 60 * feed["gear_ratio"]
    pf1082 = math.ceil(nf_max / 10) * 10
    p_brake = cut["braking_power_peak"] * FI.HEAD.blade_speed_max / FI.HEAD.blade_speed_nom
    return [
        ["-TA1 cutting", "Telegram", "352 (PROFINET) + PROFIsafe 30", ""],
        ["-TA1 cutting", "p2000 / p2002 / p2003 / p2004", f"{A.cut_ref_speed_rpm:.0f} rpm / {cut['motor']['current']:.0f} A / "
         f"{cut['motor']['torque']:.0f} Nm / {cut['motor']['power']/1e3:g} kW", "scaling 16#4000 (DB_Params.Cut)"],
        ["-TA1 cutting", "p1082 max speed", f"{p1082} rpm", f"22 m/s = {n_max:.0f} rpm, 18 m/s = {n_nom:.0f} rpm"],
        ["-TA1 cutting", "p1120 ramp-up (0 -> p1082)", f"{A.cut_ramp_up * p1082 / n_nom:.1f} s",
         f"{A.cut_ramp_up:g} s to the nominal speed (belt life)"],
        ["-TA1 cutting", "p1121 / p1135 ramp-down, OFF3", f"{cut['braking_time'] * p1082 / n_nom:.1f} s",
         f"{cut['braking_time']:g} s from 18 m/s, {rd['t_ramp_max']:.1f} s from 22 m/s"],
        ["-TA1 cutting", "Safety Integrated SS1 delay (p9652)", f"{rd['t_ss1']:.1f} s", "then STO"],
        ["-TA1 cutting", "Braking resistor peak power", f">= {p_brake/1e3:.1f} kW", "constant deceleration from 22 m/s"],
        ["-TA1 cutting", "p1215 motor holding brake", "brake via Brake Relay, closes at STO / OFF", ""],
        ["-TA2 feed", "Telegram", "352 (PROFINET) + PROFIsafe 30", "STO only"],
        ["-TA2 feed", "p2000", f"{A.feed_ref_speed_rpm:.0f} rpm", ""],
        ["-TA2 feed", "p1082 max speed", f"{pf1082} rpm", f"15 m/min = {nf_max:.0f} rpm"],
        ["-TA2 feed", "p1120 / p1121", f"{A.feed_ramp_time:.2f} s", "the PLC limits the feed acceleration"],
    ]


SOURCES = ("01_sizing_calculations/frank_inputs.py", "01_sizing_calculations/results/sizing_results.json")


def source_hashes() -> dict:
    """Hashes of the inputs the Phase 4 results depend on (stale-result detection downstream)."""
    import hashlib
    root = HERE.parent
    return {f: hashlib.sha256((root / f).read_bytes()).hexdigest() for f in SOURCES}


def scl_tag_check(sigs) -> dict:
    used = set()
    for f in glob.glob(str(HERE / "src" / "*.scl")):
        used |= set(re.findall(r'"((?:I|Q|IW|ID|QW)_[A-Za-z0-9_]+)"', pathlib.Path(f).read_text()))
    std = {s.tag for s in sigs if s.kind not in ("FDI", "FDQ", "PNF")}
    return dict(missing=sorted(used - std), unused=sorted(std - used))


def main() -> int:
    OUT.mkdir(exist_ok=True)
    P, alarm_rows = plc_gen.generate()
    sigs = AS.signals()
    alloc = AS.allocate(sigs)
    hw = AS.hardware(alloc)
    tags = AS.tag_table(sigs)
    chk = scl_tag_check(sigs)
    if chk["missing"]:
        raise RuntimeError(f"tags used in SCL but missing in the I/O list: {chk['missing']}")
    rd = safety.rundown()
    ver = safety.verify()

    # ---- I/O, hardware, tags, alarms
    io_df = pd.DataFrame([dict(Tag=s.tag, Type=s.kind, DataType=s.dtype, Address=getattr(s, "address", ""),
                               Module=getattr(s, "module", ""), Device=s.device, Description=s.description,
                               Location=AS.STATIONS[s.location], SafetyFunction=s.sf,
                               Spare="yes" if s.spare else "") for s in sigs])
    hw_df = pd.DataFrame(hw)
    io_df.to_csv(OUT / "io_list.csv", index=False)
    hw_df.to_csv(OUT / "plc_hardware.csv", index=False)
    pd.DataFrame(alarm_rows).to_csv(OUT / "alarm_list.csv", index=False)
    with pd.ExcelWriter(OUT / "plc_tags.xlsx", engine="openpyxl") as xw:
        pd.DataFrame(tags).to_excel(xw, sheet_name="PLC Tags", index=False)

    # ---- safety tables
    srs = pd.DataFrame([dict(ID=f["id"], Function=f["name"], Trigger=f["trigger"], Reaction=f["reaction"],
                             S=f["risk"][0], F=f["risk"][1], P=f["risk"][2], Risk=f["risk_note"],
                             PLr=next(v["plr"] for v in ver if v["id"] == f["id"]), Note=f.get("note", ""))
                        for f in safety.SAFETY_FUNCTIONS])
    vrows = []
    for v in ver:
        for s in v["subsystems"]:
            vrows.append(dict(ID=v["id"], Subsystem=s["key"], Note=FI.SAFETY_COMPONENTS[s["key"]]["note"],
                              Architecture=s["arch"], MTTFd_years=round(s["mttfd"]) if s["mttfd"] else "",
                              DC=s["dc"] if s["dc"] is not None else "", PFHd=f"{s['pfh']:.2e}"))
    ce = pd.DataFrame([[c] + e for c, e in safety.CAUSES], columns=["Cause"] + safety.EFFECTS)

    # ---- verification of the SCL program
    prog = scl_sim.Program(sorted(glob.glob(str(HERE / "src" / "*.scl"))))
    feed = verify_feed.run(prog)
    seq = verify_sequence.run_all()
    feed_df = pd.DataFrame(feed["rows"])

    with pd.ExcelWriter(OUT / "io_list.xlsx", engine="openpyxl") as xw:
        io_df.to_excel(xw, sheet_name="IO", index=False)
        hw_df.to_excel(xw, sheet_name="Hardware", index=False)
        pd.DataFrame(alloc["modules"]).to_excel(xw, sheet_name="Modules", index=False)
        pd.DataFrame(alarm_rows).to_excel(xw, sheet_name="Alarms", index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(
                    max(10, max(len(str(c.value or "")) for c in col) + 2), 80)
    with pd.ExcelWriter(OUT / "safety_functions.xlsx", engine="openpyxl") as xw:
        srs.to_excel(xw, sheet_name="SRS", index=False)
        pd.DataFrame([dict(ID=v["id"], Function=v["name"], PLr=v["plr"], PFHd=f"{v['pfh']:.2e}", PL=v["pl"],
                           Result="OK" if v["ok"] else "NOT OK") for v in ver]).to_excel(
            xw, sheet_name="PL verification", index=False)
        pd.DataFrame(vrows).to_excel(xw, sheet_name="Subsystems", index=False)
        ce.to_excel(xw, sheet_name="Cause and effect", index=False)
        pd.DataFrame(safety.FPROGRAM, columns=["Network", "Content"]).to_excel(xw, sheet_name="F-program",
                                                                               index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(
                    max(10, max(len(str(c.value or "")) for c in col) + 2), 70)

    # ---- results json
    summary = dict(
        source_sha256=source_hashes(),
        io_used=alloc["used"], io_capacity=alloc["capacity"],
        modules=[m["name"] for m in alloc["modules"]], rundown=rd,
        safety=[dict(id=v["id"], plr=v["plr"], pl=v["pl"], pfh=v["pfh"], ok=v["ok"]) for v in ver],
        feed_capacity={f"{k[1]}@x{k[0]:g}": dict(ref=round(v["pph_ref"], 1), plc=round(v["pph_plc"], 1))
                       for k, v in feed["cases"].items()},
        feed_all_ok_nominal=all(r["ok_plc"] for r in feed["rows"] if r["k"] == 1.0),
        sequence_tests=dict(passed=sum(r["ok"] for r in seq), total=len(seq)),
        tags_unused=chk["unused"], n_alarms=len(alarm_rows), n_params=sum(len(v) for v in P.values()))
    (OUT / "plc_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # ---- report
    (OUT / "plc_report.md").write_text(report(alloc, hw, rd, ver, srs, vrows, ce, feed, feed_df, seq, chk,
                                              alarm_rows, sigs), encoding="utf-8")
    ok = summary["feed_all_ok_nominal"] and summary["sequence_tests"]["passed"] == len(seq) and all(
        v["ok"] for v in ver)
    print(f"I/O used {alloc['used']} of {alloc['capacity']}; modules: {len(alloc['modules'])}")
    print(f"safety: " + ", ".join(f"{v['id']} PLr {v['plr']} -> PL {v['pl']} ({v['pfh']:.1e})" for v in ver))
    print(f"guard-lock delay {rd['t_unlock']:.0f} s; feed control nominal all ok: {summary['feed_all_ok_nominal']}; "
          f"sequence tests {summary['sequence_tests']['passed']}/{len(seq)}")
    print("outputs in", OUT.relative_to(HERE.parent))
    return 0 if ok else 1


def _t(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return out


def report(alloc, hw, rd, ver, srs, vrows, ce, feed, feed_df, seq, chk, alarm_rows, sigs) -> str:
    A, lc = FI.AUTOMATION, RES["cutting"]["load_control"]
    L = ["# FRANK - Phase 4 PLC Automation and Safety Report", "",
         "Generated by `04_plc_automation/run_plc.py`. PLC sources: `src/*.scl` (TIA Portal external "
         "sources, S7-1200 F). Outputs: `output/io_list.xlsx|csv`, `plc_hardware.csv`, `plc_tags.xlsx` "
         "(TIA tag-table import), `alarm_list.csv`, `safety_functions.xlsx`, `plc_results.json`.", "",
         "## 1. Control architecture (D-19)", ""]
    L += _t(["Tag", "Item", "Specification", "Qty"], [[h["tag"], h["item"], h["spec"], h["qty"]] for h in hw])
    L += ["", "PROFINET line: CPU -> switch -> HMI, -TA1, -TA2, valve terminal 0Z4. Safety: PROFIsafe "
          "(telegram 30) to both drives, F-DI / F-DQ modules on the CPU. Standard I/O on the CPU and two "
          "DI modules; the 14 valve coils of 0Z4 on PROFINET. Mode key selector MANUAL / AUTO / BLADE "
          "CHANGE at the infeed station.", "",
          "## 2. Program structure", ""]
    L += _t(["Block", "Purpose"], BLOCKS)
    L += ["", "Every parameter of the program is in the generated `DB_Params` (from `frank_inputs.py`, "
          "`sizing_results.json`, `layout_params.py`): nothing is typed by hand in the SCL sources.", "",
          "### Machine states", ""]
    L += _t(["State", "Name", "Content"], STATES)
    L += ["", "Faults stop the machine (state 90) with OFF1, or OFF3 for band slip, tension window and "
          "carriage range. Pallet plausibility faults (height, length, tracking) only hold the feed "
          "(state 35). Start permit: safety OK and acknowledged, no fault, tension in the window of the "
          "selected blade for 2 s, STOP not pressed, drives without fault, mode AUTO.", "",
          "## 3. Feed load control (D-08) - verification of the SCL code", "",
          f"`FB_FeedLoadControl.scl` executed by `scl_sim` (REAL = float32) every {A.plc_cycle*1e3:.0f} ms "
          f"inside the Phase 1 plant model (flywheels, VFD speed loop, design nail profiles), with "
          f"{A.power_delay*1e3:.0f} ms delay of the drive power / speed values and the feed-VFD ramp "
          f"({A.feed_ramp_time:g} s). Reference: Phase 1 continuous controller (`simulate_pass`). Two "
          "pallets at pusher pitch per pass, so the cycle includes the gap transport and the approach "
          "deceleration (Phase 1 assumed the gap at maximum feed).", ""]
    rows = [[f"x{r['k']:g}", r["case"], f"{r['t_win_ref']:.2f} / {r['t_win_plc']:.2f}", f"{r['t_cycle_plc']:.2f}",
             f"{r['dip_ref']*100:.1f} / {r['dip_plc']*100:.1f}", f"{r['util_ref']*100:.0f} / {r['util_plc']*100:.0f}",
             f"{'ok' if r['ok_ref'] else '-'} / {'ok' if r['ok_plc'] else '-'}", "yes" if r["jam"] else "no"]
            for r in feed["rows"]]
    L += _t(["k_cut", "Pass", "Cut window ref / PLC [s]", "PLC cycle [s]", "Speed dip ref / PLC [%]",
             "Traction ref / PLC [%]", "C3 ref / PLC", "Jam"], rows)
    L += [""]
    L += _t(["DLC", "Capacity Phase 1 [pallets/h]", "Capacity PLC program [pallets/h]",
             f"Required"], [[f"{k[1]} x{k[0]:g}", f"{v['pph_ref']:.0f}", f"{v['pph_plc']:.0f}",
                            f"{FI.TARGET_PPH * FI.CAPACITY_MARGIN:.1f}" if k[0] == 1.0 else f"{FI.TARGET_PPH:.0f}"]
                           for k, v in feed["cases"].items()])
    min_ratio = min(1 - r["dip_plc"] for r in feed["rows"])
    L += ["", "- The PLC program reproduces the Phase 1 controller: same speed dips and traction, cut windows "
          "within 2 %. The capacity is 3-5 % lower because the real gap transport is acceleration-limited; "
          "every DLC still exceeds the required capacity.",
          f"- With cutting energy x{FI.ROBUST_K_SCALE} the lowest blade speed is {min_ratio*100:.1f} % of the "
          f"set value, close to the stall threshold ({lc['jam_speed']*100:.0f} %): if the instrumented cutting "
          "test confirms the higher energies, lower `jam_speed` to 0.80.",
          "- Idle power is tared automatically in the gaps (blade speed changes on the HMI).", "",
          "## 4. Sequence tests (complete standard program)", "",
          "`verify_sequence.py` runs OB30 + OB1 (all FBs) against plant models and the behavioural model of "
          "the F-program.", ""]
    L += _t(["Test", "Result", "Simulated time [s]", "Detail"],
            [[r["test"], "PASS" if r["ok"] else "FAIL", r["sim_time"], r["result"]] for r in seq])
    L += ["", "## 5. I/O summary", ""]
    L += _t(["Class", "Used", "Capacity", "Spare"],
            [[k, alloc["used"][k], alloc["capacity"][k], alloc["capacity"][k] - alloc["used"][k]]
             for k in alloc["used"]])
    L += ["", "Plus 3 fast counters (encoder, 2 wheel sensors), 2 drives on PROFINET (telegram 352 + "
          "PROFIsafe 30) and 14 coils on the valve terminal. FD-01 reserve: 8 DI, 4 valve coils, 1 "
          "two-channel safety input. Full list: `output/io_list.xlsx`. Addresses follow the S7-1200 "
          "default slot addressing and must be checked in the TIA device view."]
    if chk["unused"]:
        L += [f"Tags not used by the program (spares / F-program / hardware only): {', '.join(chk['unused'])}."]
    L += ["", "## 6. Safety functions (input for the risk assessment, Phase 6)", ""]
    L += _t(["ID", "Function", "Trigger", "Reaction", "S/F/P", "PL_r"],
            [[r.ID, r.Function, r.Trigger, r.Reaction, f"{r.S}/{r.F}/{r.P}", r.PLr] for r in srs.itertuples()])
    L += ["", "### PL verification (preliminary)", "",
          f"Operating profile {FI.SAFETY.days_per_year} days x {FI.SAFETY.hours_per_day:g} h, mission time "
          f"{FI.SAFETY.mission_time_years:g} years, CCF beta {FI.SAFETY.beta_ccf}, MTTFd per channel capped at "
          f"{FI.SAFETY.mttfd_cap_years:g} years. 1oo2 subsystems: PFHd = (1-b)^2 l^2 [DC T2 + (1-DC) T1] + b l "
          "(IEC 62061). Component data are typical values (EN ISO 13849-1 Annex C, manufacturer data to "
          "confirm in SISTEMA).", ""]
    L += _t(["ID", "PL_r", "PFHd [1/h]", "PL achieved", "Result", "Limited by"],
            [[v["id"], v["plr"], f"{v['pfh']:.2e}", v["pl"], "OK" if v["ok"] else "NOT OK",
              "drive Safety Integrated PL d" if any(s["pl_cap"] for s in v["subsystems"]) else ""] for v in ver])
    L += ["", "### Cause and effect", ""]
    L += _t(list(ce.columns), ce.values.tolist())
    L += ["", "### Guard locking and run-down (SF-03, SF-06)", "",
          f"- SS1 ramp from 22 m/s: {rd['t_ramp_max']:.1f} s (8 s from 18 m/s), STO after {rd['t_ss1']:.1f} s "
          "(SS1 delay).",
          f"- Single fault 'drive does not brake': the motor brake stops the blade from 22 m/s in "
          f"{rd['t_brake']:.1f} s after STO -> worst case {rd['t_worst']:.1f} s.",
          f"- Guard-lock / tension-release delay = {FI.SAFETY.guard_lock_margin} x worst case = "
          f"**{rd['t_unlock']:.0f} s** after STO, plus wheel standstill (standard, additional).",
          f"- Trip flap (SF-04): conveyor stopping distance ~{rd['flap_stop_distance']*1e3:.0f} mm "
          f"(response {rd['flap_response']*1e3:.0f} ms at 15 m/min + friction stop) -> the flap must allow "
          f">= {rd['flap_overtravel_min']*1e3:.0f} mm of travel after switching.", "",
          "### F-program (F-FBD, TIA Portal Safety)", ""]
    L += _t(["Network", "Content"], safety.FPROGRAM)
    L += ["", "## 7. Drive parameters", ""]
    L += _t(["Drive", "Parameter", "Value", "Note"], drive_params(rd))
    L += ["", "## 8. HMI (KTP700 class)", ""] + [f"- {h}" for h in HMI]
    L += [f"- {len(alarm_rows)} alarms (`output/alarm_list.csv`): HMI discrete alarms on `DB_Alarms.W[0..]`."]
    L += ["", "## 9. Import into TIA Portal", "",
          "1. Device configuration: CPU 1215FC and the modules of section 1 in the slots listed; G120 "
          "(GSD/HSP) with telegram 352 + 30; valve terminal 0Z4 with its GSDML; HMI.",
          "2. PLC tags: import `output/plc_tags.xlsx` (sheet 'PLC Tags') into a tag table; check the "
          "addresses against the device view.",
          "3. External sources: add all `src/*.scl` files, 'Generate blocks from source' (UDT and DBs first).",
          "4. OB30 cycle time = 10 ms; build the F-program in F-FBD following section 6.",
          "5. The SCL was executed in `scl_sim` (a test interpreter, not a compiler): compile in TIA and "
          "fix any dialect message before commissioning.", "",
          "## 10. Design decisions and open points", "",
          "- **D-19** Control: S7-1200 F (CPU 1215FC), PROFINET / PROFIsafe, 2 x SINAMICS G120 CU240E-2 PN-F, "
          "valve terminal on PROFINET, HMI 7\".",
          f"- **D-20** Guarding: wheel-housing doors with guard locking (power to unlock), release "
          f"{rd['t_unlock']:.0f} s after STO; **new trip flap at the infeed lintel** (SF-04, to add in CAD); "
          "tension release 1V3 on an F-DQ (SF-06).",
          "- **D-21** Pallet detection and hold-down: laser height sensor at the infeed (presence with gap "
          "bridging + height), encoder tracking; rollers lowered / raised from the tracking (replaces the "
          "'pre-positioning' wording of D-10, the cylinders have no intermediate position).",
          "- Open: SISTEMA verification with manufacturer data; F-program coding in TIA; drive telegram "
          "layout to confirm with the firmware; trip flap and sensor brackets in CAD (encoder, wheel "
          "targets, height sensor); jam threshold after the cutting test."]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
