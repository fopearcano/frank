"""
FRANK - redesign (60 pallets/h, budget cap): reproducible import of the owner's budget workbook.

Input : 05_bom_costing/input/FRANK_budget_riprogettazione.xlsx (integral copy of the file supplied by
        the owner; never written by this script)
Output: 05_bom_costing/output/budget_import.json, budget_import.md

The workbook is opened twice with openpyxl: formulas (data_only=False) and cached values
(data_only=True). Openpyxl does not recalculate formulas, so every formula used here is
re-implemented below and compared with the cached value. Cells are located through their labels in
column B (schema check), not only through fixed addresses.

Classification of the imported data:
  constraint   - owner's limit (gross cap)
  assumption   - planning hypothesis (reserve, VAT rate, compliance net amount)
  derived      - computed from the above (compliance gross, net purchase capacity)
  historical   - allocation / costs of the previous project version (reference only)
  offer        - documented offers (net, VAT, coverage): empty cells = MISSING, never zero
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import pathlib

import openpyxl

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / "input" / "FRANK_budget_riprogettazione.xlsx"
OUT = HERE / "output"

# key -> (sheet, expected label in column B, value column, class)
SCALARS = {
    "cap_gross": ("Budget", "Tetto complessivo, IVA inclusa", "C", "constraint"),
    "reserve_gross": ("Budget", "Riserva imprevisti, già lorda", "C", "assumption"),
    "vat_rate": ("Budget", "IVA di riferimento per la capienza", "C", "assumption"),
    "compliance_net": ("Budget", "Ipotesi conformità e prove, netto", "C", "assumption"),
    "compliance_gross": ("Budget", "Ipotesi conformità e prove, lordo", "C", "derived"),
    "purchase_capacity_net": ("Budget", "Capienza per acquisti, al netto IVA", "C", "derived"),
    "offers_total_gross": ("Budget", "Totale offerte lorde complete", "C", "derived"),
    "offers_plus_reserve": ("Budget", "Totale offerte lorde + riserva", "C", "derived"),
    "offers_margin": ("Budget", "Margine rispetto al tetto lordo", "C", "derived"),
    "items_to_quote": ("Budget", "Voci da quotare", "C", "derived"),
    "previous_alloc_total_net": ("Budget", "Totale della precedente allocazione netta", "C", "historical"),
    "previous_total_gross": ("Budget", "Totale lordo del riferimento precedente", "C", "historical"),
    "previous_margin": ("Budget", "Margine rispetto al tetto lordo", "C", "historical"),
}
GROUP_ROWS = {   # purchase groups (rows 18-23), compliance (28), site items (33-35): label -> key
    "Telaio, ripari, tunnel, rulliere e materiali": "frame_guards_tables",
    "Gruppo taglio completo e frenatura": "cutting_group",
    "Avanzamento meccanico motorizzato": "feed",
    "Pressori e regolazione quota": "hold_down_height",
    "Quadro, azionamenti, sicurezza e cablaggi": "control_safety",
    "Raccordi aspirazione e consumabili": "extraction_consumables",
    "Percorso di conformità, prove e documentazione": "compliance_route",
    "Aspirazione esterna": "site_extraction",
    "Compressore e distribuzione aria": "site_compressed_air",
    "Adeguamento della rete elettrica": "site_electrical",
}
ATTUALE = {      # historical project cost (previous version, labour included)
    "Materiali dei componenti fabbricati": "make_material",
    "Taglio, piegatura, segatura e lavorazioni": "make_processing",
    "Rivestimento PU dei rulli": "services",
    "Fabbricazione e saldatura": "fabrication",
    "Sabbiatura e verniciatura": "painting",
    "Commerciali meccanici": "cots_mech",
    "Pneumatica": "pneumatics",
    "Elettrico e automazione": "electrical",
    "Montaggio, cablaggio e avviamento": "labour",
    "Costo diretto": "direct",
    "Contingenza applicata": "contingency_rate",
    "Riserva, arrotondata come nel report": "contingency",
    "Costo di fabbricazione": "manufacturing_cost",
    "Listino indicativo riportato nella fonte": "list_price",
    "Fascicolo rischi, tecnico e manuale": "oneoff_ce_file",
    "Prova di taglio strumentata": "oneoff_cutting_test",
    "Misura del rumore": "oneoff_noise",
    "Licenze TIA, se non già possedute": "oneoff_tia",
    "Una tantum senza organismo notificato": "oneoff_total",
    "Organismo notificato, solo se richiesto": "notified_body_conditional",
}
TOL = 1e-6


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _find_label(ws, label: str, nth: int = 1) -> int:
    rows = [c.row for c in ws["B"] if isinstance(c.value, str) and c.value.strip() == label]
    if len(rows) < nth:
        raise KeyError(f"schema check failed: label '{label}' not found in {ws.title}!B")
    return rows[nth - 1]


def _cell(wf, wv, sheet, addr) -> dict:
    f = wf[sheet][addr].value
    v = wv[sheet][addr].value
    is_formula = isinstance(f, str) and f.startswith("=")
    return dict(cell=f"{sheet}!{addr}", value=v, formula=f if is_formula else None)


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def recompute(inp: dict, groups: dict, site: dict, compliance: dict) -> dict:
    """Re-implementation of the workbook formulas (Budget sheet)."""
    out = {}
    out["compliance_gross"] = inp["compliance_net"] * (1 + inp["vat_rate"])                    # C9
    out["purchase_capacity_net"] = (inp["cap_gross"] - inp["reserve_gross"] - out["compliance_gross"]) \
        / (1 + inp["vat_rate"])                                                                 # C10
    rows = {**groups, "compliance_route": compliance, **site}
    status = {}
    for k, r in rows.items():                                                                   # F, G, I
        net, vat = _num(r["offer_net"]), _num(r["vat_pct"])
        complete = net is not None and vat is not None
        r["vat_eur"] = round(net * vat, 2) if complete else "Da quotare"
        r["offer_gross"] = net + r["vat_eur"] if complete else "Da quotare"
        r["status"] = "Quotata" if complete and r["coverage"] == "Completa" else "Da quotare"
        status[k] = r["status"]
    all_quoted = all(s == "Quotata" for s in status.values())
    out["offers_total_gross"] = sum(r["offer_gross"] for r in rows.values()) if all_quoted else "Da quotare"  # C12
    out["offers_plus_reserve"] = out["offers_total_gross"] + inp["reserve_gross"] \
        if isinstance(out["offers_total_gross"], (int, float)) else "Da quotare"                # C13
    out["offers_margin"] = inp["cap_gross"] - out["offers_plus_reserve"] \
        if isinstance(out["offers_plus_reserve"], (int, float)) else "Da quotare"               # C14
    out["items_to_quote"] = sum(1 for s in status.values() if s == "Da quotare")              # C15
    prev = sum(r["previous_net"] for r in groups.values())                                     # C24
    out["previous_alloc_total_net"] = prev
    vat_prev = prev * inp["vat_rate"]                                                           # C40
    out["previous_total_gross"] = prev + vat_prev + out["compliance_gross"] + inp["reserve_gross"]  # C44
    out["previous_margin"] = inp["cap_gross"] - out["previous_total_gross"]                    # C45
    out["previous_capacity_gap_net"] = out["purchase_capacity_net"] - prev                     # C46
    out["rows"] = rows
    return out


def import_budget(path: pathlib.Path = SRC) -> dict:
    wf = openpyxl.load_workbook(path, data_only=False, read_only=False)
    wv = openpyxl.load_workbook(path, data_only=True, read_only=False)
    if wf.sheetnames != ["Budget", "Attuale"]:
        raise KeyError(f"unexpected sheets {wf.sheetnames}")
    cells, n_formulas = {}, 0
    for ws in wf.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    n_formulas += 1
    # ---- scalars by label (the 2nd 'Margine rispetto al tetto lordo' is the historical one)
    data = {}
    seen = {}
    for key, (sheet, label, col, cls) in SCALARS.items():
        seen[label] = seen.get(label, 0) + 1
        r = _find_label(wf[sheet], label, seen[label])
        c = _cell(wf, wv, sheet, f"{col}{r}")
        c.update(label=label, cls=cls)
        data[key] = c
    inp = {k: data[k]["value"] for k in ("cap_gross", "reserve_gross", "vat_rate", "compliance_net")}
    for k, v in inp.items():
        if _num(v) is None:
            raise ValueError(f"input {k} is not a number: {v!r}")
    # ---- offer rows
    groups, site, compliance = {}, {}, None
    ws, wsv = wf["Budget"], wv["Budget"]
    for label, key in GROUP_ROWS.items():
        r = _find_label(ws, label)
        row = dict(label=label, row=r, previous_net=wsv[f"C{r}"].value,
                   offer_net=wsv[f"D{r}"].value, vat_pct=wsv[f"E{r}"].value, coverage=wsv[f"H{r}"].value,
                   cached_vat_eur=wsv[f"F{r}"].value, cached_offer_gross=wsv[f"G{r}"].value,
                   cached_status=wsv[f"I{r}"].value, note=wsv[f"K{r}"].value)
        row["data_state"] = "offer" if _num(row["offer_net"]) is not None else "MISSING"
        if key.startswith("site_"):
            row["previous_net"] = None
            site[key] = row
        elif key == "compliance_route":
            row["assumption_net"] = row.pop("previous_net")
            compliance = row
        else:
            groups[key] = row
    rec = recompute(inp, groups, site, compliance)
    # ---- compare recomputation with cached values
    checks = []

    def cmp(name, cached, mine):
        if isinstance(cached, (int, float)) and isinstance(mine, (int, float)):
            ok = math.isclose(cached, mine, rel_tol=0, abs_tol=TOL * max(1.0, abs(cached)))
        else:
            ok = cached == mine
        checks.append(dict(item=name, cached=cached, recomputed=mine, ok=ok))

    for k in ("compliance_gross", "purchase_capacity_net", "offers_total_gross", "offers_plus_reserve",
              "offers_margin", "items_to_quote", "previous_alloc_total_net", "previous_total_gross",
              "previous_margin"):
        cmp(f"{data[k]['cell']} {k}", data[k]["value"], rec[k])
    for k, r in rec["rows"].items():
        cmp(f"Budget!F{r['row']} vat_eur {k}", r["cached_vat_eur"], r["vat_eur"])
        cmp(f"Budget!G{r['row']} offer_gross {k}", r["cached_offer_gross"], r["offer_gross"])
        cmp(f"Budget!I{r['row']} status {k}", r["cached_status"], r["status"])
    r46 = _find_label(ws, "Differenza sulla capienza acquisti netti")
    cmp(f"Budget!C{r46} previous_capacity_gap_net", wsv[f"C{r46}"].value, rec["previous_capacity_gap_net"])
    # ---- historical sheet
    wa, wav = wf["Attuale"], wv["Attuale"]
    hist = {}
    for label, key in ATTUALE.items():
        r = _find_label(wa, label)
        hist[key] = dict(cell=f"Attuale!C{r}", value=wav[f"C{r}"].value,
                         formula=wa[f"C{r}"].value if str(wa[f"C{r}"].value).startswith("=") else None)
    direct = sum(hist[k]["value"] for k in ("make_material", "make_processing", "services", "fabrication",
                                            "painting", "cots_mech", "pneumatics", "electrical", "labour"))
    cmp("Attuale direct (sum)", hist["direct"]["value"], direct)
    cont = round(direct * hist["contingency_rate"]["value"])
    cmp("Attuale contingency (rounded)", hist["contingency"]["value"], cont)
    cmp("Attuale manufacturing cost", hist["manufacturing_cost"]["value"], direct + cont)
    # ---- cross-check of the historical sheet against this repository (Phase 5 results)
    repo = json.loads((HERE / "output" / "bom_results.json").read_text()) \
        if (HERE / "output" / "bom_results.json").exists() else None
    if repo:
        cmp("Attuale direct vs repo bom_results.json", hist["direct"]["value"], repo["direct"])
        cmp("Attuale manufacturing cost vs repo", hist["manufacturing_cost"]["value"], repo["manufacturing_cost"])
    missing = [r["label"] for r in list(groups.values()) + [compliance] + list(site.values())
               if r["data_state"] == "MISSING"]
    return dict(
        provenance=dict(file=path.name, path=str(path.relative_to(HERE.parent)), sha256=sha256(path),
                        bytes=path.stat().st_size, sheets=wf.sheetnames, formulas=n_formulas,
                        workbook_created=str(wf.properties.created), workbook_modified=str(wf.properties.modified),
                        imported_at=dt.datetime.now().isoformat(timespec="seconds"),
                        method="openpyxl formulas + cached values, recomputed in budget_import.recompute"),
        scalars=data, inputs=inp, recomputed={k: v for k, v in rec.items() if k != "rows"},
        groups=groups, compliance=compliance, site=site, historical=hist, checks=checks,
        all_checks_ok=all(c["ok"] for c in checks), missing_offers=missing)


def write_md(res: dict, path: pathlib.Path) -> None:
    p, i, r = res["provenance"], res["inputs"], res["recomputed"]
    L = ["# Budget workbook import (generated by `05_bom_costing/budget_import.py`)", "",
         f"- File `{p['path']}`, sha256 `{p['sha256']}`, {p['bytes']} bytes, sheets {p['sheets']}, "
         f"{p['formulas']} formulas; workbook created {p['workbook_created']}; imported {p['imported_at']}.",
         f"- Method: {p['method']}.",
         f"- Recomputation vs cached values: **{'all ' + str(len(res['checks'])) + ' checks OK' if res['all_checks_ok'] else 'MISMATCH'}**.",
         "", "## Constraints, assumptions, derived values", "",
         "| Key | Cell | Value | Class | Formula |", "|---|---|---|---|---|"]
    for k, d in res["scalars"].items():
        L.append(f"| {k} | {d['cell']} | {d['value']} | {d['cls']} | {d['formula'] or ''} |")
    L += ["", "## Purchase groups, compliance and site items", "",
          "| Row | Item | Previous net (historical) | Offer net | VAT | Coverage | State |", "|---|---|---|---|---|---|---|"]
    rows = list(res["groups"].values()) + [res["compliance"]] + list(res["site"].values())
    for x in rows:
        prev = x.get("previous_net", x.get("assumption_net"))
        L.append(f"| {x['row']} | {x['label']} | {prev if prev is not None else '-'} | "
                 f"{x['offer_net'] if x['offer_net'] is not None else 'MISSING'} | {x['vat_pct']} | "
                 f"{x['coverage'] or 'MISSING'} | {x['data_state']} |")
    L += ["", "## Reading of the budget", "",
          f"- Gross cap {i['cap_gross']:,.0f} EUR incl. VAT; reserve {i['reserve_gross']:,.0f} EUR (already gross); "
          f"compliance/tests **assumption** {i['compliance_net']:,.0f} EUR net = {r['compliance_gross']:,.2f} EUR gross "
          "(arithmetic hypothesis, not a quote).",
          f"- Net purchase capacity {r['purchase_capacity_net']:,.2f} EUR = (cap - reserve - compliance gross) / "
          f"(1 + VAT): a **capacity**, not a demonstrated bill of materials; it also has to cover site items "
          "(extraction, compressed air, electrical supply) if they are needed.",
          f"- Previous allocation {r['previous_alloc_total_net']:,.0f} EUR net -> {r['previous_total_gross']:,.0f} EUR "
          f"gross with VAT, compliance assumption and reserve: margin {r['previous_margin']:,.0f} EUR (over the cap). "
          "It is a historical reference, not offers: it is not scaled down.",
          f"- Offers: {len(res['missing_offers'])} of {len(rows)} rows MISSING ('Da quotare'): no total can be declared.",
          f"- Historical sheet 'Attuale' = repository Phase 5 (direct {res['historical']['direct']['value']:,} EUR, "
          f"manufacturing cost {res['historical']['manufacturing_cost']['value']:,} EUR, labour included, VAT excluded).",
          "", "## Recomputation checks", "", "| Item | Cached | Recomputed | OK |", "|---|---|---|---|"]
    for c in res["checks"]:
        L.append(f"| {c['item']} | {c['cached']} | {c['recomputed']} | {'yes' if c['ok'] else 'NO'} |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main() -> int:
    OUT.mkdir(exist_ok=True)
    res = import_budget()
    (OUT / "budget_import.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    write_md(res, OUT / "budget_import.md")
    print(f"sha256 {res['provenance']['sha256']}; checks {sum(c['ok'] for c in res['checks'])}/{len(res['checks'])} OK; "
          f"capacity {res['recomputed']['purchase_capacity_net']:.2f} EUR net; missing offers {len(res['missing_offers'])}")
    return 0 if res["all_checks_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
