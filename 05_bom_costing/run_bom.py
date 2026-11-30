"""
FRANK - Phase 5: full bill of materials and cost estimate.

Quantities come from the earlier phases (never re-typed):
  make parts   02_parametric_cad/output/manufacturing/*.csv (sheets, cut lengths, pierces, bends,
               members + stock bars, turned and machined parts)
  mech. COTS   02_parametric_cad/output/manufacturing/cots_layout.csv + sizing_results.json
  pneumatics   03_pneumatics/output/pneumatic_bom.csv
  automation   04_plc_automation/output/plc_hardware.csv
Prices and rates: cost_data.py (ASSUMPTION, budget accuracy about +/-30 %).

Usage (from the repository root):  .venv/bin/python 05_bom_costing/run_bom.py
"""
from __future__ import annotations

import json
import math
import pathlib
import re
import sys

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "01_sizing_calculations"))
sys.path.insert(0, str(HERE))

import cost_data as C  # noqa: E402
import frank_inputs as FI  # noqa: E402

C_SUPPLIER = FI.PNEU_CIRCUIT.supplier   # D-18

RES = json.loads((ROOT / "01_sizing_calculations" / "results" / "sizing_results.json").read_text())
MFG = ROOT / "02_parametric_cad" / "output" / "manufacturing"
LAYOUT = json.loads((ROOT / "02_parametric_cad" / "output" / "layout_results.json").read_text())
OUT = HERE / "output"
R = C.RATES


def _speed(t: float) -> float:
    ks = sorted(C.LASER_SPEED)
    if t <= ks[0]:
        return C.LASER_SPEED[ks[0]]
    for a, b in zip(ks, ks[1:]):
        if a <= t <= b:
            return C.LASER_SPEED[a] + (C.LASER_SPEED[b] - C.LASER_SPEED[a]) * (t - a) / (b - a)
    return C.LASER_SPEED[ks[-1]]


def _perimeter_m(profile: str) -> float:
    m = re.match(r"(RHS|SHS) (\d+)x(\d+)", profile)
    if m:
        return 2 * (float(m.group(2)) + float(m.group(3))) / 1000
    m = re.match(r"Tube (\d+)x", profile)
    if m:
        return math.pi * float(m.group(1)) / 1000
    m = re.match(r"UPN (\d+)", profile)
    if m:
        h = float(m.group(1))
        return (2 * h + 4 * 0.41 * h) / 1000           # web + 4 flange faces (UPN: b ~ 0.41 h)
    raise ValueError(profile)


