"""Conveyor bed (moves with the height adjustment), feed drive, screw-jack height adjustment.
Phase 2b: make parts as manufacturing specs (parts_lib). Units mm."""
from __future__ import annotations

from cad_lib import SubAssembly, box, channel_x, cyl_y, cyl_z, rhs_x, rhs_y, rhs_z, ring_y
from layout_params import L
from parts_lib import Plate, Turned, rect, rhs_member, upn_member

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
BEARING_PLATE_T = 12.0


def _levels():
    zb = L.z_bed_nom
    z_uhmw = zb - L.chain_h
    fl, hc, web, tf = L.channel
    z_ch = z_uhmw - L.uhmw_t - hc
    return zb, z_uhmw, z_ch


def shaft_end_y() -> float:
    """Outer end of the sprocket shafts (bearing outer face)."""
    return L.clear_width / 2 + 5 + L.side_frame[0] + BEARING_PLATE_T + 30


def conveyor_bed() -> SubAssembly:
    sa = SubAssembly("conveyor_bed", "conveyor", moving_with_bed=True)
    zb, z_uhmw, z_ch = _levels()
    fl, hc, web, tf = L.channel
    x_t, x_h = L.tail_x, L.head_x
    b, h, t = L.side_frame
    g0, g1 = L.side_frame_gap_x
    ch = upn_member("CB-01", "Chain channel", "160", fl, hc, web, tf, (x_h - 90) - (x_t + 90))
    sf_in = rhs_member("CB-04", "Bed side frame, infeed", b, h, t, g0 - (x_t - 110))
    sf_out = rhs_member("CB-05", "Bed side frame, outfeed", b, h, t, (x_h + 110) - g1)
    gd_in = Plate("CB-06", "Pallet side guide, infeed (flat bar 70x6)", "S235JR", "laser", t=6,
                  outline=rect(0, 0, g0 - x_t, 70))
    gd_out = Plate("CB-07", "Pallet side guide, outfeed (flat bar 70x6)", "S235JR", "laser", t=6,
                   outline=rect(0, 0, x_h - g1, 70))
    pusher = Plate("CB-03", "Pusher block (welded on K1 attachment link)", "S355J2", "machined",
                   t=L.pusher[1], outline=rect(0, 0, L.pusher[0], L.pusher[2]))
    bplate = Plate("CB-08", "Sprocket-shaft bearing plate (UCF210)", "S235JR", "laser", t=BEARING_PLATE_T,
                   outline=rect(0, 0, 130, 130),
                   holes=[(65, 65, 56), (18, 18, 14), (112, 18, 14), (18, 112, 14), (112, 112, 14)])
    ysf_out = L.clear_width / 2 + 5 + b
    for s in (-1, 1):
        yc = s * L.chain_y
        side = "L" if s < 0 else "R"
        sa.add(channel_x(fl, hc, web, tf, x_t + 90, x_h - 90, yc, z_ch, open_to=s), f"CB-01_channel_{side}",
               spec=ch)
        sa.add(box(x_t + 90, x_h - 90, yc - 20, yc + 20, z_uhmw - L.uhmw_t, z_uhmw), f"chain_guide_UHMW_40x10_{side}",
               material="uhmw", color_key="uhmw", make=False)
        sa.add(box(x_t, x_h, yc - L.chain_w / 2, yc + L.chain_w / 2, z_uhmw, zb), f"chain_16B-1_carrying_{side}",
               color_key="chain", make=False)
        zr = L.z_sprocket - L.sprocket_pd / 2
        sa.add(box(x_t, x_h, yc - L.chain_w / 2, yc + L.chain_w / 2, zr - L.chain_h / 2, zr + L.chain_h / 2),
               f"chain_16B-1_return_{side}", color_key="chain", make=False)
        for x in (x_t, x_h):
            sa.add(ring_y(L.sprocket_pd + 12, 50, yc - 8, yc + 8, x, L.z_sprocket), f"sprocket_16B_z17_{side}_{x:.0f}",
                   color_key="chain", make=False)
        k, x = 0, x_t + 150
        while x < x_h - 60:
            sa.add_spec(pusher, (x - L.pusher[0] / 2, yc + L.pusher[1] / 2, zb), X, Z, f"CB-03_pusher_{side}_{k}",
                        color_key="roller")
            x += L.pusher_pitch
            k += 1
        ysf = s * (L.clear_width / 2 + 5 + b / 2)
        sa.add(rhs_x(b, h, t, x_t - 110, g0, ysf, zb - 30 - h / 2), f"CB-04_side_frame_{side}", spec=sf_in)
        sa.add(rhs_x(b, h, t, g1, x_h + 110, ysf, zb - 30 - h / 2), f"CB-05_side_frame_{side}", spec=sf_out)
        yg = L.clear_width / 2 - 4 if s > 0 else -(L.clear_width / 2 - 10)
        sa.add_spec(gd_in, (x_t, yg, zb + 5), X, Z, f"CB-06_side_guide_{side}")
        sa.add_spec(gd_out, (g1, yg, zb + 5), X, Z, f"CB-07_side_guide_{side}")
        for x in (x_t, x_h):
            yp = ysf_out if s > 0 else -ysf_out - BEARING_PLATE_T
            sa.add_spec(bplate, (x - 65, yp + BEARING_PLATE_T, L.z_sprocket - 65), X, Z, f"CB-08_bearing_plate_{side}_{x:.0f}")
            yb0 = ysf_out + BEARING_PLATE_T
            sa.add(box(x - 50, x + 50, s * yb0, s * (yb0 + 30), L.z_sprocket - 50, L.z_sprocket + 50),
                   f"flange_bearing_UCF210_{side}_{x:.0f}", cots="bearing")
    ye = shaft_end_y()
    tail = Turned("CB-09", "Tail sprocket shaft", "C45", "turned", segments=[(50.0, 2 * ye)],
                  features="2 keyways 14x9 (sprockets); h7 bearing seats")
    head = Turned("CB-10", "Head (drive) sprocket shaft", "C45", "turned", segments=[(50.0, 2 * ye), (45.0, 260.0)],
                  features="2 keyways 14x9 (sprockets), keyway 14x9 Ø45 (hollow-shaft gearmotor)")
    sa.add_spec(tail, (x_t, -ye, L.z_sprocket), Y, X, "CB-09_tail_shaft")
    sa.add_spec(head, (x_h, -ye, L.z_sprocket), Y, X, "CB-10_head_shaft")
    jb = L.jack_body
    z_cm_bot = z_ch + 70
    pad = Plate("CB-12", "Jack screw top pad", "S235JR", "laser", t=12, outline=rect(0, 0, 120, 120),
                holes=[(60, 60, 13), (15, 15, 11), (105, 15, 11), (15, 105, 11), (105, 105, 11)])
    for x in L.jack_x:          # translating screws move with the bed
        for s in (-1, 1):
            y = s * L.base_rail_y
            sa.add(cyl_z(30, L.base_tube[1] + JACK_PLATE_T + jb[2], z_cm_bot - 12, x, y),
                   f"jack_screw_Tr30x6_{x:.0f}_{s:+d}", make=False)
            sa.add_spec(pad, (x - 60, y - 60, z_cm_bot - 12), X, Y, f"CB-12_jack_pad_{x:.0f}_{s:+d}")
    cm = rhs_member("CB-11", "Bed cross member", 60, 40, 3, 2 * (L.clear_width / 2 + 5))
    for x in L.cross_member_x:
        sa.add(rhs_y(60, 40, 3, -(L.clear_width / 2 + 5), L.clear_width / 2 + 5, x, z_ch + 70 + 20),
               f"CB-11_cross_member_{x:.0f}", spec=cm)
    return sa


