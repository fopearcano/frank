"""
FRANK redesign - phase 1: architecture comparison in the owner's cost perimeter.

Baseline lines come from the Phase 5 costing functions (run_bom: make parts, mechanical COTS,
pneumatics, electrical) re-read in the NEW perimeter: purchased materials and components + external
services + consumables + VAT; the owner's construction work and in-house machine hours are excluded.
Alternatives are explicit deltas (lines removed / lines added with a price record from
redesign_costs.PRICES). Budget figures (cap, VAT, reserve, compliance assumption) come from the
imported workbook (budget_import), never re-typed.

Outputs: 05_bom_costing/output/architecture_study.json / .xlsx (formulas), and
docs/redesign/02_architecture_comparison.md (written by the phase report).
"""
from __future__ import annotations

import json
import math
import pathlib
import re
import sys

import openpyxl
from openpyxl.styles import Font

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import budget_import  # noqa: E402
import redesign_costs as RC  # noqa: E402
import run_bom  # noqa: E402

OUT = HERE / "output"


# ============================================================================ baseline in the new perimeter
def _group_make(used_in: str) -> str:
    return "frame_guards_tables"           # every steel material line: frame / guards / tables / parts


def _group_cots(item: str, desc: str, used_in: str) -> str:
    if used_in in ("cutting_drive", "drive_wheel", "idler_wheel_carriage", "head_structure", "blade", "tensioner"):
        return "cutting_group"
    if used_in in ("conveyor_bed", "feed_drive") and not item.startswith("jack_screw"):
        return "feed"
    if used_in in ("bed_adjust", "hold_down") or item.startswith("jack_screw"):
        return "hold_down_height"
    if used_in in ("extraction", "wheel_housings"):
        return "extraction_consumables"
    if "V-belt" in desc:
        return "cutting_group"
    if "Deep-groove bearing" in desc:
        return "hold_down_height"
    if "attachment link" in desc:
        return "feed"
    if "Extraction hoses" in desc:
        return "extraction_consumables"
    return "frame_guards_tables"


def _group_pneu(tag: str) -> str:
    if tag.startswith("1"):
        return "cutting_group"
    if tag[0] in "34":
        return "extraction_consumables"
    return "hold_down_height"              # supply 0*, safety valve, terminal, hold-down 2*, FD-01 5*, tubing


def baseline_lines() -> list[dict]:
    mk, extra = run_bom.make_parts()
    lines = []
    for r in mk.itertuples():
        lines.append(dict(id=f"MK:{r.pn}", group=_group_make(r.used_in), desc=f"Steel / bar for {r.pn} {r.name}",
                          qty=1, unit=round(r.material_eur, 2), status="estimate", source="cost_data (Phase 5)",
                          tag=r.pn))
    steel_kg = float(mk.kg.sum())
    lines.append(dict(id="MK:consumables", group="frame_guards_tables",
                      desc=f"Fabrication consumables (wire, gas, discs, paint) for {steel_kg:.0f} kg",
                      qty=1, unit=round(steel_kg * RC.CONSUMABLES["eur_per_kg_steel"], 2), status="estimate",
                      source="redesign_costs.CONSUMABLES", tag="consumables"))
    for s in extra["services"]:
        lines.append(dict(id=f"SV:{s['pn']}", group="hold_down_height", desc=s["description"], qty=s["qty"],
                          unit=s["unit_eur"], status="estimate", source="cost_data (Phase 5)", tag=s["pn"]))
    for r in run_bom.cots_mech().itertuples():
        if r.unit_eur == 0:
            continue
        key = r.item if r.item != "(not in CAD)" else r.description
        lines.append(dict(id=f"CM:{key}", group=_group_cots(r.item, r.description, r.used_in), desc=r.description,
                          qty=r.qty, unit=r.unit_eur, status="estimate", source="cost_data (Phase 5)", tag=r.item))
    for r in run_bom.pneumatics().itertuples():
        lines.append(dict(id=f"PN:{r.tag}", group=_group_pneu(r.tag), desc=r.description, qty=r.qty,
                          unit=r.unit_eur, status="estimate", source="cost_data (Phase 5)", tag=r.tag))
    for r in run_bom.electrical().itertuples():
        lines.append(dict(id=f"EL:{r.tag}:{r.description}", group="control_safety", desc=r.description,
                          qty=r.qty, unit=r.unit_eur, status="estimate", source="cost_data (Phase 5)", tag=r.tag))
    # documented public prices replace the Phase 5 estimates where the same item was surveyed
    for rx, args in RC.BASELINE_DOCUMENTED.items():
        doc = RC.survey_price(*args)
        hits = [l for l in lines if re.search(rx, l["id"])]
        if not hits:
            raise KeyError(f"BASELINE_DOCUMENTED pattern without a line: {rx}")
        for l in hits:
            l.update(unit=doc["eur"], status=doc["status"], source=doc["source"], prev_estimate=l["unit"])
    return lines


