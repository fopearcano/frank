"""Base frame, head structure, wheels, blade, guides, housings, cutting drive, tensioner."""
from __future__ import annotations

from cad_lib import (SubAssembly, box, cyl_x, cyl_y, hollow_box, rhs_x, rhs_y, rhs_z, ring_x)
from layout_params import L


def base_frame() -> SubAssembly:
    sa = SubAssembly("base_frame", "frame")
    b, h, t = L.base_tube
    x0, x1 = L.tail_x - 100, L.head_x + 100
    for s in (-1, 1):
        sa.add(rhs_x(b, h, t, x0, x1, s * L.base_rail_y, h / 2), f"base_rail_{'L' if s < 0 else 'R'}")
    for x in (L.tail_x, *L.jack_x, L.head_x):
        if x in L.portal_post_x:
            continue
        sa.add(rhs_y(b, h, t, -L.base_rail_y - b / 2, L.base_rail_y + b / 2, x, h / 2), f"base_cross_{x:.0f}")
    hx = sum(L.head_beam_x) / 2
    sa.add(rhs_y(200, h, 8, -L.head_beam_half_len, L.head_beam_half_len, hx, h / 2), "base_head_cross")
    for x in L.portal_post_x:
        sa.add(rhs_y(b, h, t, -820, 820, x, h / 2), f"base_portal_cross_{x:.0f}")
    # motor base outrigger
    my = L.motor_axis_yz[0]
    for x in (L.motor_x0 + 60, L.motor_x0 + L.motor_body_len - 60):
        sa.add(rhs_y(60, 60, 4, my - 200, -L.base_rail_y + b / 2, x, 30), f"motor_base_beam_{x:.0f}")
    return sa


def head_structure() -> SubAssembly:
    sa = SubAssembly("head_structure", "head")
    hx = sum(L.head_beam_x) / 2
    hb = L.head_beam_x[1] - L.head_beam_x[0]
    z0, z1 = L.head_beam_z
    sa.add(rhs_y(hb, L.head_beam_h, 8, -L.head_beam_half_len, L.head_beam_half_len, hx, (z0 + z1) / 2),
           "head_beam")
    for s in (-1, 1):
        sa.add(rhs_z(hb, 120, 8, L.base_tube[1], z0, hx, s * L.head_column_y), f"head_column_{s:+d}")
    # fixed-side spacer (drive wheel) = linear guides + carriage height on the idler side
    yw = L.y_wheel
    sa.add(box(L.head_beam_x[0] + 10, L.head_beam_x[1], -yw - 120, -yw + 120, z1, z1 + 55),
           "drive_bearing_spacer")
    # blade-guide arms and guide blocks (carbide pads + back-up roller), both sides
    zb, tb = L.z_blade, L.blade_t
    for s in (-1, 1):
        y = s * L.guide_y
        ya, yb = y - L.guide_block_len_y / 2, y + L.guide_block_len_y / 2
        sa.add(box(120, 200, y - 10, y + 10, z1, zb + L.guide_block_h + 20), f"guide_arm_{s:+d}")
        sa.add(box(-15, 200, y - 10, y + 10, zb + L.guide_block_h, zb + L.guide_block_h + 20),
               f"guide_bracket_up_{s:+d}")
        sa.add(box(-15, 32, ya, yb, zb + tb / 2 + 0.05, zb + L.guide_block_h), f"guide_pad_up_{s:+d}")
        sa.add(box(-15, 32, ya, yb, zb - L.guide_block_h, zb - tb / 2 - 0.05), f"guide_pad_low_{s:+d}")
        sa.add(box(-15, 120, y - 10, y + 10, zb - L.guide_block_h - 20, zb - L.guide_block_h),
               f"guide_bracket_low_{s:+d}")
        sa.add(box(34.2, 74, y - 20, y + 20, zb - 15, zb + 15), f"guide_backup_roller_{s:+d}")
    return sa


