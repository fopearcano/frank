"""
FRANK - Phase 3 driver: pneumatic sizing, ISO 1219 schematic, BOM, I/O list and report.

Usage (from the repository root):
  .venv/bin/python 03_pneumatics/run_pneumatics.py
Outputs in 03_pneumatics/output/. The PNG preview needs Node.js + playwright (skipped otherwise).
"""
from __future__ import annotations

import csv
import json
import pathlib
import shutil
import subprocess

import pandas as pd

import pneumatic_circuit as PCIRC
import schematic

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "output"

CIRCUITS = {0: "0 Supply / safety exhaust", 1: "1 Blade tensioner", 2: "2 Hold-down rollers",
            3: "3 Micro-mist", 4: "4 Blow-off", 5: "5 FD-01 provision (future)"}

def main() -> int:
    OUT.mkdir(exist_ok=True)
    sz = PCIRC.sizing()
    comps = sorted(PCIRC.components(sz), key=PCIRC.sort_key)
    io = PCIRC.io_points(comps)

    # ---- schematic
    svg, dxf = OUT / "pneumatic_schematic.svg", OUT / "pneumatic_schematic.dxf"
    schematic.draw(sz, comps, svg, dxf)
    png = OUT / "pneumatic_schematic.png"
    node = shutil.which("node")
    if node:
        r = subprocess.run([node, str(HERE / "tools" / "svg_to_png.js"), str(svg), str(png)],
                           capture_output=True, text=True)
        print("PNG preview:", "ok" if r.returncode == 0 else f"skipped ({r.stderr.strip()[:120]})")

    # ---- BOM
    rows = []
    for c in comps:
        rows.append({"Tag": c.tag, "Circuit": CIRCUITS[c.circuit], "Description": c.description,
                     "Specification": c.spec, "Qty": c.qty, "Connection": c.connection,
                     "Setting": c.setting, "I/O": c.io, "Notes": c.notes,
                     "Supplier": PCIRC.REFS[c.tag][0], "Reference series": PCIRC.REFS[c.tag][1],
                     "Make/Buy": "Buy"})
    bom = pd.DataFrame(rows)
    bom.to_csv(OUT / "pneumatic_bom.csv", index=False)
    iodf = pd.DataFrame([vars(p) for p in io]).rename(columns={
        "address_hint": "Type", "tag": "Tag", "description": "Description", "signal": "Signal",
        "component": "Component"})
    iodf.to_csv(OUT / "pneumatic_io.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    sizing_rows = pd.DataFrame([{"Quantity": k, "Value": round(v, 3) if isinstance(v, float) else v}
                                for k, v in sz.items()])
    with pd.ExcelWriter(OUT / "pneumatic_bom.xlsx", engine="openpyxl") as xw:
        bom.to_excel(xw, sheet_name="BOM", index=False)
        iodf.to_excel(xw, sheet_name="IO", index=False)
        pd.DataFrame(PCIRC.SAFETY_FUNCTIONS, columns=["ID", "Function", "Trigger", "Realisation",
                                                      "Target"]).to_excel(xw, sheet_name="Safety", index=False)
        sizing_rows.to_excel(xw, sheet_name="Sizing", index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            for col in ws.columns:
                width = max(len(str(cell.value or "")) for cell in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 70)

    # ---- report + json
    (OUT / "pneumatics_report.md").write_text(PCIRC.report(sz, comps, io), encoding="utf-8")
    (OUT / "pneumatics_results.json").write_text(json.dumps(
        {"sizing": sz, "supplier": PCIRC.SUPPLIER, "n_components": len(comps), "n_items": int(bom["Qty"].sum()),
         "io_count": {k: sum(1 for p in io if p.address_hint == k) for k in ("DI", "DO", "AI", "F-DI", "F-DO")}},
        indent=2), encoding="utf-8")
    print(f"components: {len(comps)} lines, {int(bom['Qty'].sum())} items; I/O points: {len(io)}")
    print(f"peak {sz['q_peak']:.0f} NL/min (FD-01 {sz['q_peak_fd']:.0f}), FRL QN >= {sz['qn_frl']:.0f}, "
          f"main {sz['pipe_main']}, hold-down tube {sz['tube_hd_valve']}")
    print("outputs in", OUT.relative_to(HERE.parent))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