# ============================================================================ alternatives (deltas)
def _match(*patterns):
    rx = [re.compile(p) for p in patterns]
    return lambda line: any(r.search(line["id"]) for r in rx)


ALTERNATIVES = {
    "A1-11": dict(
        name="Cutting group 11 kW (brake motor + inverter with STO)",
        remove=_match(r"^CM:cutting_motor_18k5", r"^EL:-TA1:"),
        add=[("motor_11kW_brake", 1, "cutting_group"), ("vfd_11kW_sto", 1, "control_safety"),
             ("brake_resistor", 1, "control_safety")],
        performance="Phase 1 screening (all DLC together): 11 kW FAILS C3 on hardwood + hardened nails "
                    "(DLC-B/C). Softwood DLC-A and the new softwood / hardened-nail cases: to verify in phase 2 "
                    "with the original flywheels.",
        changes="frank_inputs motor, sa_frame_head motor envelope (IEC 160M), pulleys / belts, cutting VFD "
                "parameters, PLC power scaling, wiring 11 kW.",
        open="Phase 2 per-DLC simulation; brake torque / run-down; traction; jam threshold margin."),
    "A1-7.5": dict(
        name="Cutting group 7.5 kW (brake motor + inverter with STO)",
        remove=_match(r"^CM:cutting_motor_18k5", r"^EL:-TA1:"),
        add=[("motor_7k5_brake", 1, "cutting_group"), ("vfd_7k5_sto", 1, "control_safety"),
             ("brake_resistor", 1, "control_safety")],
        performance="Phase 1 screening: FAILS on DLC-B/C; earlier owner-side exploration reports 7.5 kW near "
                    "the jam threshold with hardened nails. Phase 2 to verify per DLC.",
        changes="as A1-11 with IEC 132M.", open="as A1-11; lower margin to the jam threshold."),
    "A2": dict(
        name="Hold-down rollers on spring-loaded arms (no hold-down cylinders)",
        remove=_match(r"^PN:2", r"^MK:HD-05$", r"^MK:HD-06$"),
        add=[("spring_hold_down", 1, "hold_down_height"), ("steel_spring_arms", 1, "frame_guards_tables")],
        performance="Required force 1.22 kN per roller (Phase 1) to be given by springs over the 100-165 mm "
                    "height range; no automatic raise/lower: the pallet lifts the roller through a lead-in.",
        changes="CAD portal / arms, D-10 / D-21 roller control removed, PLC hold-down FB removed.",
        open="spring rate vs force over the stroke, pallet lead-in force on the pushers, roller drop at the "
             "trailing edge (no-pallet stop)."),
    "A3": dict(
        name="Batch height adjustment (fixed bed on 4 threaded supports + gauges)",
        remove=_match(r"^CM:screw_jack", r"^CM:jack_screw", r"^CM:sync_chain", r"^CM:bevel_gearbox",
                      r"^CM:handwheel", r"^MK:BA-"),
        add=[("batch_height", 1, "hold_down_height")],
        performance="Same cut-height range (deck boards 15-25 mm); adjustment per batch takes minutes instead "
                    "of seconds; accuracy +/-1.5 mm with gauges.",
        changes="CAD bed supports, sizing bed adjustment section.", open="bed stiffness next to the cut with 4 "
        "supports (Phase 1 used 3 jack pairs for 0.13 mm deflection)."),
    "A4": dict(
        name="Cutting-group parts made / bought cheaper (flywheels in-house + balancing, roller guides)",
        remove=_match(r"^CM:drive_flywheel_rim", r"^CM:idler_flywheel_rim", r"^CM:guide_backup_bearing"),
        add=[("flywheel_inhouse", 2, "cutting_group"), ("blade_guides_simple", 1, "cutting_group")],
        performance="Inertia / mass must stay as modelled (open point 3); guide stiffness affects cut accuracy.",
        changes="CAD wheel drawings (make parts), balancing as external service.",
        open="lathe capacity for Ø600, balancing quality, PU tyre on a steel rim."),
    "A5": dict(
        name="Compact standard PLC + safety relays + inverters with hard-wired STO (no F-CPU, no HMI)",
        remove=_match(r"^EL:-KF1:", r"^EL:-PF2:", r"^EL:-KF3:", r"^EL:-TA2:", r"^EL:-BG10:", r"^EL:-BG11:",
                      r"^EL:-BG12", r"^EL:-BF1:", r"^EL:-BG1/-BG2:", r"^EL:-GF1:",
                      r"^EL:-:(Floor-standing|Main disconnect|Fuses|Terminals|Cabinet fan|Cabinet light|Motor cables|"
                      r"Sensor / control|Cable trays|Earthing)"),
        add=[("plc_compact", 1, "control_safety"), ("plc_analog", 1, "control_safety"),
             ("plc_dio", 1, "control_safety"), ("safety_relay", 2, "control_safety"),
             ("safety_relay_delayed", 1, "control_safety"), ("guard_lock", 2, "control_safety"),
             ("guard_lock_actuator", 2, "control_safety"), ("vfd_1k5_sto", 1, "control_safety"),
             ("sensors_basic", 1, "control_safety"), ("cabinet_small", 1, "control_safety"),
             ("main_switch", 1, "control_safety"), ("cabinet_parts", 1, "control_safety"),
             ("cables", 1, "control_safety")],
        performance="SF-01..SF-06 kept as relay circuits (stop cat. 1 by delayed relay + STO; guard-lock delay "
                    "by timer); load control kept on the standard PLC with analogue I/O; no HMI.",
        changes="Phase 4 redone: I/O, relay safety circuit, standard program, drive parameters.",
        open="complete relay circuit and PL verification; analogue power feedback delay; SS1 by time only."),
    "A6": dict(
        name="Hard-wired solenoid valves instead of the valve terminal (if pneumatics kept)",
        remove=_match(r"^PN:0Z4$", r"^PN:2V[2-5]$", r"^PN:3V1$", r"^PN:4V2$", r"^PN:5V1-5V2$"),
        add=[("solenoid_valves_wired", 6, "hold_down_height")],
        performance="same functions.", changes="pneumatic diagram, PLC outputs.", open="valve QN."),
    "A7": dict(
        name="No compressed air (requires A2 + A8): electric band lubrication, no blow-off",
        remove=_match(r"^PN:0", r"^PN:3", r"^PN:4", r"^PN:5", r"^PN:-$"),
        add=[("mql_electric", 1, "extraction_consumables")],
        performance="removes the compressor as a site item; no blow-off of tyres / guides (cleaning by brush).",
        changes="Phase 3 circuit removed.", open="band lubrication with nails, tyre cleaning."),
    "A8": dict(
        name="Mechanical blade tension (screw + disc-spring stack) instead of the pneumatic tensioner",
        remove=_match(r"^PN:1", r"^MK:TN-"),
        add=[("spring_tension", 1, "cutting_group"), ("blade_break_switch", 1, "control_safety")],
        performance="tension held mechanically at every stop; constant force only within the spring stack "
                    "travel; tension set by scale; release by hand with the blade locked out (SF-06 becomes "
                    "a procedure + guard).",
        changes="CAD tensioner, D-09 / D-17 superseded, PLC tension FB removed.",
        open="spring stack sizing vs blade stretch / temperature; tension monitoring (indicator)."),
    "A9": dict(
        name="Used complete mechanical cutting group (band-saw head)",
        remove=_match(r"^CM:drive_flywheel", r"^CM:idler_flywheel", r"^CM:drive_pillow", r"^CM:idler_pillow",
                      r"^CM:guide_backup", r"^CM:drive_tyre", r"^CM:idler_tyre"),
        add=[("used_saw_group", 1, "cutting_group")],
        performance="depends on the unit found (wheel diameter, span >= 1.4 m clear width, condition).",
        changes="CAD and sizing on the real geometry.", open="no listing yet: price MISSING."),
}
CONFIGS = {
    "C0 baseline (new perimeter)": [],
    "C1 = A1-11": ["A1-11"],
    "C2 = A1-7.5": ["A1-7.5"],
    "C3 = A2+A8+A7 (no compressed air)": ["A2", "A8", "A7"],
    "C4 = A3": ["A3"],
    "C5 = A4": ["A4"],
    "C6 = A5": ["A5"],
    "C7 = A6": ["A6"],
    "R1 recommended = A1-11+A2+A3+A4+A5+A7+A8": ["A1-11", "A2", "A3", "A4", "A5", "A7", "A8"],
    "R2 = R1 with 7.5 kW": ["A1-7.5", "A2", "A3", "A4", "A5", "A7", "A8"],
}


