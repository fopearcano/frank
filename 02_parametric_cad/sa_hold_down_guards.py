"""Hold-down rollers and portal, tunnel guards, chip hopper + extraction."""
from __future__ import annotations

from cad_lib import (SubAssembly, box, cyl_x, cyl_y, cyl_z, funnel, rhs_x, rhs_z)
from layout_params import L


def hold_down() -> SubAssembly:
    sa = SubAssembly("hold_down", "roller")
    zr = L.z_roller_nom
    hw = L.clear_width / 2
    yc = L.hd_cyl_y
    body = L.hd_bore + 12
    z_cb = zr + 80
    z_ct = z_cb + L.hd_stroke + 80
    for x in L.roller_x:
        sa.add(cyl_y(L.roller_d, -hw, hw, x, zr) - cyl_y(L.roller_d - 16, -hw + 10, hw - 10, x, zr),
               f"hold_down_roller_{x:.0f}", material="steel")
        sa.add(cyl_y(30, -(yc + 20), yc + 20, x, zr), f"roller_axle_{x:.0f}")
        for s in (-1, 1):
            sa.add(box(x - 30, x + 30, s * (yc - 25), s * (yc + 25), zr - 30, zr + 30),
                   f"axle_block_{x:.0f}_{s:+d}", color_key="pneumatic")
            sa.add(cyl_z(L.hd_rod, zr + 30, z_cb, x, s * yc), f"hd_cyl_rod_{x:.0f}_{s:+d}",
                   color_key="pneumatic")
            sa.add(box(x - body / 2, x + body / 2, s * yc - body / 2, s * yc + body / 2, z_cb, z_ct),
                   f"hd_cylinder_D{L.hd_bore:.0f}x{L.hd_stroke:.0f}_{x:.0f}_{s:+d}", cots="hd_cylinder",
                   color_key="pneumatic")
    zt = L.portal_top_z
    for s in (-1, 1):
        sa.add(rhs_x(40, 60, 3, L.portal_post_x[0] - 20, L.portal_post_x[1] + 20, s * yc, zt - 30),
               f"portal_beam_{s:+d}", color_key="frame")
        for x in L.portal_post_x:
            sa.add(rhs_z(40, 40, 3, L.base_tube[1], zt - 60, x, s * L.portal_post_y), f"portal_post_{x:.0f}_{s:+d}",
                   color_key="frame")
    for x in L.roller_x:   # crossbar carrying the cylinder heads, hung from the portal beams
        sa.add(box(x - 40, x + 40, -yc - 20, yc + 20, z_ct, zt - 60), f"cylinder_crossbar_{x:.0f}",
               color_key="frame")
    return sa


def guards() -> SubAssembly:
    sa = SubAssembly("guards", "guard")
    x0, x1 = L.tunnel_x
    yw = L.tunnel_wall_y
    t = L.sheet_t
    z0, zr = L.z_bed_nom - 50, L.tunnel_roof_z
    zo0, zo1 = L.tunnel_open_z
    for s in (-1, 1):
        wall = box(x0, x1, s * yw, s * (yw + t), z0, zr)
        wall = wall - box(-5, L.blade_w + 11, s * (yw - 1), s * (yw + t + 1), L.z_blade - 10, L.z_blade + 10)
        sa.add(wall, f"tunnel_side_wall_{s:+d}")
    sa.add(box(x0, x1, -(yw + t), yw + t, zr, zr + t), "tunnel_roof")
    hw = L.clear_width / 2
    for x, tag in ((x0, "infeed"), (x1 - t, "outfeed")):
        sa.add(box(x, x + t, -yw, yw, zo1, zr), f"tunnel_end_top_{tag}")
        for s in (-1, 1):
            sa.add(box(x, x + t, s * (hw + 30), s * yw, L.z_bed_nom - 5, zo1), f"tunnel_end_side_{tag}_{s:+d}")
    # lower (return) strand guard channel between the housings
    zr_s = L.z_return_strand
    sa.add(box(-12, L.blade_w + 12, -L.housing_y_in + 3, L.housing_y_in - 3, zr_s - 25, zr_s + 25)
           - box(-10, L.blade_w + 10, -L.housing_y_in, L.housing_y_in, zr_s - 23, zr_s + 23),
           "return_strand_guard")
    return sa


def extraction() -> SubAssembly:
    sa = SubAssembly("extraction", "extraction")
    top, bot = L.hopper_top, L.hopper_bot
    sa.add(funnel(top, bot, 2.0), "chip_hopper")
    sa.add(box(bot[0] - 10, bot[1] + 10, -bot[2] - 10, bot[2] + 10, bot[3] - 120, bot[3]), "nail_drawer")
    d = L.duct_d
    sa.add(cyl_x(d, top[1] - 120, L.duct_end_x + d / 2, 0, L.duct_axis_z)
           - cyl_x(d - 4, top[1] - 121, L.duct_end_x + d / 2 + 1, 0, L.duct_axis_z), "extraction_duct_h")
    sa.add(cyl_z(d, L.base_tube[1] + 40, L.duct_axis_z - d / 2, L.duct_end_x, 0)
           - cyl_z(d - 4, L.base_tube[1] + 39, L.duct_axis_z, L.duct_end_x, 0), "extraction_duct_v")
    return sa
