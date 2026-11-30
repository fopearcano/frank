"""
FRANK - targeted consistency checks across the phases (redesign).

Run after the generators (run_all -> build_layout -> run_pneumatics -> run_plc -> run_bom ->
budget_import / architecture_study):  .venv/bin/python check_consistency.py
Each check prints PASS / FAIL / OPEN with its evidence; exit code 1 if any FAIL.
OPEN = known open point (recorded in CLAUDE.md section 4), not a pass.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "01_sizing_calculations"))

import frank_inputs as FI  # noqa: E402

R = []


def rec(name, status, evidence):
    R.append((name, status, evidence))


def _json(rel):
    p = ROOT / rel
    return json.loads(p.read_text()) if p.exists() else None


def lo_recalc(budget, arch):
    """Independent recalculation of the XLSX formulas with LibreOffice (if installed)."""
    import shutil
    import subprocess
    import tempfile
    import openpyxl
    soffice = shutil.which("soffice")
    if not soffice:
        rec("LibreOffice recalculation", "OPEN", "soffice not installed: formulas not independently recalculated")
        return
    with tempfile.TemporaryDirectory() as tmp:
        t = pathlib.Path(tmp)
        files = {"budget": ROOT / "05_bom_costing/input/FRANK_budget_riprogettazione.xlsx",
                 "arch": ROOT / "05_bom_costing/output/architecture_study.xlsx"}
        for k, f in files.items():
            shutil.copy(f, t / f"{k}.xlsx")
        subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx:Calc MS Excel 2007 XML",
                        "--outdir", str(t / "out"), str(t / "budget.xlsx"), str(t / "arch.xlsx")],
                       capture_output=True, timeout=300)
        b = openpyxl.load_workbook(t / "out/budget.xlsx", data_only=True)["Budget"]
        diffs = [c for c, v in (("C9", budget["recomputed"]["compliance_gross"]),
                                ("C10", budget["recomputed"]["purchase_capacity_net"]),
                                ("C44", budget["recomputed"]["previous_total_gross"]),
                                ("C45", budget["recomputed"]["previous_margin"]))
                 if abs(b[c].value - v) > 1e-6]
        rec("owner workbook recalculated by LibreOffice", "FAIL" if diffs else "PASS",
            f"differences {diffs}" if diffs else "C9, C10, C44, C45 equal to budget_import")
        if arch:
            ws = openpyxl.load_workbook(t / "out/arch.xlsx", data_only=True)["Summary"]
            hdr = [c.value for c in ws[1]]
            n = bad = 0
            for row in ws.iter_rows(min_row=2, values_only=True):
                lo = dict(zip(hdr, row))
                tt = arch["configs"][row[0]]["totals"]
                for k, py in (("Purchases net", tt["net"]), ("Total gross", tt["total_gross"])):
                    n += 1
                    bad += abs(lo[k] - py) > 0.01
            rec("architecture_study.xlsx recalculated by LibreOffice", "FAIL" if bad else "PASS",
                f"{n - bad}/{n} totals equal to the Python engine")


def main() -> int:
    sizing = _json("01_sizing_calculations/results/sizing_results.json")
    layout = _json("02_parametric_cad/output/layout_results.json")
    plc = _json("04_plc_automation/output/plc_results.json")
    budget = _json("05_bom_costing/output/budget_import.json")
    arch = _json("05_bom_costing/output/architecture_study.json")

    # 1 budget workbook integrity and recomputation
    wb = ROOT / "05_bom_costing/input/FRANK_budget_riprogettazione.xlsx"
    if budget is None or not wb.exists():
        rec("budget import", "FAIL", "budget_import.json or workbook missing")
    else:
        h = hashlib.sha256(wb.read_bytes()).hexdigest()
        rec("budget workbook hash", "PASS" if h == budget["provenance"]["sha256"] else "FAIL",
            f"{h[:12]} vs recorded {budget['provenance']['sha256'][:12]}")
        rec("budget formulas recomputed", "PASS" if budget["all_checks_ok"] else "FAIL",
            f"{sum(c['ok'] for c in budget['checks'])}/{len(budget['checks'])} checks")
        rec("budget offers", "OPEN" if budget["missing_offers"] else "PASS",
            f"{len(budget['missing_offers'])} rows without offer (MISSING, not zero)")

    # 2 stale downstream results
    if plc is None or "source_sha256" not in plc:
        rec("plc_results freshness", "FAIL", "missing or without source hashes")
    else:
        stale = [f for f, hh in plc["source_sha256"].items()
                 if hashlib.sha256((ROOT / f).read_bytes()).hexdigest() != hh]
        rec("plc_results freshness", "FAIL" if stale else "PASS", f"stale vs {stale}" if stale else "hashes match")
    tf = (layout or {}).get("trip_flap_check")
    rec("trip-flap swing check", "PASS" if tf and tf["status"] == "OK" else "FAIL",
        f"{tf}" if tf else "no trip_flap_check in layout_results.json")

    # 3 parameter consistency
    m_cad, m_siz = layout["mass_bed_moving"], FI.BED.bed_mass
    dev = abs(m_cad - m_siz) / m_siz
    rec("moving-bed mass sizing vs CAD", "PASS" if dev <= 0.02 else "OPEN",
        f"sizing {m_siz:.0f} kg, CAD {m_cad:.0f} kg ({dev*100:.1f} %), audit point 5")
    p_kw = sizing["cutting"]["motor"]["power"] / 1e3
    tag = f"{p_kw:g}".replace(".", "k")
    refs = {"02_parametric_cad/sa_frame_head.py": r"cutting_motor_(\w+?)_IEC",
            "05_bom_costing/cost_data.py": r"Cutting motor ([\d.]+) kW",
            "04_plc_automation/automation_spec.py": r'"([\d.]+) kW high-overload'}
    for f, rx in refs.items():
        m = re.search(rx, (ROOT / f).read_text())
        val = m.group(1) if m else None
        ok = val is not None and (val == tag or val == f"{p_kw:g}")
        rec(f"cutting motor in {f}", "PASS" if ok else "FAIL", f"found {val!r}, sizing {p_kw:g} kW")

    # 4 safety data present
    if plc:
        bad = [s["id"] for s in plc["safety"] if not s["ok"]]
        rec("safety functions verified (preliminary)", "FAIL" if bad or not plc["safety"] else "PASS",
            f"{len(plc['safety'])} SF, not OK: {bad}")
        rec("PLC verification type", "OPEN", "SCL executed in scl_sim only: not compiled in TIA, not tested on "
            "hardware (audit point 6)")

    # 5 economics
    if arch:
        cap = budget["inputs"]["cap_gross"]
        for name, c in arch["configs"].items():
            t = c["totals"]
            st = "FAIL" if t["total_gross"] > cap else ("OPEN" if t["missing"] else "PASS")
            rec(f"budget cap: {name}", st, f"total gross {t['total_gross']:,.0f} vs cap {cap:,.0f}; "
                f"documented net {t['documented_net']:,.0f} of {t['net']:,.0f}; missing {len(t['missing'])}")
    lo_recalc(budget, arch)
    ce = list((ROOT / "06_ce_documentation").glob("*.md"))
    rec("CE documentation", "OPEN" if len(ce) <= 1 else "PASS", f"{len(ce)} markdown files (audit point 7)")

    w = max(len(r[0]) for r in R)
    for name, st, ev in R:
        print(f"{st:5s} {name:{w}s}  {ev}")
    n = {s: sum(1 for r in R if r[1] == s) for s in ("PASS", "OPEN", "FAIL")}
    print(f"\n{n['PASS']} PASS, {n['OPEN']} OPEN, {n['FAIL']} FAIL")
    return 1 if n["FAIL"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