def apply(base: list[dict], alts: list[str]) -> list[dict]:
    lines = [dict(l) for l in base]
    for a in alts:
        alt = ALTERNATIVES[a]
        lines = [l for l in lines if not alt["remove"](l)]
        for key, qty, group in alt["add"]:
            p = RC.PRICES[key]
            lines.append(dict(id=f"NEW:{key}", group=group, desc=p["desc"], qty=qty, unit=p["eur"],
                              status=p["status"], source=p.get("source", "redesign_costs"), tag=a))
    # A5 without A1: the cutting VFD must be replaced by a non-PROFIsafe one
    if "A5" in alts and not any(a.startswith("A1") for a in alts):
        lines = [l for l in lines if not l["id"].startswith("EL:-TA1:")]
        p = RC.PRICES["vfd_18k5_sto"]
        lines.append(dict(id="NEW:vfd_18k5_sto", group="control_safety", desc=p["desc"], qty=1, unit=p["eur"],
                          status=p["status"], source="redesign_costs", tag="A5"))
    return lines


def totals(lines: list[dict], bud: dict, needs_air: bool) -> dict:
    vat = bud["inputs"]["vat_rate"]
    g = {k: 0.0 for k in RC.GROUPS}
    missing = [l["desc"] for l in lines if l["unit"] is None]
    for l in lines:
        if l["unit"] is not None:
            g[l["group"]] += l["qty"] * l["unit"]
    net = sum(g.values())
    doc = sum(l["qty"] * l["unit"] for l in lines if l["unit"] is not None and l["status"] == "documented")
    site = {"extraction_unit": RC.PRICES["extraction_unit"]["eur"],
            "compressor": RC.PRICES["compressor"]["eur"] if needs_air else 0.0,
            "electrical_supply": None}
    site_net = sum(v for v in site.values() if v)
    gross = net * (1 + vat)
    comp = bud["recomputed"]["compliance_gross"]
    res = bud["inputs"]["reserve_gross"]
    total = gross + site_net * (1 + vat) + comp + res
    return dict(groups=g, net=net, documented_net=doc, gross=gross, site=site, site_net=site_net,
                compliance_gross=comp, reserve_gross=res, total_gross=total,
                margin=bud["inputs"]["cap_gross"] - total, capacity_net=bud["recomputed"]["purchase_capacity_net"],
                missing=missing + ["site: electrical supply adjustment (not assessed)",
                                   "conformity: notified body (Module G) if classified Annex I Part B item 4 - "
                                   "no public price; compliance figure = workbook assumption"],
                complete=False, needs_compressed_air=needs_air)