# ============================================================================ make parts
def make_parts() -> tuple[pd.DataFrame, dict]:
    mp = pd.read_csv(MFG / "make_parts.csv")
    su = pd.read_csv(MFG / "sheet_usage.csv")
    wl = pd.read_csv(MFG / "weld_cut_list.csv")
    sb = pd.read_csv(MFG / "stock_bars.csv")
    tp = pd.read_csv(MFG / "turned_parts.csv")
    pushers = FI.FEED.pushers_per_strand * FI.FEED.lower_strands
    rows = []
    # ---- plate / sheet parts: sheet material allocated by mass within material + thickness
    sheet_cost = {}
    for r in su.itertuples():
        kg_bought = r.sheets_3000x1500 * 4.5 * r.thickness_mm * C.SHEET_KG_M2_MM
        if r.kg / kg_bought < C.SHEET_MIN_USE:
            kg_bought = r.kg * C.PLATE_OFFCUT_FACTOR
        sheet_cost[(r.material, r.thickness_mm)] = (kg_bought * C.MATERIAL_EUR_KG[r.material], r.kg, r.sheets_3000x1500)
    handling_h = sum(r.sheets_3000x1500 for r in su.itertuples()) * C.SHEET_HANDLING_MIN / 60
    total_laser_len = (mp["cut_length_m"] * mp["qty"]).sum()
    for r in mp.itertuples():
        qty = pushers if C.QTY_OVERRIDE.get(r.pn) == "pushers" else r.qty
        scale = qty / r.qty
        if (r.material, r.thickness_mm) in sheet_cost:
            mat_eur, grp_kg, _ = sheet_cost[(r.material, r.thickness_mm)]
            mat = mat_eur * r.kg_total / grp_kg * scale
        else:                       # thick blocks from flat bar / plate offcuts (not nested on sheets)
            mat = r.kg_total * scale * C.TURNED_STOCK_FACTOR * C.MATERIAL_EUR_KG[r.material]
        t = r.thickness_mm
        laser_h = qty * (r.cut_length_m / _speed(t) / 60 + r.pierces * (C.PIERCE_S[0] + C.PIERCE_S[1] * t) / 3600)
        laser_h += handling_h * r.cut_length_m * r.qty / total_laser_len
        proc = laser_h * R["laser_eur_h"]
        if r.category == "press_brake":
            proc += r.bends * qty * R["press_brake_eur_bend"] + R["press_brake_setup_eur"]
        mach_h = 0.0
        if r.category == "machined":
            mach_h = C.MACHINED_PLATE_H["setup"] + qty * (C.MACHINED_PLATE_H["each"]
                                                          + C.MACHINED_PLATE_H["per_kg"] * r.kg_each)
            proc += mach_h * R["machining_eur_h"]
        area = 2 * r.kg_each / (C.SHEET_KG_M2_MM * t) * qty
        rows.append(dict(pn=r.pn, name=r.name, kind=f"plate ({r.category})", material=r.material,
                         size=f"t{t:g} {r.flat_mm}", qty=qty, kg=r.kg_total * scale, used_in=r.used_in,
                         material_eur=mat, process_eur=proc, paint_m2=0.0 if r.category == "machined" else area,
                         welded_kg=r.kg_total * scale if t >= 5 else 0.0,
                         sheet_kg=r.kg_total * scale if t < 5 else 0.0))
    # ---- members: bought bars allocated by mass per profile, one saw cut per end pair
    bar_cost = {}
    for r in sb.itertuples():
        kg_m = r.kg / r.total_m
        mat_name = wl.loc[wl.profile == r.profile, "material"].iloc[0]
        bar_cost[r.profile] = (r.bars_6m * 6 * kg_m * C.MATERIAL_EUR_KG[mat_name], r.kg)
    for r in wl.itertuples():
        eur, kg = bar_cost[r.profile]
        cuts = 2 if "45" in str(r.ends) else 1
        rows.append(dict(pn=r.pn, name=r.name, kind="member", material=r.material, size=f"{r.profile} L{r.length_mm:.0f}",
                         qty=r.qty, kg=r.kg_total, used_in=r.used_in, material_eur=eur * r.kg_total / kg,
                         process_eur=r.qty * cuts * R["saw_eur_cut"],
                         paint_m2=_perimeter_m(r.profile) * r.length_mm / 1000 * r.qty,
                         welded_kg=r.kg_total, sheet_kg=0.0))
    # ---- turned parts
    for r in tp.itertuples():
        f = str(r.features) if isinstance(r.features, str) else ""
        keyways = sum(int(n) if n else 1 for n in re.findall(r"(\d)?\s*keyways?", f))
        seats = f.count("seat")
        h = C.TURNED_H["setup"] + r.qty * (C.TURNED_H["per_kg"] * r.kg_each + C.TURNED_H["per_keyway"] * keyways
                                           + C.TURNED_H["per_seat"] * seats)
        rows.append(dict(pn=r.pn, name=r.name, kind="turned", material=r.material, size=r.size, qty=r.qty,
                         kg=r.kg_total, used_in=r.used_in,
                         material_eur=r.kg_total * C.TURNED_STOCK_FACTOR * C.MATERIAL_EUR_KG[r.material],
                         process_eur=h * R["machining_eur_h"], paint_m2=0.0, welded_kg=0.0, sheet_kg=0.0))
    df = pd.DataFrame(rows)
    # ---- services
    svc = []
    for pn, (desc, eur) in C.SERVICES.items():
        q = int(df.loc[df.pn == pn, "qty"].sum())
        svc.append(dict(pn=pn, description=desc, qty=q, unit_eur=eur, total_eur=q * eur))
    # ---- fabrication + paint by sub-assembly
    fab = df.groupby("used_in")[["welded_kg", "sheet_kg", "paint_m2"]].sum()
    fab["fab_h"] = fab.welded_kg * C.FAB_H_KG_WELDED + fab.sheet_kg * C.FAB_H_KG_SHEET
    fab["fab_eur"] = fab.fab_h * R["workshop_eur_h"]
    fab["paint_eur"] = fab.paint_m2 * R["paint_eur_m2"]
    df["unit_eur"] = (df.material_eur + df.process_eur) / df.qty
    df["total_eur"] = df.material_eur + df.process_eur
    return df, dict(services=svc, fab=fab)


