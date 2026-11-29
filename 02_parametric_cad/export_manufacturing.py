"""
FRANK - Phase 2b manufacturing exports and structural checks.

  output/dxf/<category>/<pn>.dxf     flat patterns (laser / press brake), profiles (turned, machined)
  output/dxf/_nest_<mat>_t<t>.dxf    all flats of one material/thickness side by side, with quantities
  output/manufacturing/parts_list.csv|xlsx   make parts, weld cut list, sheet usage, COTS (layout level)
"""
from __future__ import annotations

import math
import pathlib
from collections import OrderedDict, defaultdict

import ezdxf
import pandas as pd

from layout_params import FI, L, RES
from parts_lib import NEST_UTILISATION, SHEET, Bent, Member, Plate, Tray, Turned, _new_doc, _notes

STOCK_BAR = 6000.0    # mm, structural section stock length
SAW_KERF = 3.0        # mm


def collect(subs) -> "OrderedDict[str, dict]":
    """Group placed make parts by part number."""
    out: OrderedDict = OrderedDict()
    for sa in subs:
        for p in sa.parts:
            if p.spec is None:
                continue
            e = out.setdefault(p.spec.pn, dict(spec=p.spec, qty=0, groups=set()))
            e["qty"] += 1
            e["groups"].add(sa.name)
    return OrderedDict(sorted(out.items()))


def write_dxf(parts, out_dir: pathlib.Path) -> list:
    written = []
    for pn, e in parts.items():
        spec = e["spec"]
        if isinstance(spec, Member):
            continue
        d = out_dir / spec.category
        d.mkdir(parents=True, exist_ok=True)
        spec.write_dxf(d / f"{pn}.dxf", qty=e["qty"])
        written.append(f"dxf/{spec.category}/{pn}.dxf")
    # nesting overviews per material / thickness (flat parts only)
    groups = defaultdict(list)
    for pn, e in parts.items():
        s = e["spec"]
        if isinstance(s, (Plate, Bent, Tray)) and s.category in ("laser", "press_brake"):
            groups[(s.material, s.t)].append((pn, e))
    for (mat, t), items in groups.items():
        doc = _new_doc()
        msp = doc.modelspace()
        x = 0.0
        for pn, e in items:
            s = e["spec"]
            w, h = s.flat_size
            s.draw(msp, x, 0.0)
            _notes(msp, s, x, -30, e["qty"])
            x += w + 80
        name = f"_nest_{mat}_t{t:g}.dxf"
        doc.saveas(out_dir / name)
        written.append(f"dxf/{name}")
    return written


def _ffd_bars(lengths) -> int:
    """First-fit decreasing on STOCK_BAR bars."""
    bars = []
    for ln in sorted(lengths, reverse=True):
        if ln > STOCK_BAR:
            bars.append(0.0)        # oversize: special length ordered
            continue
        for i, used in enumerate(bars):
            if used and used + ln + SAW_KERF <= STOCK_BAR:
                bars[i] += ln + SAW_KERF
                break
        else:
            bars.append(ln + SAW_KERF)
    return len(bars)


