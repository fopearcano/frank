"""
Pallet component separation check (redesign audit).

Topology model of a block pallet built from the same geometry as pallet_model (deck boards,
stringer-board lines, block rows, nail patterns). Components are graph nodes, nails are edges:
  top-plane nail at a deck-board / stringer crossing joins  T_i - S_j  and, when the nail lies over
  a block, also S_j - B_rj (the shank continues through the stringer board into the block);
  bottom-plane nail joins D_r - B_rj (bottom deck board under block row r).
A pass severs the nails crossing its cut plane (the kerf lies in the stringer board / block just
above the deck board):
  'top'  : T | S interface (pallet upside down)        -> removes T-S links
  'bottom': D | B interface (pallet flipped)           -> removes D-B links
  'core' : S | B interface (stringer-block stick laid stringer down, optional 3rd pass)
          -> removes S-B links
After each sequence the connected components (union-find) give the pieces that leave the machine.
"""
from __future__ import annotations

from frank_inputs import DESIGN_LOAD_CASES, PalletSpec
from pallet_model import block_row_spans, deck_board_spans, nail_map, stringer_spans

SEQUENCES = {"2 passes (top, bottom)": ("top", "bottom"),
             "3 passes (top, bottom, core)": ("top", "bottom", "core")}


def _in(v, span):
    return span[0] - 1e-9 <= v <= span[1] + 1e-9


def topology(p: PalletSpec) -> dict:
    """Nodes and nail links of pallet p."""
    tb, st, br = deck_board_spans(p), stringer_spans(p), block_row_spans(p)
    nodes = ([f"T{i+1}" for i in range(len(tb))] + [f"S{j+1}" for j in range(len(st))]
             + [f"B{r+1}{j+1}" for r in range(len(br)) for j in range(len(st))]
             + [f"D{r+1}" for r in range(len(br))])
    links = []              # (a, b, plane)
    for x, y in nail_map(p, "top"):
        i = next(k for k, s in enumerate(tb) if _in(x, s))
        j = next(k for k, s in enumerate(st) if _in(y, s))
        links.append((f"T{i+1}", f"S{j+1}", "top"))
        r = next((k for k, s in enumerate(br) if _in(x, s)), None)
        if r is not None:
            links.append((f"S{j+1}", f"B{r+1}{j+1}", "core"))
    for x, y in nail_map(p, "bottom"):
        r = next(k for k, s in enumerate(br) if _in(x, s))
        j = next(k for k, s in enumerate(st) if _in(y, s))
        links.append((f"D{r+1}", f"B{r+1}{j+1}", "bottom"))
    return dict(nodes=nodes, links=links)


def pieces(topo: dict, cuts) -> list[list[str]]:
    parent = {n: n for n in topo["nodes"]}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b, plane in topo["links"]:
        if plane not in cuts:
            parent[find(a)] = find(b)
    groups = {}
    for n in topo["nodes"]:
        groups.setdefault(find(n), []).append(n)
    return sorted((sorted(g) for g in groups.values()), key=lambda g: (len(g), g))


def run(rep, res) -> None:
    rep.h2("7. Pallet component separation (redesign audit)")
    rep.p("Topology check (`calc_separation.py`): components = top deck boards T, stringer boards S, "
          "blocks B, bottom deck boards D; nails from the pallet model. Each pass severs the nails of "
          "its cut plane only; the nail shanks that continue from the stringer board into the blocks "
          "keep S and B joined until a cut at the S | B interface.")
    out = {}
    rows = []
    for p in DESIGN_LOAD_CASES:
        topo = topology(p)
        n_t = sum(1 for n in topo["nodes"] if n[0] == "T")
        n_d = sum(1 for n in topo["nodes"] if n[0] == "D")
        stubs = {n: 0 for n in topo["nodes"] if n[0] in "TD"}
        for a, b, plane in topo["links"]:
            if plane in ("top", "bottom"):
                stubs[a] += 1
        out[p.key] = {"components": len(topo["nodes"]), "nails_top": sum(1 for x in topo["links"] if x[2] == "top"),
                      "nails_bottom": sum(1 for x in topo["links"] if x[2] == "bottom")}
        for name, seq in SEQUENCES.items():
            pcs = pieces(topo, seq)
            single = [g[0] for g in pcs if len(g) == 1]
            multi = [g for g in pcs if len(g) > 1]
            boards_free = sum(1 for s in single if s[0] in "TD")
            out[p.key][name] = dict(pieces=len(pcs), separated=single, joined=multi,
                                    deck_boards_free=boards_free, deck_boards_total=n_t + n_d,
                                    all_separated=not multi)
            rows.append([p.key, name, len(topo["nodes"]), len(pcs), f"{boards_free}/{n_t + n_d}",
                         "; ".join("+".join(g) for g in multi) or "none"])
        out[p.key]["nail_stubs_per_deck_board"] = stubs
    rep.table(["DLC", "Sequence", "Components", "Pieces out", "Deck boards free", "Still joined"], rows)
    rep.bullets([
        "Two passes free every deck board (top and bottom) but leave one stringer-block stick per "
        "stringer line (stringer board + its blocks joined by the top-deck nail shanks).",
        "Full separation of stringer boards and blocks needs a third cut at the stringer | block "
        "interface (or another operation); it adds handling per pallet and must be counted in the "
        "line throughput.",
        "Recovered deck boards keep the nail stubs cut flush with the kerf (count per board in the "
        "results); the kerf lies in the stringer board / block, so the boards themselves are not scored.",
    ])
    res["separation"] = out