# ============================================================================ COTS mechanical
def cots_mech() -> pd.DataFrame:
    cl = pd.read_csv(MFG / "cots_layout.csv")
    chain_m = RES["feed"]["chain_links_per_strand"] * FI.FEED.chain_pitch * FI.FEED.lower_strands
    guide_m = 2 * FI.FEED.lower_strands * RES["feed"]["lower_center_distance"]
    keys = sorted(C.COTS_MECH, key=len, reverse=True)
    rows = []
    for r in cl.itertuples():
        key = next((k for k in keys if r.item.startswith(k)), None)
        if key is None:
            raise KeyError(f"COTS item without a price entry in cost_data.COTS_MECH: {r.item}")
        desc, spec, eur, unit = C.COTS_MECH[key]
        qty = 1 if unit in ("set", "lump") else int(r.qty)
        if key == "chain_16B-1_carrying":
            qty, spec = round(chain_m, 1), f"{RES['feed']['chain_links_per_strand']} links x {FI.FEED.lower_strands} strands"
        elif key == "chain_guide_UHMW_40x10":
            qty = round(guide_m, 1)
        elif key == "blade_cutting_strand":
            spec = f"{RES['blade']['blade_length']*1e3:.0f} mm" if "blade_length" in RES["blade"] else spec
        rows.append(dict(item=r.item, description=desc, specification=spec, qty=qty, unit=unit, unit_eur=eur,
                         total_eur=qty * eur, used_in=r.used_in, source="CAD"))
    pushers = FI.FEED.pushers_per_strand * FI.FEED.lower_strands
    for desc, q, eur, unit in C.EXTRA_MECH:
        qty = RES["cutting"]["v_belts"] if q == "v_belts" else pushers if q == "pushers" else q
        rows.append(dict(item="(not in CAD)", description=desc, specification="", qty=qty, unit=unit, unit_eur=eur,
                         total_eur=qty * eur, used_in="various", source="sizing / allowance"))
    return pd.DataFrame(rows)


# ============================================================================ pneumatics / electrical
def pneumatics() -> pd.DataFrame:
    pb = pd.read_csv(ROOT / "03_pneumatics" / "output" / "pneumatic_bom.csv")
    rows = []
    for r in pb.itertuples():
        if r.Tag not in C.PNEU_EUR:
            raise KeyError(f"pneumatic tag without price: {r.Tag}")
        eur = C.PNEU_EUR[r.Tag]
        rows.append(dict(tag=r.Tag, description=r.Description, reference=getattr(r, "_12", ""),
                         supplier=r.Supplier, qty=r.Qty, unit_eur=eur, total_eur=r.Qty * eur))
    for desc, q, eur, unit in C.PNEU_EXTRA:
        rows.append(dict(tag="-", description=desc, reference="", supplier="", qty=q, unit_eur=eur, total_eur=q * eur))
    df = pd.DataFrame(rows)
    df["reference"] = pb["Reference series"].tolist() + [""] * len(C.PNEU_EXTRA)
    return df


