"""
Process basis and manual-handling check for FRANK (option A: manual machine).

The line rate is limited by manual handling, not by the saw. This section
states the operating cycle and flags the manual-handling requirements that
feed the layout (Phase 2) and the risk assessment (06_ce_documentation,
EN 1005-2 / ISO 11228-1 / ISO 11228-2).
"""
from __future__ import annotations

from frank_inputs import CAPACITY_MARGIN, DESIGN_LOAD_CASES, PROCESS, TARGET_PPH


def handling_method(mass: float) -> str:
    if mass <= PROCESS.reference_mass:
        return "slide on roller tables, no lifting from the floor; flip on a turnover aid"
    if mass <= 1.6 * PROCESS.reference_mass:
        return "slide only (never lift); turnover aid mandatory"
    return "mechanical aid mandatory (lift table / vacuum lifter + turnover device) or 2 persons"


def run(rep, res) -> None:
    t_cycle = 3600.0 / TARGET_PPH
    moves_min = PROCESS.handling_moves_per_pallet * TARGET_PPH / 60.0
    rep.h2("0. Process basis and manual handling")
    rep.p(f"Owner decision (2026-11-29): manual machine, **max {TARGET_PPH:.0f} pallets/h**, "
          f"{PROCESS.passes_per_pallet} passes per pallet (top deck with the pallet upside down, "
          f"then bottom deck after flipping). Crew {PROCESS.operators} operators: infeed (load, "
          "flip, re-feed) and outfeed (board and block sorting). Market reference for manual "
          "band-saw dismantlers: 50-75 pallets/h with one operator, 60-90 pallets/h with two.")
    rep.table(["Item", "Value"], [
        ["Pallet cycle at target rate", f"{t_cycle:.1f} s"],
        ["Pass cycle (2 passes)", f"{t_cycle/PROCESS.passes_per_pallet:.1f} s"],
        ["Infeed handling moves", f"{moves_min:.1f} /min ({PROCESS.handling_moves_per_pallet} per pallet)"],
        ["Required saw capacity", f"{TARGET_PPH:.0f} x {CAPACITY_MARGIN} = "
                                  f"{TARGET_PPH*CAPACITY_MARGIN:.1f} pallets/h"],
        ["Roller-table working height", f"{PROCESS.working_height*1e3:.0f} mm"],
    ])
    rep.table(["DLC", "Pallet mass [kg]", f"Mass / reference {PROCESS.reference_mass:.0f} kg",
               "Handling requirement"],
              [[p.key, p.mass, p.mass / PROCESS.reference_mass, handling_method(p.mass)]
               for p in DESIGN_LOAD_CASES])
    rep.bullets([
        f"At {moves_min:.1f} moves/min over a shift the recommended mass for lifting falls well "
        "below the 25 kg reference: pallets must be slid, not lifted (roller tables at infeed and "
        "on the frame-return path, turnover aid between the passes).",
        "Formal assessment (EN 1005-2 / ISO 11228-1/-2) belongs to the risk assessment in "
        "06_ce_documentation.",
    ])
    res["process"] = dict(target_pph=TARGET_PPH, pallet_cycle=t_cycle, moves_per_min=moves_min,
                          operators=PROCESS.operators, capacity_required=TARGET_PPH * CAPACITY_MARGIN)