def run() -> dict:
    bud = budget_import.import_budget()
    base = baseline_lines()
    out = dict(budget_sha256=bud["provenance"]["sha256"], configs={}, alternatives={})
    for cname, alts in CONFIGS.items():
        lines = apply(base, alts)
        needs_air = any(l["id"].startswith("PN:") for l in lines)
        t = totals(lines, bud, needs_air)
        out["configs"][cname] = dict(alternatives=alts, totals=t, lines=lines)
    for k, a in ALTERNATIVES.items():
        removed = [l for l in base if a["remove"](l)]
        added = [(key, qty, RC.PRICES[key]["eur"]) for key, qty, _ in a["add"]]
        out["alternatives"][k] = dict(
            name=a["name"], removed=[(l["id"], round(l["qty"] * l["unit"], 2)) for l in removed],
            removed_net=sum(l["qty"] * l["unit"] for l in removed),
            added=added, added_net=sum(q * (e or 0) for _, q, e in added),
            added_missing=[k2 for k2, _, e in added if e is None],
            performance=a["performance"], changes=a["changes"], open=a["open"])
    return out, bud


def write_xlsx(res: dict, bud: dict, path: pathlib.Path) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Inputs"
    i = bud["inputs"]
    rows = [("Gross cap incl. VAT", i["cap_gross"], "Budget!C5"), ("Reserve, gross", i["reserve_gross"], "Budget!C6"),
            ("VAT rate", i["vat_rate"], "Budget!C7"), ("Compliance assumption, net", i["compliance_net"], "Budget!C8"),
            ("Source workbook sha256", bud["provenance"]["sha256"], bud["provenance"]["path"])]
    ws.append(["Item", "Value", "Source"])
    for r in rows:
        ws.append(list(r))
    ws["A7"], ws["B7"] = "Compliance assumption, gross", "=B5*(1+B4)"
    ws["A8"], ws["B8"] = "Net purchase capacity", "=(B2-B3-B7)/(1+B4)"
    summ = wb.create_sheet("Summary")
    hdr = ["Configuration"] + list(RC.GROUPS) + ["Purchases net", "VAT", "Purchases gross", "Site net (estimate)",
                                                 "Site gross", "Compliance gross", "Reserve", "Total gross",
                                                 "Margin to cap", "Documented net", "Status"]
    summ.append(hdr)
    for c in summ[1]:
        c.font = Font(bold=True)
    for n, (cname, cfg) in enumerate(res["configs"].items(), start=1):
        sh = wb.create_sheet(f"Cfg{n}")
        sh.append([cname])
        sh.append(["Id", "Group", "Description", "Qty", "Unit net EUR", "Net EUR", "Status", "Source"])
        for l in cfg["lines"]:
            r = sh.max_row + 1
            sh.append([l["id"], l["group"], l["desc"], l["qty"], l["unit"], None, l["status"], l["source"]])
            sh[f"F{r}"] = f'=IF(ISNUMBER(E{r}),D{r}*E{r},"MISSING")'
        last = sh.max_row
        row = summ.max_row + 1
        summ.cell(row=row, column=1, value=cname)
        for j, gkey in enumerate(RC.GROUPS, start=2):
            summ.cell(row=row, column=j, value=f"=SUMIFS('{sh.title}'!F3:F{last},'{sh.title}'!B3:B{last},\"{gkey}\")")
        c = 2 + len(RC.GROUPS)
        L = openpyxl.utils.get_column_letter
        summ.cell(row=row, column=c, value=f"=SUM({L(2)}{row}:{L(c-1)}{row})")
        summ.cell(row=row, column=c + 1, value=f"={L(c)}{row}*Inputs!$B$4")
        summ.cell(row=row, column=c + 2, value=f"={L(c)}{row}+{L(c+1)}{row}")
        summ.cell(row=row, column=c + 3, value=cfg["totals"]["site_net"])
        summ.cell(row=row, column=c + 4, value=f"={L(c+3)}{row}*(1+Inputs!$B$4)")
        summ.cell(row=row, column=c + 5, value="=Inputs!$B$7")
        summ.cell(row=row, column=c + 6, value="=Inputs!$B$3")
        summ.cell(row=row, column=c + 7, value=f"={L(c+2)}{row}+{L(c+4)}{row}+{L(c+5)}{row}+{L(c+6)}{row}")
        summ.cell(row=row, column=c + 8, value=f"=Inputs!$B$2-{L(c+7)}{row}")
        summ.cell(row=row, column=c + 9, value=f"=SUMIFS('{sh.title}'!F3:F{last},'{sh.title}'!G3:G{last},\"documented\")")
        summ.cell(row=row, column=c + 10, value="INCOMPLETE: estimates + missing items")
    for wsx in wb.worksheets:
        for col in wsx.columns:
            wsx.column_dimensions[col[0].column_letter].width = min(max(10, max(len(str(x.value or ""))
                                                                                 for x in col) + 2), 60)
    wb.save(path)