def electrical() -> pd.DataFrame:
    hw = pd.read_csv(ROOT / "04_plc_automation" / "output" / "plc_hardware.csv")
    rows = []
    for r in hw.itertuples():
        eur = C.ELEC_EUR.get(f"{r.item}|{r.tag}")
        if eur is None:
            eur = next((v for k, v in C.ELEC_EUR.items() if "|" not in k and r.item.startswith(k)), None)
        if eur is None:
            raise KeyError(f"automation item without price: {r.tag} {r.item}")
        rows.append(dict(tag=r.tag, description=r.item, specification=r.spec if isinstance(r.spec, str) else "",
                         qty=r.qty, unit_eur=eur, total_eur=r.qty * eur, group="automation (Phase 4)"))
    for desc, q, eur, unit in C.CABINET:
        rows.append(dict(tag="-", description=desc, specification=unit, qty=q, unit_eur=eur, total_eur=q * eur,
                         group="cabinet and wiring"))
    return pd.DataFrame(rows)


def labour() -> pd.DataFrame:
    return pd.DataFrame([dict(activity=a, hours=h, rate_eur_h=R[k], total_eur=h * R[k]) for a, k, h in C.LABOUR])


# ============================================================================ main
def main() -> int:
    OUT.mkdir(exist_ok=True)
    mk, extra = make_parts()
    fab = extra["fab"]
    svc = pd.DataFrame(extra["services"])
    cm, pn, el, lb = cots_mech(), pneumatics(), electrical(), labour()

    cat = {
        "Make parts: material": mk.material_eur.sum(),
        "Make parts: laser, bending, saw, machining": mk.process_eur.sum(),
        "Make parts: services (PU coating)": svc.total_eur.sum() if len(svc) else 0.0,
        "Fabrication (fit-up, welding, sheet-metal assembly)": fab.fab_eur.sum(),
        "Blasting and painting": fab.paint_eur.sum(),
        "Mechanical COTS": cm.total_eur.sum(),
        "Pneumatics (Festo + MQL)": pn.total_eur.sum(),
        "Electrical and automation": el.total_eur.sum(),
        "Labour: assembly, wiring, commissioning": lb.total_eur.sum(),
    }
    direct = sum(cat.values())
    contingency = direct * R["contingency"]
    total = direct + contingency
    price = total * R["price_factor"]
    one_off = []
    for desc, h, rate, eur in C.ONE_OFF:
        v = h * R[rate] if h else eur
        one_off.append(dict(item=desc, eur=v))
    oo = pd.DataFrame(one_off)
    oo_base = oo[~oo.item.str.startswith("Notified body")].eur.sum()
    nb = oo[oo.item.str.startswith("Notified body")].eur.sum()

    # cost by sub-assembly (make parts + fabrication + paint + mechanical COTS)
    sub = (mk.groupby("used_in").total_eur.sum().to_frame("make_parts_eur")
           .join(fab[["fab_eur", "paint_eur"]], how="outer")
           .join(cm.groupby("used_in").total_eur.sum().to_frame("cots_eur"), how="outer").fillna(0.0))
    for pn_, (desc, eur) in C.SERVICES.items():
        ui = mk.loc[mk.pn == pn_, "used_in"].iloc[0]
        sub.loc[ui, "make_parts_eur"] += svc.loc[svc.pn == pn_, "total_eur"].sum()
    sub["total_eur"] = sub.sum(axis=1)
    sub = sub.sort_values("total_eur", ascending=False)
    masses = LAYOUT["masses"]
    sub["mass_kg"] = [masses.get(i, 0.0) for i in sub.index]

    # ---- full BOM (one table)
    bom = []
    for r in mk.itertuples():
        bom.append(dict(section="1 Make parts", item=r.pn, description=r.name, specification=f"{r.material} {r.size}",
                        supplier="in-house", qty=r.qty, unit="pc", unit_eur=round(r.unit_eur, 2),
                        total_eur=round(r.total_eur, 2), used_in=r.used_in))
    for r in svc.itertuples():
        bom.append(dict(section="1 Make parts", item=r.pn, description=r.description, specification="service",
                        supplier="outsourced", qty=r.qty, unit="pc", unit_eur=r.unit_eur, total_eur=r.total_eur,
                        used_in=""))
    for r in cm.itertuples():
        bom.append(dict(section="2 Mechanical COTS", item=r.item, description=r.description,
                        specification=r.specification, supplier="", qty=r.qty, unit=r.unit, unit_eur=r.unit_eur,
                        total_eur=round(r.total_eur, 2), used_in=r.used_in))
    for r in pn.itertuples():
        bom.append(dict(section="3 Pneumatics", item=r.tag, description=r.description, specification=r.reference,
                        supplier=r.supplier, qty=r.qty, unit="pc", unit_eur=r.unit_eur, total_eur=r.total_eur,
                        used_in="pneumatics"))
    for r in el.itertuples():
        bom.append(dict(section="4 Electrical / automation", item=r.tag, description=r.description,
                        specification=r.specification, supplier="Siemens / electrical" if r.group.startswith("auto")
                        else "electrical", qty=r.qty, unit="pc", unit_eur=r.unit_eur, total_eur=r.total_eur,
                        used_in=r.group))
    bomdf = pd.DataFrame(bom)
    bomdf.to_csv(OUT / "frank_bom.csv", index=False)

    summary = pd.DataFrame([dict(category=k, eur=round(v)) for k, v in cat.items()]
                           + [dict(category="Direct cost", eur=round(direct)),
                              dict(category=f"Contingency {R['contingency']*100:.0f} %", eur=round(contingency)),
                              dict(category="MANUFACTURING COST (one machine)", eur=round(total)),
                              dict(category=f"Indicative list price (x {R['price_factor']})", eur=round(price))])
    with pd.ExcelWriter(OUT / "frank_bom.xlsx", engine="openpyxl") as xw:
        summary.to_excel(xw, sheet_name="Summary", index=False)
        sub.reset_index(names="sub_assembly").round(0).to_excel(xw, sheet_name="By sub-assembly", index=False)
        bomdf.to_excel(xw, sheet_name="BOM", index=False)
        mk.drop(columns=["welded_kg", "sheet_kg"]).round(2).to_excel(xw, sheet_name="Make parts", index=False)
        fab.reset_index().round(1).to_excel(xw, sheet_name="Fabrication + paint", index=False)
        cm.round(2).to_excel(xw, sheet_name="Mechanical COTS", index=False)
        pn.to_excel(xw, sheet_name="Pneumatics", index=False)
        el.to_excel(xw, sheet_name="Electrical", index=False)
        lb.to_excel(xw, sheet_name="Labour", index=False)
        pd.concat([oo.assign(kind="one-off"),
                   pd.DataFrame([dict(item=d, eur=f"{a:.0f}-{b:.0f}", kind="option") for d, a, b in C.OPTIONS])]
                  ).to_excel(xw, sheet_name="One-off + options", index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(
                    max(10, max(len(str(c.value or "")) for c in col) + 2), 70)

    res = dict(categories={k: round(v) for k, v in cat.items()}, direct=round(direct),
               contingency=round(contingency), manufacturing_cost=round(total), indicative_price=round(price),
               accuracy="+/-30 %", range=[round(total * 0.7), round(total * 1.3)],
               one_off=round(oo_base), notified_body_if_required=round(nb),
               by_subassembly={i: round(v) for i, v in sub.total_eur.items()},
               bom_lines=len(bomdf), mass_kg=round(LAYOUT["mass_total"]),
               labour_hours=float(lb.hours.sum()), fabrication_hours=round(float(fab.fab_h.sum()), 1),
               paint_m2=round(float(fab.paint_m2.sum()), 1))
    (OUT / "bom_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    (OUT / "cost_report.md").write_text(report(res, cat, sub, mk, fab, cm, pn, el, lb, oo, svc), encoding="utf-8")
    print(f"BOM lines {len(bomdf)}; direct {direct:,.0f} EUR; manufacturing cost {total:,.0f} EUR "
          f"(range {total*0.7:,.0f}-{total*1.3:,.0f}); indicative price {price:,.0f} EUR")
    for k, v in cat.items():
        print(f"  {k:55s} {v:10,.0f}")
    return 0


def _t(headers, rows):
    return ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)] + \
           ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]


