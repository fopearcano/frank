"""Handling equipment (roller tables, turnover envelope), cabinet and reference pallets."""
from __future__ import annotations

from cad_lib import SubAssembly, box, cyl_y, hollow_box, rhs_x, rhs_y, rhs_z
from parts_lib import rhs_member
from layout_params import FI, L
from pallet_model import block_row_spans, deck_board_spans, stringer_spans


def _roller_table(sa, x0, x1, y0, y1, z_top, pitch, tag, pn):
    """Gravity roller table: RHS 60x40 sides, SHS 40 legs and ties (make), Ø50 rollers (COTS)."""
    z_rl = z_top - 25
    zs = z_rl - 25 - 30
    side = rhs_member(f"{pn}-01", f"{tag} side rail", 40, 60, 3, x1 - x0)
    leg = rhs_member(f"{pn}-02", f"{tag} leg", 40, 40, 3, zs - 30)
    tie = rhs_member(f"{pn}-03", f"{tag} tie", 40, 40, 3, (y1 - 40) - (y0 + 40))
    for y in (y0 + 20, y1 - 20):
        sa.add(rhs_x(40, 60, 3, x0, x1, y, zs), f"{pn}-01_side_{y:.0f}", spec=side)
    x = x0 + pitch / 2
    k = 0
    while x < x1:
        sa.add(cyl_y(50, y0 + 40, y1 - 40, x, z_rl) - cyl_y(44, y0 + 41, y1 - 41, x, z_rl),
               f"{tag}_gravity_roller_D50_{k}", color_key="roller", make=False)
        x += pitch
        k += 1
    for xl in (x0 + 40, x1 - 40):
        for y in (y0 + 20, y1 - 20):
            sa.add(rhs_z(40, 40, 3, 0, zs - 30, xl, y), f"{pn}-02_leg_{xl:.0f}_{y:.0f}", spec=leg)
        sa.add(rhs_y(40, 40, 3, y0 + 40, y1 - 40, xl, 200), f"{pn}-03_tie_{xl:.0f}", spec=tie)


def handling() -> SubAssembly:
    sa = SubAssembly("handling", "handling")
    hw = L.clear_width / 2
    _roller_table(sa, *L.staging_x, -hw, hw, L.z_bed_nom, 150.0, "Staging table", "ST")
    _roller_table(sa, *L.outfeed_table_x, -hw, hw, L.z_bed_nom - 5, 150.0, "Outfeed table", "OT")
    _roller_table(sa, *L.return_table_x, *L.return_table_y, L.z_bed_nom + 30, 200.0, "Frame-return table", "RT")
    sa.add(box(L.outfeed_table_x[0] + 50, L.outfeed_table_x[0] + 750, hw + 60, L.return_table_y[0] - 10,
               0, 20), "turnover_aid_envelope_CONCEPT_PENDING", color_key="pallet_env", make=False)
    return sa


def cabinet() -> SubAssembly:
    sa = SubAssembly("electrical", "cabinet")
    x0, x1, y0, y1, z0, z1 = L.cabinet
    sa.add(box(x0, x1, y0, y1, z0 + 100, z1), "electrical_cabinet_800x400x1900", cots="cabinet")
    sa.add(hollow_box(x0, x1, y0, y1, z0, z0 + 100, 3.0), "cabinet_plinth", make=False)
    xc = L.staging_x[1] + 100
    sa.add(rhs_z(80, 80, 3, 0, 1000, xc, -hw_console()), "CN-01_console_pedestal", color_key="frame",
           spec=rhs_member("CN-01", "Operator console pedestal", 80, 80, 3, 1000))
    sa.add(hollow_box(xc - 150, xc + 150, -hw_console() - 100, -hw_console() + 100, 1000, 1200, 2.0),
           "operator_console_E_stop", color_key="cabinet", make=False)
    return sa


def hw_console() -> float:
    return L.clear_width / 2 + 250


def ref_pallets() -> SubAssembly:
    """EPAL upside down at the loading position + DLC-C envelope at the blade (not machine parts)."""
    sa = SubAssembly("ref_pallets", "pallet")
    p = FI.DLC_A
    x0 = L.tail_x + 150 + L.pusher[0] / 2 + 5      # just ahead of a pusher
    y0 = -p.span_y * 1000 / 2
    z = L.z_bed_nom
    t = L.board_t_nom
    for i, (a, b) in enumerate(deck_board_spans(p)):     # top deck, now at the bottom
        sa.add(box(x0 + a * 1e3, x0 + b * 1e3, y0, -y0, z, z + t), f"epal_top_board_{i}", material="wood")
    for j, (a, b) in enumerate(stringer_spans(p)):       # stringer (cross) boards
        sa.add(box(x0, x0 + p.length_x * 1e3, y0 + a * 1e3, y0 + b * 1e3, z + t, z + 2 * t),
               f"epal_cross_board_{j}", material="wood")
        for k, (c, d) in enumerate(block_row_spans(p)):
            sa.add(box(x0 + c * 1e3, x0 + d * 1e3, y0 + a * 1e3, y0 + b * 1e3, z + 2 * t, z + 2 * t + 78),
                   f"epal_block_{j}_{k}", material="wood")
    for k, (c, d) in enumerate(block_row_spans(p)):
        sa.add(box(x0 + c * 1e3, x0 + d * 1e3, y0, -y0, z + 2 * t + 78, z + 3 * t + 78),
               f"epal_bottom_board_{k}", material="wood")
    pc = FI.DLC_C
    sa.add(box(-pc.length_x * 500, pc.length_x * 500, -pc.span_y * 500, pc.span_y * 500, z,
               z + pc.height * 1e3), "dlc_c_envelope_1200x1300x160", material="wood", color_key="pallet_env")
    return sa
