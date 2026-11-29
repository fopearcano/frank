"""
Parametric block-pallet model for FRANK.

Builds nail maps and the cut-line engagement profiles seen by the blade:
  * wood_chord(s): length of wood (along Y) inside the kerf at feed position s
  * nail_chord(s): sum of nail-section chords (along Y) at feed position s
The blade cutting edge is a straight line along Y advancing in X.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from frank_inputs import (MC_QUANTILE, MC_SAMPLES, MC_SEED, NAIL_SCATTER_SIGMA,
                          PROFILE_DS, PalletSpec)

NAIL_INSET_X = 0.025   # nail distance from board edge along X [m]
NAIL_INSET_Y = 0.030   # nail distance from stringer edge along Y [m]
PLANES = ("top", "bottom")
EDGE_MARGIN = 0.010    # profile margin before/after the pallet [m]


def _spread(widths, total):
    """Place members with end members flush to the pallet edges, equal gaps."""
    n = len(widths)
    gap = 0.0 if n == 1 else (total - sum(widths)) / (n - 1)
    if gap < 0:
        raise ValueError("members do not fit in the pallet dimension")
    spans, x = [], 0.0
    for w in widths:
        spans.append((x, x + w))
        x += w + gap
    return spans


def deck_board_spans(p: PalletSpec):
    return _spread(p.deck_boards_x, p.length_x)


def stringer_spans(p: PalletSpec):
    return _spread((p.stringer_width,) * p.stringer_lines, p.span_y)


def block_row_spans(p: PalletSpec):
    return _spread(p.block_rows_x, p.length_x)


def _crossing_pattern(x0, x1, y0, y1, n, pattern):
    xa, xb = x0 + NAIL_INSET_X, x1 - NAIL_INSET_X
    ya, yb = y0 + NAIL_INSET_Y, y1 - NAIL_INSET_Y
    xc, yc = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    if pattern == "diagonal" or (pattern == "dice" and n <= 3):
        return list(zip(np.linspace(xa, xb, n), np.linspace(ya, yb, n)))
    if pattern == "row":
        return list(zip(np.full(n, xc), np.linspace(ya, yb, n)))
    if pattern == "dice":
        pts = [(xa, ya), (xa, yb), (xb, ya), (xb, yb)][:n]
        pts += [(xc, yc)] * (n - len(pts))
        return pts
    raise ValueError(f"unknown nail pattern {pattern!r}")


def nail_map(p: PalletSpec, plane: str) -> np.ndarray:
    """Nail coordinates (N, 2) [x, y] crossing the given cutting plane."""
    pts = []
    if plane == "top":
        for (x0, x1), n in zip(deck_board_spans(p), p.nails_per_crossing):
            for y0, y1 in stringer_spans(p):
                pts += _crossing_pattern(x0, x1, y0, y1, n, p.top_pattern)
    elif plane == "bottom":
        for (x0, x1), n in zip(block_row_spans(p), p.nails_per_block):
            for y0, y1 in stringer_spans(p):
                pts += _crossing_pattern(x0, x1, y0, y1, n, "dice")
    else:
        raise ValueError(plane)
    return np.asarray(pts, dtype=float)


def wood_chord(p: PalletSpec, plane: str, s: np.ndarray) -> np.ndarray:
    """Wood length in the kerf along Y. Kerf sits fully in stringer boards (top
    pass, which run the full pallet length) or in the blocks (bottom pass)."""
    full = p.stringer_lines * p.stringer_width
    if plane == "top":
        return np.where((s >= 0.0) & (s <= p.length_x), full, 0.0)
    out = np.zeros_like(s)
    for x0, x1 in block_row_spans(p):
        out += np.where((s >= x0) & (s <= x1), full, 0.0)
    return out


def nail_chord_sum(x_nails: np.ndarray, r: float, s: np.ndarray) -> np.ndarray:
    """Sum over nails of the circular-section chord 2*sqrt(r^2-(s-x)^2) on a uniform grid."""
    ds, s0, n = s[1] - s[0], s[0], len(s)
    out = np.zeros_like(s)
    for xi in x_nails:
        i0 = max(0, int(np.floor((xi - r - s0) / ds)))
        i1 = min(n, int(np.ceil((xi + r - s0) / ds)) + 1)
        d = s[i0:i1] - xi
        out[i0:i1] += 2.0 * np.sqrt(np.clip(r * r - d * d, 0.0, None))
    return out


def cut_grid(p: PalletSpec, ds: float = PROFILE_DS) -> np.ndarray:
    n = int(round((p.length_x + 2 * EDGE_MARGIN) / ds)) + 1
    return -EDGE_MARGIN + ds * np.arange(n)


@dataclass
class CutProfile:
    pallet: PalletSpec
    plane: str
    s: np.ndarray
    wood_chord: np.ndarray
    nail_chord: np.ndarray

    @property
    def ds(self) -> float:
        return float(self.s[1] - self.s[0])

    def window_mean(self, arr: np.ndarray) -> float:
        """Mean over the cut window [0, length_x] of an engagement profile."""
        return float(arr.sum() * self.ds / self.pallet.length_x)

    @property
    def wood_chord_mean(self) -> float:
        return self.window_mean(self.wood_chord)

    @property
    def nail_chord_mean(self) -> float:
        return self.window_mean(self.nail_chord)

    def truncated(self, s_end: float) -> "CutProfile":
        m = self.s <= s_end
        return replace(self, s=self.s[m], wood_chord=self.wood_chord[m],
                       nail_chord=self.nail_chord[m])


@dataclass
class PassGeometry:
    pallet: PalletSpec
    plane: str
    n_nails: int
    nominal: CutProfile        # nominal nail positions
    design: CutProfile         # Monte Carlo sample at MC_QUANTILE of the peak nail chord
    peak_nominal: float        # [m] peak nail-chord sum, nominal positions
    peak_p50: float
    peak_design: float
    wood_contact_area: float   # [m^2] wood area swept by the kerf

    @property
    def key(self) -> str:
        return f"{self.pallet.key}/{self.plane}"


def build_pass_geometry(p: PalletSpec, plane: str) -> PassGeometry:
    s = cut_grid(p)
    nails = nail_map(p, plane)
    r = p.nail.d / 2.0
    wc = wood_chord(p, plane, s)
    nominal_nc = nail_chord_sum(nails[:, 0], r, s)
    nominal = CutProfile(p, plane, s, wc, nominal_nc)

    rng = np.random.default_rng(MC_SEED)
    samples, peaks = [], []
    for _ in range(MC_SAMPLES):
        x = nails[:, 0] + rng.normal(0.0, NAIL_SCATTER_SIGMA, len(nails))
        nc = nail_chord_sum(x, r, s)
        samples.append(nc)
        peaks.append(nc.max())
    peaks = np.asarray(peaks)
    order = np.argsort(peaks)
    idx = order[min(len(order) - 1, int(round(MC_QUANTILE * (len(order) - 1))))]
    design = CutProfile(p, plane, s, wc, samples[idx])
    return PassGeometry(
        pallet=p, plane=plane, n_nails=len(nails), nominal=nominal, design=design,
        peak_nominal=float(nominal_nc.max()), peak_p50=float(np.median(peaks)),
        peak_design=float(peaks[idx]), wood_contact_area=float(wc.sum() * nominal.ds))