def _wheel(sa: SubAssembly, side: int, shaft_x1: float, tag: str) -> None:
    y, z = side * L.y_wheel, L.z_wheel
    r0, r1 = L.rim_front_x, L.rim_front_x + L.rim_width
    sa.add(ring_x(L.wheel_d - 10, L.wheel_d - 10 - 2 * L.rim_depth, r0, r1, y, z), f"{tag}_rim",
           material="cast_iron", color_key="wheel")
    sa.add(ring_x(L.wheel_d, L.wheel_d - 10, r0, r1, y, z), f"{tag}_tyre", material="pu",
           color_key="roller")
    sa.add(ring_x(L.wheel_d - 10 - 2 * L.rim_depth, L.hub_d, L.x_wheel - L.web_t / 2,
                  L.x_wheel + L.web_t / 2, y, z), f"{tag}_web", material="cast_iron", color_key="wheel")
    sa.add(ring_x(L.hub_d, L.wheel_shaft_d, L.x_wheel - L.hub_len / 2, L.x_wheel + L.hub_len / 2, y, z),
           f"{tag}_hub", material="cast_iron", color_key="wheel")
    sa.add(cyl_x(L.wheel_shaft_d, -30, shaft_x1, y, z), f"{tag}_shaft")
    for bx in L.bearing_x:
        sa.add(box(bx - 35, bx + 35, y - 120, y + 120, z - 70, z + 70) - cyl_x(L.wheel_shaft_d, bx - 36, bx + 36, y, z),
               f"{tag}_pillow_block_{bx:.0f}", cots="bearing", color_key="head")


def drive_wheel() -> SubAssembly:
    sa = SubAssembly("drive_wheel", "wheel")
    _wheel(sa, -1, L.pulley_x0 + L.pulley_len + 10, "drive_wheel")
    sa.add(ring_x(L.wheel_pulley_d + 10, L.wheel_shaft_d, L.pulley_x0, L.pulley_x0 + L.pulley_len,
                  -L.y_wheel, L.z_wheel), "wheel_pulley_SPB400", cots="wheel_pulley", color_key="head")
    return sa


def idler_wheel_carriage() -> SubAssembly:
    sa = SubAssembly("idler_wheel_carriage", "wheel")
    _wheel(sa, +1, 330, "idler_wheel")
    z1 = L.head_beam_z[1]
    y = L.y_wheel
    for gx in (150.0, 300.0):   # linear guide rails along Y
        sa.add(box(gx - 12, gx + 12, y - 140, y + 140, z1, z1 + 25), f"linear_rail_{gx:.0f}",
               cots="bearing", color_key="pneumatic")
        sa.add(box(gx - 25, gx + 25, y - 90, y + 90, z1 + 25, z1 + 40), f"linear_block_{gx:.0f}",
               cots="bearing", color_key="pneumatic")
    sa.add(box(L.head_beam_x[0] + 10, L.head_beam_x[1], y - 120, y + 120, z1 + 40, z1 + 55),
           "tension_carriage_plate")
    return sa


def blade() -> SubAssembly:
    sa = SubAssembly("blade", "blade")
    w, t, yw = L.blade_w, L.blade_t, L.y_wheel
    sa.add(box(0, w, -yw, yw, L.z_blade - t / 2, L.z_blade + t / 2), "blade_cutting_strand")
    sa.add(box(0, w, -yw, yw, L.z_return_strand - t / 2, L.z_return_strand + t / 2), "blade_return_strand")
    for s in (-1, 1):
        arc = ring_x(L.wheel_d + 2 * t, L.wheel_d, 0, w, s * yw, L.z_wheel)
        half = box(-1, w + 1, s * yw, s * (yw + L.r_wheel + 10), L.z_wheel - L.r_wheel - 10,
                   L.z_wheel + L.r_wheel + 10)
        sa.add(arc & half, f"blade_wrap_{'L' if s < 0 else 'R'}")
    return sa


def wheel_housings() -> SubAssembly:
    sa = SubAssembly("wheel_housings", "guard")
    x0, x1 = L.housing_x
    z0, z1 = L.housing_z
    for s in (-1, 1):
        ya, yb = s * L.housing_y_in, s * L.housing_y_out
        hb = hollow_box(x0, x1, ya, yb, z0, z1, L.housing_wall)
        yi = s * L.housing_y_in
        for zs in (L.z_blade, L.z_return_strand):   # band slots in the inner wall
            hb = hb - box(-5, L.blade_w + 11, yi - s * 5, yi + s * 6, zs - 10, zs + 10)
        hb = hb - cyl_x(90, x1 - 10, x1 + 10, s * L.y_wheel, L.z_wheel)   # shaft passage
        sa.add(hb, f"wheel_housing_{'L' if s < 0 else 'R'}")
    return sa