JACK_PLATE_T = 15.0


def feed_drive() -> SubAssembly:
    sa = SubAssembly("feed_drive", "motor", moving_with_bed=True)
    x, z = L.head_x, L.z_sprocket
    y0 = shaft_end_y() + 15
    sa.add(box(x - 110, x + 110, y0, y0 + 200, z - 110, z + 110), "feed_gearbox_helical_bevel_i40_hollow45",
           cots="feed_gearmotor")
    sa.add(box(x + 110, x + 420, y0 + 10, y0 + 190, z - 90, z + 90), "feed_motor_1k5_IEC90L",
           material="aluminium", make=False)
    return sa


def bed_adjust() -> SubAssembly:
    sa = SubAssembly("bed_adjust", "conveyor")
    jb = L.jack_body
    z0 = L.base_tube[1]
    base = Plate("BA-01", "Screw-jack base plate", "S235JR", "laser", t=JACK_PLATE_T, outline=rect(0, 0, 180, 180),
                 holes=[(90, 90, 34), (30, 30, 14), (150, 30, 14), (30, 150, 14), (150, 150, 14)])
    for x in L.jack_x:
        for s in (-1, 1):
            y = s * L.base_rail_y
            sa.add_spec(base, (x - 90, y - 90, z0), X, Y, f"BA-01_jack_base_{x:.0f}_{s:+d}")
            zj = z0 + JACK_PLATE_T
            sa.add(box(x - jb[0] / 2, x + jb[0] / 2, y - jb[1] / 2, y + jb[1] / 2, zj, zj + jb[2]),
                   f"screw_jack_Tr30x6_{x:.0f}_{s:+d}", cots="screw_jack")
    zc = z0 + 60
    yc = L.base_rail_y - 90
    xh = L.handwheel_xyz[0]
    for s in (-1, 1):
        sa.add(box(xh, L.jack_x[-1], s * yc - 6, s * yc + 6, zc - 8, zc + 8), f"sync_chain_10B_{s:+d}",
               color_key="chain", make=False)
    for x in (xh, L.jack_x[-1]):
        sa.add(box(x - 6, x + 6, -yc, yc, zc - 8, zc + 8), f"sync_chain_10B_cross_{x:.0f}", color_key="chain",
               make=False)
    hx, hy, hz = L.handwheel_xyz
    sa.add(box(hx - 6, hx + 6, hy + 100, -yc, zc - 8, zc + 8), "sync_chain_10B_to_handwheel", color_key="chain",
           make=False)
    sa.add(box(hx - 60, hx + 60, hy + 20, hy + 100, zc + 10, zc + 120), "bevel_gearbox_1to1_low", cots="bearing")
    col = Turned("BA-02", "Handwheel column shaft", "C45", "turned", segments=[(25.0, (hz - 60) - (zc + 120))])
    sa.add_spec(col, (hx, hy + 60, zc + 120), Z, X, "BA-02_column_shaft")
    sa.add(box(hx - 60, hx + 60, hy + 20, hy + 120, hz - 60, hz + 60), "bevel_gearbox_1to2_high", cots="bearing")
    sa.add(ring_y(L.handwheel_d, L.handwheel_d - 30, hy - 15, hy + 15, hx, hz), "handwheel_D300_position_indicator",
           color_key="roller", make=False)
    sa.add(cyl_y(25, hy - 15, hy + 20, hx, hz), "handwheel_hub", make=False)
    post = rhs_member("BA-03", "Handwheel support post", 50, 50, 3, (hz + 60) - 10)
    px = hx + 95
    sa.add(rhs_z(50, 50, 3, 10, hz + 60, px, hy + 45), "BA-03_support_post", spec=post, color_key="frame")
    foot = Plate("BA-04", "Support post floor plate", "S235JR", "laser", t=10, outline=rect(0, 0, 160, 160),
                 holes=[(20, 20, 14), (140, 20, 14), (20, 140, 14), (140, 140, 14)])
    sa.add_spec(foot, (px - 80, hy + 45 - 80, 0), X, Y, "BA-04_floor_plate")
    brk = Plate("BA-05", "Upper gearbox bracket", "S235JR", "laser", t=8, outline=rect(0, 0, 180, 100),
                holes=[(30, 50, 11), (90, 50, 11)])
    sa.add_spec(brk, (hx - 60, hy + 20, hz + 60), X, Y, "BA-05_gearbox_bracket")
    return sa