def tables(parts, subs):
    make_rows, cut_rows, turned_rows = [], [], []
    for pn, e in parts.items():
        s, q = e["spec"], e["qty"]
        groups = ", ".join(sorted(e["groups"]))
        if isinstance(s, Member):
            cut_rows.append(dict(pn=pn, name=s.name, profile=s.profile, material=s.material,
                                 length_mm=round(s.length, 1), ends=s.ends, qty=q,
                                 kg_each=round(s.mass, 2), kg_total=round(s.mass * q, 1), used_in=groups))
        elif isinstance(s, Turned):
            turned_rows.append(dict(pn=pn, name=s.name, material=s.material, size=s.size_text(), qty=q,
                                    kg_each=round(s.mass, 2), kg_total=round(s.mass * q, 1),
                                    features=s.features, used_in=groups))
        else:
            w, h = s.flat_size
            make_rows.append(dict(pn=pn, name=s.name, category=s.category, material=s.material,
                                  thickness_mm=s.t, flat_mm=f"{w:.1f} x {h:.1f}", qty=q,
                                  bends=s.bends, cut_length_m=round(s.cut_length / 1000, 2),
                                  pierces=s.pierces, kg_each=round(s.mass, 2), kg_total=round(s.mass * q, 1),
                                  used_in=groups))
    make = pd.DataFrame(make_rows)
    cut = pd.DataFrame(cut_rows)
    turned = pd.DataFrame(turned_rows)
    # sheet usage per material / thickness (laser + press brake)
    usage = []
    flat = make[make["category"].isin(["laser", "press_brake"])] if len(make) else make
    for (mat, t), g in flat.groupby(["material", "thickness_mm"]):
        area = sum(parts[p]["spec"].area * parts[p]["qty"] for p in g["pn"])
        sheets = area / (SHEET[0] * SHEET[1] * NEST_UTILISATION)
        usage.append(dict(material=mat, thickness_mm=t, parts=int(g["qty"].sum()),
                          net_area_m2=round(area / 1e6, 2), sheets_3000x1500=math.ceil(sheets),
                          cut_length_m=round((g["cut_length_m"] * g["qty"]).sum(), 1),
                          pierces=int((g["pierces"] * g["qty"]).sum()),
                          kg=round((g["kg_total"]).sum(), 1)))
    usage = pd.DataFrame(usage)
    # stock bars per profile
    bars = []
    if len(cut):
        for prof, g in cut.groupby("profile"):
            lengths = [ln for ln, q in zip(g["length_mm"], g["qty"]) for _ in range(int(q))]
            bars.append(dict(profile=prof, pieces=len(lengths), total_m=round(sum(lengths) / 1000, 2),
                             bars_6m=_ffd_bars(lengths), kg=round(g["kg_total"].sum(), 1)))
    bars = pd.DataFrame(bars)
    # COTS (layout level, grouped by label without position suffixes)
    cots = defaultdict(lambda: [0, 0.0, set()])
    for sa in subs:
        for p in sa.parts:
            if p.spec is None and not p.make:
                key = _cots_key(p.label)
                cots[key][0] += 1
                cots[key][1] += p.mass
                cots[key][2].add(sa.name)
    cots_df = pd.DataFrame([dict(item=k, qty=v[0], kg_total=round(v[1], 1), used_in=", ".join(sorted(v[2])))
                            for k, v in sorted(cots.items())])
    return make, cut, turned, usage, bars, cots_df


def _cots_key(label: str) -> str:
    parts = label.split("_")
    keep = []
    for t in parts:
        if t in ("L", "R") or t.lstrip("+-").replace(".", "").isdigit():
            continue
        keep.append(t)
    return "_".join(keep)


def write_tables(dfs, out_dir: pathlib.Path) -> list:
    out_dir.mkdir(parents=True, exist_ok=True)
    names = ["make_parts", "weld_cut_list", "turned_parts", "sheet_usage", "stock_bars", "cots_layout"]
    with pd.ExcelWriter(out_dir / "parts_list.xlsx", engine="openpyxl") as xw:
        for n, df in zip(names, dfs):
            df.to_excel(xw, sheet_name=n, index=False)
            ws = xw.sheets[n]
            for col in ws.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(60, max(10, width + 2))
            ws.freeze_panes = "A2"
    for n, df in zip(names, dfs):
        df.to_csv(out_dir / f"{n}.csv", index=False)
    return ["manufacturing/parts_list.xlsx"] + [f"manufacturing/{n}.csv" for n in names]


# ============================================================================ structural checks
E_STEEL = 210000.0
ALLOW = {"S355J2": 0.6 * 355, "S355J2H": 0.6 * 355, "S235JR": 0.6 * 235, "C45": 0.6 * 430}


def _ss_beam(L_span, loads, q=0.0, EI=1.0, n=400):
    """Simply supported beam: point loads [(a, P)], uniform q -> (M_max, delta_max)."""
    xs = [L_span * i / n for i in range(n + 1)]
    Ra = sum(P * (L_span - a) / L_span for a, P in loads) + q * L_span / 2
    mmax, dmax = 0.0, 0.0
    for x in xs:
        m = Ra * x - sum(P * (x - a) for a, P in loads if x > a) - q * x * x / 2
        d = q * x * (L_span ** 3 - 2 * L_span * x ** 2 + x ** 3) / (24 * EI)
        for a, P in loads:
            b = L_span - a
            if x <= a:
                d += P * b * x * (L_span ** 2 - b ** 2 - x ** 2) / (6 * EI * L_span)
            else:
                d += P * a * (L_span - x) * (L_span ** 2 - a ** 2 - (L_span - x) ** 2) / (6 * EI * L_span)
        mmax, dmax = max(mmax, abs(m)), max(dmax, abs(d))
    return mmax, dmax


def _rhs_props(b, h, t):
    """Bending about the axis parallel to b (height h): A, I, W."""
    A = b * h - (b - 2 * t) * (h - 2 * t)
    I = (b * h ** 3 - (b - 2 * t) * (h - 2 * t) ** 3) / 12
    return A, I, I / (h / 2)