def report(res, cat, sub, mk, fab, cm, pn, el, lb, oo, svc) -> str:
    total, direct = res["manufacturing_cost"], res["direct"]
    L = ["# FRANK - Phase 5 Bill of Materials and Cost Estimate", "",
         "Generated by `05_bom_costing/run_bom.py`. Quantities from the CAD (Phase 2), pneumatic BOM "
         "(Phase 3) and control hardware (Phase 4); prices and rates from `cost_data.py`. All prices are "
         "**estimates** (EUR 2026, net, ex VAT) with a budget accuracy of about **+/-30 %**: confirm with "
         "supplier quotes and the shop's own rates. Outputs: `output/frank_bom.xlsx` (summary, cost by "
         "sub-assembly, full BOM, make parts, fabrication, COTS, pneumatics, electrical, labour, one-off and "
         "options), `frank_bom.csv`, `bom_results.json`.", "",
         "## 1. Summary (one machine)", ""]
    L += _t(["Category", "EUR", "Share"], [[k, f"{v:,.0f}", f"{v/direct*100:.0f} %"] for k, v in cat.items()])
    L += ["", f"- Direct cost **{direct:,.0f} EUR**, contingency {C.RATES['contingency']*100:.0f} % "
          f"{res['contingency']:,.0f} EUR -> **manufacturing cost {total:,.0f} EUR** "
          f"(range {res['range'][0]:,.0f}-{res['range'][1]:,.0f} EUR).",
          f"- Indicative list price (x {C.RATES['price_factor']}: overheads, warranty, margin): "
          f"**{res['indicative_price']:,.0f} EUR**.",
          f"- Machine mass {res['mass_kg']:,} kg; {res['bom_lines']} BOM lines; fabrication "
          f"{res['fabrication_hours']:.0f} h, painted surface {res['paint_m2']:.0f} m2, assembly / wiring / "
          f"commissioning {res['labour_hours']:.0f} h.", "",
          "## 2. Cost by sub-assembly (make parts, fabrication, paint, mechanical COTS)", ""]
    L += _t(["Sub-assembly", "Mass [kg]", "Make parts", "Fabrication", "Paint", "COTS", "Total EUR"],
            [[i, f"{r.mass_kg:.0f}", f"{r.make_parts_eur:,.0f}", f"{r.fab_eur:,.0f}", f"{r.paint_eur:,.0f}",
              f"{r.cots_eur:,.0f}", f"{r.total_eur:,.0f}"] for i, r in sub.iterrows()])
    top = cm.sort_values("total_eur", ascending=False).head(10)
    L += ["", "## 3. Largest purchased items", ""]
    big = ([(r.description, r.qty, r.total_eur) for r in top.itertuples()]
           + [(r.description, r.qty, r.total_eur) for r in pn.sort_values("total_eur", ascending=False).head(5).itertuples()]
           + [(r.description, r.qty, r.total_eur) for r in el.sort_values("total_eur", ascending=False).head(8).itertuples()])
    big.sort(key=lambda x: -x[2])
    purchased = cm.total_eur.sum() + pn.total_eur.sum() + el.total_eur.sum()
    share15 = sum(e for _, _, e in big[:15]) / purchased
    L += _t(["Item", "Qty", "EUR"], [[d, f"{q:g}", f"{e:,.0f}"] for d, q, e in big[:15]])
    L += ["", f"These 15 items are {share15*100:.0f} % of the purchased cost ({purchased:,.0f} EUR): ask quotes "
          "for them first."]
    L += ["", "## 4. Make parts (in-house)", "",
          f"- {len(mk)} part numbers; material from the sheets and 6 m bars actually bought "
          f"(`sheet_usage.csv`, `stock_bars.csv`), laser time from cut length and pierces "
          f"(fibre-laser speeds in `cost_data.LASER_SPEED`), press brake per bend, turned parts per keyway / "
          f"bearing seat, pushers {FI.FEED.pushers_per_strand} x {FI.FEED.lower_strands} (the CAD shows the "
          "upper run only).",
          f"- Fabrication {C.FAB_H_KG_WELDED} h/kg for welded structures and {C.FAB_H_KG_SHEET} h/kg for "
          f"sheet-metal guards at {C.RATES['workshop_eur_h']:.0f} EUR/h; paint {C.RATES['paint_eur_m2']:.0f} "
          "EUR/m2 (blast + 2 coats).",
          "- Services: " + "; ".join(f"{r.pn} {r.description} x{r.qty}" for r in svc.itertuples()), "",
          "## 5. Labour per machine", ""]
    L += _t(["Activity", "h", "EUR/h", "EUR"], [[r.activity, f"{r.hours:.0f}", f"{r.rate_eur_h:.0f}",
                                                f"{r.total_eur:,.0f}"] for r in lb.itertuples()])
    L += ["", "## 6. One-off costs (not per machine) and options", ""]
    L += _t(["Item", "EUR"], [[r.item, f"{r.eur:,.0f}"] for r in oo.itertuples()])
    L += ["", f"One-off without notified body {res['one_off']:,.0f} EUR (per machine: 1 machine "
          f"{res['one_off']:,.0f}, series of 5 {res['one_off']/5:,.0f}). Whether a notified body is needed "
          "depends on the classification of FRANK under Regulation (EU) 2023/1230 Annex I (woodworking band "
          "saws with manual loading) and on the harmonised standards applied: to settle in Phase 6.", ""]
    L += _t(["Option", "EUR"], [[d, f"{a:,.0f}-{b:,.0f}"] for d, a, b in C.OPTIONS])
    festo = pn[pn.supplier == C_SUPPLIER].total_eur.sum() if "supplier" in pn else 0.0
    feng = pn[pn.tag == "2A1-2A8"].total_eur.sum()
    lab = lb.total_eur.sum()
    L += ["", "## 7. Cost-reduction options (not applied)", ""]
    L += _t(["Option", "Saving EUR (approx.)", "Note"], [
        ["Pneumatics from SMC instead of Festo (D-18 alternative)", f"{0.20 * festo:,.0f}",
         "about -20 % on the Festo lines; FENG guide units to be replaced by SMC equivalents"],
        ["Hold-down guides made in-house instead of guided-cylinder units", f"{0.40 * feng:,.0f}",
         "changes D-16 (approved): bushes + rods on the portal, more fabrication"],
        ["Series of 5 machines: labour learning curve", f"{0.25 * lab:,.0f}", "-25 % hours from the 3rd machine"],
        ["Series of 5 machines: one-off costs shared", f"{res['one_off'] * 0.8:,.0f}", "per machine vs. a single machine"],
    ])
    L += ["", "## 8. Notes and open points", "",
          "- Highest-uncertainty items: flywheels (supplier, mass / inertia open point 3), cutting drive "
          "PM240-2 rating, Festo net prices, fabrication hours.",
          "- Not included: transport, installation at the customer, extraction unit (customer side), "
          "compressed-air supply, training, warranty reserve (in the price factor), financing.",
          "- The trip flap (D-20, SF-04) is in the CAD (TF-01, TG-06, 2 safety hinge switches) and in this BOM."]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