def cutting_drive() -> SubAssembly:
    sa = SubAssembly("cutting_drive", "motor")
    my, mz = L.motor_axis_yz
    sa.add(cyl_x(L.motor_body_d, L.motor_x0, L.motor_x0 + L.motor_body_len, my, mz),
           "cutting_motor_18k5_IEC180M", cots="cutting_motor")
    sa.add(box(L.motor_x0 + 150, L.motor_x0 + 400, my - 120, my + 120, mz + 170, mz + 260),
           "cutting_motor_terminal_box", material="aluminium")
    sa.add(box(L.motor_x0 + 20, L.motor_x0 + L.motor_body_len - 20, my - 140, my + 140, 60, 80),
           "motor_slide_base")
    sa.add(cyl_x(48, L.pulley_x0 - 5, L.motor_x0, my, mz), "cutting_motor_shaft")
    sa.add(ring_x(L.motor_pulley_d + 10, 48, L.pulley_x0, L.pulley_x0 + L.pulley_len, my, mz),
           "motor_pulley_SPB160", cots="motor_pulley", color_key="head")
    # belt guard (sheet metal) enclosing both pulleys
    sa.add(hollow_box(L.pulley_x0 - 10, L.pulley_x0 + L.pulley_len + 15, -L.y_wheel - 225,
                      -L.housing_y_in + 40, mz - 100, L.z_wheel + 225, 2.0)
           - cyl_x(70, L.pulley_x0 - 15, L.pulley_x0 + 5, -L.y_wheel, L.z_wheel)
           - cyl_x(60, L.pulley_x0 + L.pulley_len, L.pulley_x0 + L.pulley_len + 20, my, mz),
           "belt_guard", color_key="guard")
    return sa


def tensioner() -> SubAssembly:
    """Lever 1:ratio outboard of the idler housing: pivot on top, tension rod to the carriage,
    cylinder at the bottom pushing the lever outwards (+Y) -> carriage pulled outwards."""
    sa = SubAssembly("tensioner", "pneumatic")
    x = 220.0
    y_carr = L.y_wheel + 120                      # outboard face of the carriage
    y_lev = L.housing_y_out + 40
    z_rod = L.head_beam_z[1] + 40
    z_piv = z_rod + 170.0
    z_cyl = z_piv - L.tension_ratio * (z_piv - z_rod)
    sa.add(box(x - 20, x + 20, y_lev, y_lev + 30, z_cyl - 30, z_piv + 30), "tension_lever",
           color_key="head")
    sa.add(box(x - 50, x + 50, L.head_beam_half_len - 35, L.head_beam_half_len - 5,
               L.head_beam_z[1], z_piv + 15), "lever_pivot_post", color_key="head")
    sa.add(box(x - 50, x + 50, L.head_beam_half_len - 5, y_lev + 60, z_piv - 15, z_piv + 15),
           "lever_pivot_arm", color_key="head")
    sa.add(cyl_y(30, y_carr, y_lev, x, z_rod), "tension_rod", color_key="head")
    body_len = L.tension_stroke + 120
    sq = L.tension_bore + 20
    y_rod = y_lev - 5
    sa.add(box(x - sq / 2, x + sq / 2, y_rod - body_len, y_rod, z_cyl - sq / 2, z_cyl + sq / 2),
           f"tension_cylinder_ISO15552_D{L.tension_bore:.0f}x{L.tension_stroke:.0f}", cots="tension_cylinder")
    sa.add(cyl_y(40, y_rod, y_lev, x, z_cyl), "tension_cylinder_rod")
    sa.add(box(x - 60, x + 60, y_rod - body_len - 20, y_rod - body_len, L.base_tube[1],
               z_cyl + sq / 2), "tension_cylinder_bracket", color_key="head")
    return sa