def structural_checks(tension_geom: dict) -> list:
    rows = []
    pn = RES["pneumatics"]
    f_cyl = pn["tensioner"]["f_cyl_max"]
    f_carr = RES["blade"]["34x1.1"]["carriage_force_max"]
    # 1 tension lever: 2 plates 15 x 80, net section at the rod-pin hole
    t, b, d = 15.0, 80.0, 20.5
    arm = tension_geom["z_rod"] - tension_geom["z_cyl"]
    M = f_cyl * arm
    W = 2 * t * (b ** 3 - d ** 3) / 12 / (b / 2)
    s = M / W
    rows.append(("Tension lever TN-01 (2 x 15 x 80, S355), net section at rod pin", f"{s:.0f} MPa",
                 f"{ALLOW['S355J2']:.0f} MPa", s <= ALLOW["S355J2"]))
    # 2 pivot pin Ø25 double shear + bearing on 12 mm lugs
    R = f_carr - f_cyl
    tau = R / (2 * math.pi * 25 ** 2 / 4)
    rows.append(("Lever pivot pin TN-03 Ø25 C45, double shear", f"{tau:.0f} MPa", f"{0.6 * ALLOW['C45']:.0f} MPa",
                 tau <= 0.6 * ALLOW["C45"]))
    p_b = R / (2 * 12 * 25)
    rows.append(("Pivot lugs TN-02 (2 x 12 mm), bearing pressure", f"{p_b:.0f} MPa", "150 MPa", p_b <= 150))
    # 3 head beam: eccentric compression from the blade tension
    A, I, Wb = _rhs_props(L.head_beam_x[1] - L.head_beam_x[0], L.head_beam_h, 8)
    e = L.z_wheel - sum(L.head_beam_z) / 2
    s = f_carr / A + f_carr * e / Wb
    rows.append((f"Head beam HS-01 (RHS 200x120x8): N = {f_carr/1e3:.1f} kN at e = {e:.0f} mm",
                 f"{s:.0f} MPa", f"{ALLOW['S355J2H']:.0f} MPa", s <= ALLOW["S355J2H"]))
    # 4 conveyor channel between the jack cross members (hold-down + pallets + bed weight)
    fl, hc, web, tf = L.channel
    I_ch = (fl * hc ** 3 - (fl - web) * (hc - 2 * tf) ** 3) / 12
    W_ch = I_ch / (hc / 2)
    f_roll = pn["hold_down"]["roller_force_max"] / 2          # per channel
    q = (FI.BED.bed_mass + FI.FEED.pallets_on_conveyor * FI.DLC_C.mass) * FI.G / 2 / (L.sprocket_cd - 180)
    M, dl, span = 0.0, 0.0, 0.0
    for xa, xb in zip(L.jack_x[:-1], L.jack_x[1:]):        # each span simply supported (conservative)
        loads = [(x - xa, f_roll) for x in L.roller_x if xa < x < xb]
        m_, d_ = _ss_beam(xb - xa, loads, q, E_STEEL * I_ch)
        M, dl, span = max(M, m_), max(dl, d_), max(span, xb - xa)
    rows.append((f"Chain channel CB-01 (UPN 160), {len(L.jack_x)} jack supports, max span {span:.0f} mm, bending",
                 f"{M / W_ch:.0f} MPa", f"{ALLOW['S235JR']:.0f} MPa", M / W_ch <= ALLOW["S235JR"]))
    rows.append(("Chain channel deflection near the cut (cut-height accuracy)", f"{dl:.2f} mm", "0.50 mm",
                 dl <= 0.5))
    # 5 jack screw buckling (fixed-free)
    d3 = FI.BED.screw_core_d * 1e3
    Ls = (L.z_bed_nom - L.chain_h - L.uhmw_t - L.channel[1] + 70 - 12) - (L.base_tube[1] + 15 + L.jack_body[2])
    Pcr = math.pi ** 2 * E_STEEL * math.pi * d3 ** 4 / 64 / (2 * Ls) ** 2
    load = RES["bed_adjust"]["jack_load"]
    rows.append((f"Jack screw Tr30x6 buckling (fixed-free, L = {Ls:.0f} mm)", f"SF {Pcr / load:.1f}", "SF >= 3",
                 Pcr / load >= 3))
    # 6 hold-down portal beam: cylinder reactions (upwards) at the roller positions
    A, I, Wb = _rhs_props(40, 80, 4)
    span = L.portal_post_x[1] - L.portal_post_x[0]
    f_c = pn["hold_down"]["roller_force_max"] / 2
    loads = [(x - L.portal_post_x[0], f_c) for x in L.roller_x]
    M, dl = _ss_beam(span, loads, 0.0, E_STEEL * I)
    rows.append((f"Portal beam HD-07 (RHS 80x40x4) span {span:.0f} mm, bending", f"{M / Wb:.0f} MPa",
                 f"{ALLOW['S355J2H']:.0f} MPa", M / Wb <= ALLOW["S355J2H"]))
    rows.append(("Portal beam deflection (hold-down force constancy)", f"{dl:.1f} mm", "5 mm", dl <= 5))
    return rows
