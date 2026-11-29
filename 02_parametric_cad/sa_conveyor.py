"""Conveyor bed (moves with the height adjustment), feed drive, screw-jack height adjustment."""
from __future__ import annotations

from cad_lib import (SubAssembly, box, channel_x, cyl_y, cyl_z, rhs_x, rhs_y, ring_y)
from layout_params import L


def conveyor_bed() -> SubAssembly:
    sa = SubAssembly("conveyor_bed", "conveyor", moving_with_bed=True)
    zb = L.z_bed_nom
    z_uhmw = zb - L.chain_h
    fl, hc, web, tf = L.channel
    z_ch = z_uhmw - L.uhmw_t - hc
    x_t, x_h = L.tail_x, L.head_x
    for s in (-1, 1):
        yc = s * L.chain_y
        side = "L" if s < 0 else "R"
        sa.add(channel_x(fl, hc, web, tf, x_t + 90, x_h - 90, yc, z_ch, open_to=s), f"chain_channel_UPN160_{side}")
        sa.add(box(x_t + 90, x_h - 90, yc - 20, yc + 20, z_uhmw - L.uhmw_t, z_uhmw), f"chain_guide_UHMW_{side}",
               material="uhmw", color_key="uhmw")
        sa.add(box(x_t, x_h, yc - L.chain_w / 2, yc + L.chain_w / 2, z_uhmw, zb), f"chain_16B_carrying_{side}",
               color_key="chain")
        zr = L.z_sprocket - L.sprocket_pd / 2
        sa.add(box(x_t, x_h, yc - L.chain_w / 2, yc + L.chain_w / 2, zr - L.chain_h / 2, zr + L.chain_h / 2),
               f"chain_16B_return_{side}", color_key="chain")
        for x in (x_t, x_h):
            sa.add(ring_y(L.sprocket_pd + 12, 50, yc - 8, yc + 8, x, L.z_sprocket), f"sprocket_z17_{side}_{x:.0f}",
                   color_key="chain")
        k = 0
        x = x_t + 150
        while x < x_h - 60:
            sa.add(box(x - L.pusher[0] / 2, x + L.pusher[0] / 2, yc - L.pusher[1] / 2, yc + L.pusher[1] / 2,
                       zb, zb + L.pusher[2]), f"pusher_{side}_{k}", color_key="roller")
            x += L.pusher_pitch
            k += 1
        # bed side frames (interrupted at the blade guides) and pallet side guides
        b, h, t = L.side_frame
        ysf = s * (L.clear_width / 2 + 5 + b / 2)
        g0, g1 = L.side_frame_gap_x
        for xa, xb, tag in ((x_t - 110, g0, "in"), (g1, x_h + 110, "out")):
            sa.add(rhs_x(b, h, t, xa, xb, ysf, zb - 30 - h / 2), f"bed_side_frame_{side}_{tag}")
            sa.add(box(max(xa, x_t), min(xb, x_h), s * (L.clear_width / 2 - 10), s * (L.clear_width / 2 - 4),
                       zb + 5, zb + 75), f"pallet_side_guide_{side}_{tag}")
        for x in (x_t, x_h):
            sa.add(box(x - 50, x + 50, s * (L.clear_width / 2 + 5 + b), s * (L.clear_width / 2 + 5 + b + 30),
                       L.z_sprocket - 50, L.z_sprocket + 50), f"shaft_bearing_{side}_{x:.0f}", cots="bearing")
    for x in (x_t, x_h):
        y1 = L.clear_width / 2 + 5 + L.side_frame[0] + 30
        y_end = y1 + (260 if x == x_h else 0)
        sa.add(cyl_y(50, -y1, y_end, x, L.z_sprocket), f"sprocket_shaft_{x:.0f}")
    jb = L.jack_body
    for x in L.jack_x:          # translating screws move with the bed
        for s in (-1, 1):
            sa.add(cyl_z(30, L.base_tube[1] + jb[2], z_ch + 70, x, s * L.base_rail_y),
                   f"jack_screw_Tr30x6_{x:.0f}_{s:+d}")
    for x in L.cross_member_x:
        sa.add(rhs_y(60, 40, 3, -(L.clear_width / 2 + 5), L.clear_width / 2 + 5, x, z_ch + 70 + 20),
               f"bed_cross_member_{x:.0f}")
    return sa


def feed_drive() -> SubAssembly:
    sa = SubAssembly("feed_drive", "motor", moving_with_bed=True)
    x, z = L.head_x, L.z_sprocket
    y0 = L.clear_width / 2 + 5 + L.side_frame[0] + 45
    sa.add(box(x - 110, x + 110, y0, y0 + 200, z - 110, z + 110), "feed_gearbox_helical_bevel_i40",
           cots="feed_gearmotor")
    sa.add(box(x + 110, x + 420, y0 + 10, y0 + 190, z - 90, z + 90), "feed_motor_1k5_IEC90L",
           material="aluminium")
    return sa


def bed_adjust() -> SubAssembly:
    sa = SubAssembly("bed_adjust", "conveyor")
    zb = L.z_bed_nom
    fl, hc, web, tf = L.channel
    z_ch = zb - L.chain_h - L.uhmw_t - hc
    z_cm_bot = z_ch + 70
    jb = L.jack_body
    z0 = L.base_tube[1]
    for x in L.jack_x:
        for s in (-1, 1):
            y = s * L.base_rail_y
            sa.add(box(x - jb[0] / 2, x + jb[0] / 2, y - jb[1] / 2, y + jb[1] / 2, z0, z0 + jb[2]),
                   f"screw_jack_Tr30x6_{x:.0f}_{s:+d}", cots="screw_jack")
    zc = z0 + 60
    yc = L.base_rail_y - 90
    xh = L.handwheel_xyz[0]
    for s in (-1, 1):
        sa.add(box(xh, L.jack_x[1], s * yc - 6, s * yc + 6, zc - 8, zc + 8), f"sync_chain_{s:+d}",
               color_key="chain")
    for x in (xh, L.jack_x[1]):
        sa.add(box(x - 6, x + 6, -yc, yc, zc - 8, zc + 8), f"sync_chain_cross_{x:.0f}", color_key="chain")
    hx, hy, hz = L.handwheel_xyz
    sa.add(box(hx - 6, hx + 6, hy + 100, -yc, zc - 8, zc + 8), "sync_chain_to_handwheel", color_key="chain")
    sa.add(box(hx - 60, hx + 60, hy + 20, hy + 100, zc + 10, zc + 120), "handwheel_bevel_box_low")
    sa.add(cyl_z(25, zc + 120, hz - 50, hx, hy + 60), "handwheel_column_shaft")
    sa.add(box(hx - 60, hx + 60, hy + 20, hy + 120, hz - 60, hz + 60), "handwheel_bevel_box_1to2")
    sa.add(ring_y(L.handwheel_d, L.handwheel_d - 30, hy - 15, hy + 15, hx, hz), "handwheel_D300",
           color_key="roller")
    sa.add(cyl_y(25, hy - 15, hy + 20, hx, hz), "handwheel_hub")
    return sa