def write_md(res: dict, bud: dict, path: pathlib.Path) -> None:
    cap = bud["inputs"]["cap_gross"]
    capn = bud["recomputed"]["purchase_capacity_net"]
    L = ["# FRANK redesign — 02 Architecture comparison (generated by `05_bom_costing/architecture_study.py`)", "",
         f"Budget workbook sha256 `{res['budget_sha256'][:16]}…`: cap {cap:,.0f} EUR gross, VAT "
         f"{bud['inputs']['vat_rate']*100:.0f} %, reserve {bud['inputs']['reserve_gross']:,.0f} EUR gross, compliance "
         f"assumption {bud['recomputed']['compliance_gross']:,.0f} EUR gross, net purchase capacity {capn:,.2f} EUR.",
         "", "**Perimeter**: " + "; ".join(RC.PERIMETER["included"]) + ". **Excluded**: "
         + "; ".join(RC.PERIMETER["excluded"]) + ".", "",
         "Baseline lines = Phase 5 costing (`run_bom.make_parts / cots_mech / pneumatics / electrical`) with the "
         "steel material only (in-house processing and labour excluded) plus a consumables allowance. "
         "**All prices are estimates** (Phase 5 `cost_data.py` or `redesign_costs.PRICES`) unless marked "
         "documented; documented net in every configuration is shown separately.", "",
         "## Alternatives (deltas against the baseline)", "",
         "| Id | Alternative | Removed net EUR | Added net EUR | Delta | Performance covered | Changes needed | Open checks |",
         "|---|---|---|---|---|---|---|---|"]
    for k, a in res["alternatives"].items():
        add = f"{a['added_net']:,.0f}" + (" + MISSING" if a["added_missing"] else "")
        L.append(f"| {k} | {a['name']} | {a['removed_net']:,.0f} | {add} | {('n/a (MISSING price)' if a['added_missing'] else f"{a['added_net'] - a['removed_net']:+,.0f}")} | "
                 f"{a['performance']} | {a['changes']} | {a['open']} |")
    L += ["", "Deltas of alternatives touching the same lines are not additive (A7 needs A2 + A8; A6 is void "
          "without pneumatics): use the configurations below.", "",
          "## Configurations", "",
          "| Configuration | " + " | ".join(RC.GROUPS) + " | Purchases net | Purchases gross | Site net (est.) | "
          "Total gross incl. compliance + reserve | Margin to cap | Documented net |",
          "|---|" + "---|" * (len(RC.GROUPS) + 6)]
    for name, c in res["configs"].items():
        t = c["totals"]
        L.append(f"| {name} | " + " | ".join(f"{t['groups'][g]:,.0f}" for g in RC.GROUPS)
                 + f" | {t['net']:,.0f} | {t['gross']:,.0f} | {t['site_net']:,.0f} | {t['total_gross']:,.0f} | "
                   f"{t['margin']:+,.0f} | {t['documented_net']:,.0f} |")
    r1 = res["configs"]["R1 recommended = A1-11+A2+A3+A4+A5+A7+A8"]["totals"]
    L += ["", "Site items: extraction unit (estimate) in every configuration, compressor only where pneumatics "
          "remain, electrical supply adjustment **not assessed (MISSING)**. No total is complete.", "",
          "## Reading", "",
          f"- Recommended direction R1 (11 kW to be verified in phase 2, no compressed air, batch height "
          f"adjustment, in-house flywheels and simple guides, compact control with safety relays): purchases "
          f"{r1['net']:,.0f} EUR net vs capacity {capn:,.0f} EUR → total {r1['total_gross']:,.0f} EUR gross vs cap "
          f"{cap:,.0f} EUR: **{-r1['margin']:,.0f} EUR over the cap** on estimates.",
          "- The largest remaining blocks in R1: control / safety, steel and fabrication materials, cutting "
          "group, feed. Reaching the cap needs further concrete changes (phase 2-5) and documented prices; "
          "the 10,000 and 5,000 EUR targets are studies, not demonstrated.", ""]
    L += ["## Documented public prices used (price survey 2026-11-30)", "",
          "Source file `05_bom_costing/input/price_survey_2026-11-30.csv` (78 offers, delegated web research; only "
          "rows read on the page count as documented; German prices converted from 19 % VAT; 'VAT unknown' "
          "treated as net).", "", "| Record | Net EUR | Status | Note | Source |", "|---|---|---|---|---|"]
    for k, args in RC.SURVEY_USE.items():
        p = RC.PRICES[k]
        L.append(f"| {k} | {p['eur']:,.2f} | {p['status']} | {p.get('note', '')} | {p['source'][:120]} |")
    for rx, args in RC.BASELINE_DOCUMENTED.items():
        d = RC.survey_price(*args)
        L.append(f"| baseline {rx} | {d['eur']:,.2f} | {d['status']} | {d['note']} | {d['source'][:120]} |")
    lev = sum(x[2] for x in RC.LEVERS)
    L += ["", "## Gap to the cap and further levers (estimates, NOT applied)", "",
          f"R1 purchases {r1['net']:,.0f} EUR net; to stay within the cap with the workbook reserve and compliance "
          f"assumption and the documented extraction unit, purchases must stay below about "
          f"{capn - r1['site_net']:,.0f} EUR net.", "",
          "| Lever | Change | Estimated saving net EUR | Condition / verification |", "|---|---|---|---|"]
    for k, d, e, c in RC.LEVERS:
        L.append(f"| {k} | {d} | {e:,.0f} | {c} |")
    floor = r1["net"] - lev
    floor_tot = floor * (1 + bud["inputs"]["vat_rate"]) + r1["site_net"] * (1 + bud["inputs"]["vat_rate"]) \
        + bud["recomputed"]["compliance_gross"] + bud["inputs"]["reserve_gross"]
    L += ["", f"With all levers applied (not verified): about {floor:,.0f} EUR net purchases → about "
          f"{floor_tot:,.0f} EUR gross incl. VAT, site extraction, compliance assumption and reserve: still about "
          f"{floor_tot - cap:,.0f} EUR over the {cap:,.0f} EUR cap, before any notified-body cost and the electrical "
          "supply. The 10,000 and 5,000 EUR targets would need a different scope (e.g. a used complete machine "
          "or fewer functions) and are not supported by the present evidence.", ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main() -> int:
    OUT.mkdir(exist_ok=True)
    res, bud = run()
    js = dict(budget_sha256=res["budget_sha256"],
              configs={k: dict(alternatives=v["alternatives"], totals=v["totals"]) for k, v in res["configs"].items()},
              alternatives=res["alternatives"])
    (OUT / "architecture_study.json").write_text(json.dumps(js, indent=2, default=str), encoding="utf-8")
    write_xlsx(res, bud, OUT / "architecture_study.xlsx")
    write_md(res, bud, HERE.parent / "docs" / "redesign" / "02_architecture_comparison.md")
    cap = bud["recomputed"]["purchase_capacity_net"]
    for k, v in res["configs"].items():
        t = v["totals"]
        print(f"{k:45s} net {t['net']:9,.0f}  gross {t['gross']:9,.0f}  total {t['total_gross']:9,.0f}  "
              f"margin {t['margin']:9,.0f}  (capacity net {cap:,.0f}, documented {t['documented_net']:,.0f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
