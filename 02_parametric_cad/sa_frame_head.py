"""Base frame, head structure, wheels, blade, guides, housings, cutting drive, tensioner.

Phase 2b: make parts are defined as manufacturing specs (parts_lib) and placed in the
machine frame; COTS items keep envelope geometry. Units mm.
"""
from __future__ import annotations

from cad_lib import SubAssembly, box, cyl_x, cyl_y, cyl_z, rhs_y, rhs_z, ring_x
from layout_params import L
from parts_lib import (Bent, Plate, Turned, obround_pts, rect, rhs_member)

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
NX, NY = (-1, 0, 0), (0, -1, 0)


# ============================================================================ base frame
def base_frame() -> SubAssembly:
    """Rails continuous; cross members butt-welded between the rail inner faces."""
    sa = SubAssembly("base_frame", "frame")
    b, h, t = L.base_tube
    ry = L.base_rail_y
    x0, x1 = L.tail_x - 100, L.head_x + 100
    rail = rhs_member("BF-01", "Base rail", b, h, t, x1 - x0)
    for s in (-1, 1):
        sa.add(_rhs_x(b, h, t, x0, x1, s * ry, h / 2), f"BF-01_rail_{'L' if s < 0 else 'R'}", spec=rail)
    yi = ry - b / 2
    cross = rhs_member("BF-02", "Base cross member", b, h, t, 2 * yi)
    for x in (L.tail_x, L.jack_x[0], L.head_x, *L.portal_post_x):
        sa.add(rhs_y(b, h, t, -yi, yi, x, h / 2), f"BF-02_cross_{x:.0f}", spec=cross)
    hx = sum(L.head_beam_x) / 2
    hc = rhs_member("BF-03", "Head cross member, centre", 200, h, 8, 2 * yi)
    sa.add(rhs_y(200, h, 8, -yi, yi, hx, h / 2), "BF-03_head_cross_c", spec=hc)
    yo = ry + b / 2
    ho = rhs_member("BF-04", "Head cross member, outrigger", 200, h, 8, L.head_beam_half_len - yo)
    po = rhs_member("BF-05", "Portal outrigger", b, h, t, 820 - yo)
    for s in (-1, 1):
        sa.add(rhs_y(200, h, 8, s * yo, s * L.head_beam_half_len, hx, h / 2), f"BF-04_head_out_{s:+d}", spec=ho)
        for x in L.portal_post_x:
            sa.add(rhs_y(b, h, t, s * yo, s * 820, x, h / 2), f"BF-05_portal_out_{x:.0f}_{s:+d}", spec=po)
    my = L.motor_axis_yz[0]
    mb = rhs_member("BF-06", "Motor base beam", 60, 60, 4, (my - 200) * -1 - yo)
    for x in (L.motor_x0 + 60, L.motor_x0 + L.motor_body_len - 60):
        sa.add(rhs_y(60, 60, 4, my - 200, -yo, x, 30), f"BF-06_motor_beam_{x:.0f}", spec=mb)
    return sa


def _rhs_x(b, h, t, x0, x1, yc, zc):
    from cad_lib import rhs_x
    return rhs_x(b, h, t, x0, x1, yc, zc)


# ============================================================================ head structure
def head_structure() -> SubAssembly:
    sa = SubAssembly("head_structure", "head")
    hx = sum(L.head_beam_x) / 2
    hb = L.head_beam_x[1] - L.head_beam_x[0]
    z0, z1 = L.head_beam_z
    beam = rhs_member("HS-01", "Head beam", hb, L.head_beam_h, 8, 2 * L.head_beam_half_len)
    sa.add(rhs_y(hb, L.head_beam_h, 8, -L.head_beam_half_len, L.head_beam_half_len, hx, (z0 + z1) / 2),
           "HS-01_head_beam", spec=beam)
    col = rhs_member("HS-02", "Head column", hb, 120, 8, z0 - L.base_tube[1])
    for s in (-1, 1):
        sa.add(rhs_z(hb, 120, 8, L.base_tube[1], z0, hx, s * L.head_column_y), f"HS-02_column_{s:+d}", spec=col)
    # drive-side bearing spacer (machined thick plate = carriage height on the idler side)
    pb = [(35, 28, 14), (35, 212, 14), (155, 28, 14), (155, 212, 14)]   # M16 tapped
    spacer = Plate("HS-03", "Drive bearing spacer (flame cut, faces milled, M16 tapped)", "S355J2",
                   "machined", t=55, outline=rect(0, 0, 190, 240),
                   holes=pb + [(95, 60, 18), (95, 180, 18)])
    sa.add_spec(spacer, (130, -L.y_wheel - 120, z1), X, Y)
    # blade guides
    zb = L.z_blade
    gh = L.guide_block_h
    zf = z1 + 15
    arm_outline = [(120, zf), (200, zf), (200, zb + gh + 20), (-15, zb + gh + 20), (-15, zb + gh),
                   (120, zb + gh), (120, zb - gh), (-15, zb - gh), (-15, zb - gh - 20), (120, zb - gh - 20)]
    arm = Plate("HS-04", "Blade guide arm", "S355J2", "laser", t=20, outline=arm_outline,
                holes=[(0, zb + gh + 10, 11), (22, zb + gh + 10, 11), (0, zb - gh - 10, 11),
                       (22, zb - gh - 10, 11)])
    foot = Plate("HS-05", "Blade guide foot", "S355J2", "laser", t=15, outline=rect(0, 0, 120, 90),
                 holes=[(15, 15, 14), (105, 15, 14), (15, 75, 14), (105, 75, 14)])
    holder = Plate("HS-06", "Guide pad holder (carbide pad seat, adjusting screws)", "S355J2", "machined",
                   t=L.guide_block_len_y, outline=rect(0, 0, 47, gh - 0.6),
                   holes=[(15, (gh - 0.6) / 2, 9), (35, (gh - 0.6) / 2, 9)])
    for s in (-1, 1):
        y = s * L.guide_y
        sa.add_spec(arm, (0, y + 10, 0), X, Z, f"HS-04_guide_arm_{s:+d}")
        sa.add_spec(foot, (100, y - 45, z1), X, Y, f"HS-05_guide_foot_{s:+d}")
        sa.add_spec(holder, (-15, y + L.guide_block_len_y / 2, zb + L.blade_t / 2 + 0.05), X, Z,
                    f"HS-06_pad_holder_up_{s:+d}")
        sa.add_spec(holder, (-15, y + L.guide_block_len_y / 2, zb - gh), X, Z, f"HS-06_pad_holder_low_{s:+d}")
        sa.add(box(34.2, 74, y - 20, y + 20, zb - 15, zb + 15), f"guide_backup_bearing_{s:+d}",
               cots="bearing", color_key="pneumatic")
    return sa


# ============================================================================ wheels
def _wheel(sa: SubAssembly, side: int, shaft: Turned, tag: str) -> None:
    y, z = side * L.y_wheel, L.z_wheel
    r0, r1 = L.rim_front_x, L.rim_front_x + L.rim_width
    kw = dict(material="cast_iron", color_key="wheel", make=False)
    sa.add(ring_x(L.wheel_d - 10, L.wheel_d - 10 - 2 * L.rim_depth, r0, r1, y, z), f"{tag}_flywheel_rim", **kw)
    sa.add(ring_x(L.wheel_d, L.wheel_d - 10, r0, r1, y, z), f"{tag}_tyre_PU", material="pu",
           color_key="roller", make=False)
    sa.add(ring_x(L.wheel_d - 10 - 2 * L.rim_depth, L.hub_d, L.x_wheel - L.web_t / 2,
                  L.x_wheel + L.web_t / 2, y, z), f"{tag}_flywheel_web", **kw)
    sa.add(ring_x(L.hub_d, L.wheel_shaft_d, L.x_wheel - L.hub_len / 2, L.x_wheel + L.hub_len / 2, y, z),
           f"{tag}_flywheel_hub", **kw)
    sa.add_spec(shaft, (-30, y, z), X, Y, f"{shaft.pn}_{tag}_shaft")
    for bx in L.bearing_x:
        sa.add(box(bx - 35, bx + 35, y - 120, y + 120, z - 70, z + 70)
               - cyl_x(L.wheel_shaft_d, bx - 36, bx + 36, y, z), f"{tag}_pillow_block_UCP212_{bx:.0f}",
               cots="bearing", color_key="head")


def drive_wheel() -> SubAssembly:
    sa = SubAssembly("drive_wheel", "wheel")
    shaft = Turned("CH-01", "Drive wheel shaft", "C45", "turned",
                   segments=[(L.wheel_shaft_d, 361.0), (55.0, 110.0)],
                   features="keyways: hub 18x11 (Ø60), pulley 16x10 (Ø55); h6 bearing seats")
    _wheel(sa, -1, shaft, "drive")
    sa.add(ring_x(L.wheel_pulley_d + 10, L.wheel_shaft_d, L.pulley_x0, L.pulley_x0 + L.pulley_len,
                  -L.y_wheel, L.z_wheel), "wheel_pulley_SPB400x4", cots="wheel_pulley", color_key="head")
    return sa


def idler_wheel_carriage() -> SubAssembly:
    sa = SubAssembly("idler_wheel_carriage", "wheel")
    shaft = Turned("CH-02", "Idler wheel shaft", "C45", "turned", segments=[(L.wheel_shaft_d, 360.0)],
                   features="keyway hub 18x11; h6 bearing seats")
    _wheel(sa, +1, shaft, "idler")
    z1 = L.head_beam_z[1]
    y = L.y_wheel
    for gx in (150.0, 300.0):   # linear guides along Y (size 25)
        sa.add(box(gx - 12, gx + 12, y - 140, y + 140, z1, z1 + 25), f"linear_rail_25_{gx:.0f}",
               cots="bearing", color_key="pneumatic")
        sa.add(box(gx - 25, gx + 25, y - 90, y + 90, z1 + 25, z1 + 40), f"linear_block_25_{gx:.0f}",
               cots="bearing", color_key="pneumatic")
    holes = [(45, 28, 18), (45, 212, 18), (165, 28, 18), (165, 212, 18)]           # pillow blocks M16
    holes += [(u, v, 9) for u in (12, 48, 162, 198) for v in (60, 180)]             # linear blocks M8
    plate = Plate("CH-03", "Tension carriage plate", "S355J2", "laser", t=15, outline=rect(0, 0, 210, 240),
                  holes=holes)
    sa.add_spec(plate, (120, y - 120, z1 + 40), X, Y)
    z_rod = z1 + 40
    lug = Plate("CH-04", "Carriage tension-rod lug (M24)", "S355J2", "laser", t=20,
                outline=rect(190, z_rod - 30, 250, z_rod + 30), holes=[(220, z_rod, 21)])
    sa.add_spec(lug, (0, y + 140, 0), X, Z)
    return sa


# ============================================================================ blade
def blade() -> SubAssembly:
    sa = SubAssembly("blade", "blade")
    w, t, yw = L.blade_w, L.blade_t, L.y_wheel
    kw = dict(make=False)
    sa.add(box(0, w, -yw, yw, L.z_blade - t / 2, L.z_blade + t / 2), "blade_cutting_strand", **kw)
    sa.add(box(0, w, -yw, yw, L.z_return_strand - t / 2, L.z_return_strand + t / 2), "blade_return_strand", **kw)
    for s in (-1, 1):
        arc = ring_x(L.wheel_d + 2 * t, L.wheel_d, 0, w, s * yw, L.z_wheel)
        half = box(-1, w + 1, s * yw, s * (yw + L.r_wheel + 10), L.z_wheel - L.r_wheel - 10,
                   L.z_wheel + L.r_wheel + 10)
        sa.add(arc & half, f"blade_wrap_{'L' if s < 0 else 'R'}", **kw)
    return sa


# ============================================================================ housings
def _housing_dims():
    t = L.housing_wall
    yi, yo = L.housing_y_in, L.housing_y_out
    z0, z1 = L.housing_z
    xd0 = L.housing_x[0]                 # door outer face
    xb1 = L.housing_x[1]                 # back plate outer face
    xw0, xw1 = xd0 + t, xb1 - t          # wrapper width (X)
    return t, yi, yo, z0, z1, xd0, xb1, xw0, xw1


def wheel_housings() -> SubAssembly:
    sa = SubAssembly("wheel_housings", "guard")
    t, yi, yo, z0, z1, xd0, xb1, xw0, xw1 = _housing_dims()
    W, H = yo - yi, z1 - z0
    width = xw1 - xw0
    back = Plate("WH-03", "Wheel housing back plate", "S235JR", "laser", t=t, outline=rect(0, 0, W, H),
                 holes=[(L.y_wheel - yi, L.z_wheel - z0, 91)])
    door = Plate("WH-04", "Wheel housing door (hinged, interlocked)", "S235JR", "laser", t=t,
                 outline=rect(0, 0, W, H),
                 holes=[(W - 25, 100, 9), (W - 25, 130, 9), (W - 25, H - 130, 9), (W - 25, H - 100, 9),
                        (30, H / 2, 22)],
                 cutouts=[rect(20, H / 2 + 90, 50, H / 2 + 170)])
    for s, side in ((-1, "L"), (1, "R")):
        spig = 120.0 if s < 0 else 80.0          # band-exit (drive) side collects the chips
        segs = [W, H, W, H]
        wr = Bent(f"WH-0{1 if s < 0 else 2}", f"Wheel housing wrapper {side} (seam at inner-bottom corner)",
                  "S235JR", "press_brake", t=t, width=width, segs=segs, angles=[90, 90, 90])
        x3 = wr.seg_start(3)
        cut = []
        for zs in (L.z_blade, L.z_return_strand):
            d = z1 - zs
            w0, w1 = ((-5 - xw0), (L.blade_w + 11 - xw0)) if s > 0 else ((xw1 - (L.blade_w + 11)), (xw1 + 5))
            cut.append(rect(x3 + d - 10, w0, x3 + d + 10, w1))
        wr.cutouts_flat = cut
        wr.holes_flat = [(L.y_wheel - yi, width / 2, spig + 1)]
        if s > 0:
            sa.add_spec(wr, (xw0, yi, z0), Y, Z, f"WH-02_wrapper_R")
            sa.add_spec(back, (xb1 - t, yi, z0), Y, Z, "WH-03_back_R")
            sa.add_spec(door, (xd0, yi, z0), Y, Z, "WH-04_door_R")
        else:
            sa.add_spec(wr, (xw1, -yi, z0), NY, Z, f"WH-01_wrapper_L")
            sa.add_spec(back, (xb1, -yi, z0), NY, Z, "WH-03_back_L")
            sa.add_spec(door, (xd0 + t, -yi, z0), NY, Z, "WH-04_door_L")
        xc = (xw0 + xw1) / 2
        sa.add(cyl_z(spig, z0 - 80, z0, xc, s * L.y_wheel) - cyl_z(spig - 4, z0 - 81, z0 + 1, xc, s * L.y_wheel),
               f"extraction_spigot_D{spig:.0f}_{side}", cots="bearing", color_key="extraction")
    return sa


# ============================================================================ cutting drive
def cutting_drive() -> SubAssembly:
    sa = SubAssembly("cutting_drive", "motor")
    my, mz = L.motor_axis_yz
    sa.add(cyl_x(L.motor_body_d, L.motor_x0, L.motor_x0 + L.motor_body_len, my, mz),
           "cutting_motor_18k5_IEC180M_brake", cots="cutting_motor")
    sa.add(box(L.motor_x0 + 150, L.motor_x0 + 400, my - 120, my + 120, mz + 170, mz + 260),
           "cutting_motor_terminal_box", material="aluminium", make=False)
    sa.add(cyl_x(48, L.pulley_x0 - 5, L.motor_x0, my, mz), "cutting_motor_shaft", make=False)
    sa.add(ring_x(L.motor_pulley_d + 10, 48, L.pulley_x0, L.pulley_x0 + L.pulley_len, my, mz),
           "motor_pulley_SPB160x4", cots="motor_pulley", color_key="head")
    # slide base, slots along Y for belt tensioning (IEC 180M feet: A=279, B=241, C=121, K=15)
    fx = [L.motor_x0 + 121, L.motor_x0 + 121 + 241]
    fy = [my - 139.5, my + 139.5]
    x0b, y0b = L.motor_x0 + 20, my - 200
    slots = []
    for u in (x - x0b for x in fx):
        for v in (y - y0b for y in fy):          # 40 mm slots, long axis along Y
            slots.append([(u + (q[1] - v), v + (q[0] - u)) for q in obround_pts(u, v, 40, 16)])
    base = Plate("CD-01", "Cutting-motor slide base (belt tensioning slots)", "S235JR", "laser", t=20,
                 outline=rect(0, 0, 660, 400), cutouts=slots,
                 holes=[(40, 100, 14), (40, 300, 14), (620, 100, 14), (620, 300, 14)])
    sa.add_spec(base, (x0b, y0b, 60), X, Y)
    # belt guard: wrapper + front/back plates
    gx0, gx1 = L.pulley_x0 - 10, L.pulley_x0 + L.pulley_len + 15
    gy_in, gy_out = -L.housing_y_in + 40, -L.y_wheel - 225
    gz0, gz1 = mz - 100, L.z_wheel + 225
    tg = 2.0
    Wg, Hg = gy_in - gy_out, gz1 - gz0
    wrap = Bent("BG-01", "Belt guard wrapper", "S235JR", "press_brake", t=tg, width=(gx1 - gx0) - 2 * tg,
                segs=[Wg, Hg, Wg, Hg], angles=[90, 90, 90])
    sa.add_spec(wrap, (gx1 - tg, gy_in, gz0), NY, Z, "BG-01_wrapper", color_key="guard")
    front = Plate("BG-02", "Belt guard front plate", "S235JR", "laser", t=tg, outline=rect(0, 0, Wg, Hg),
                  holes=[(gy_in + L.y_wheel, L.z_wheel - gz0, 70)])
    back = Plate("BG-03", "Belt guard back plate", "S235JR", "laser", t=tg, outline=rect(0, 0, Wg, Hg),
                 holes=[(gy_in - my, mz - gz0, 60)])
    sa.add_spec(front, (gx0 + tg, gy_in, gz0), NY, Z, "BG-02_front", color_key="guard")
    sa.add_spec(back, (gx1, gy_in, gz0), NY, Z, "BG-03_back", color_key="guard")
    return sa


# ============================================================================ tensioner
def tensioner_geometry() -> dict:
    y_carr = L.y_wheel + 140                      # outboard face of the rod lug
    y_lev = L.housing_y_out + 40                  # inner edge of the lever
    y_lc = y_lev + 40                             # lever centre line (80 wide)
    z_rod = L.head_beam_z[1] + 40
    z_piv = z_rod + 170.0
    z_cyl = z_piv - L.tension_ratio * (z_piv - z_rod)
    return dict(y_carr=y_carr, y_lev=y_lev, y_lc=y_lc, z_rod=z_rod, z_piv=z_piv, z_cyl=z_cyl)


def tensioner() -> SubAssembly:
    """Double lever 1:ratio outboard of the idler housing: pivot on top, tension rod to the
    carriage, cylinder at the bottom pushing the lever outwards (+Y) -> carriage pulled outwards."""
    sa = SubAssembly("tensioner", "pneumatic")
    g = tensioner_geometry()
    x = 220.0
    yc, zr, zp, zc = g["y_lc"], g["z_rod"], g["z_piv"], g["z_cyl"]
    z1 = L.head_beam_z[1]
    lever = Plate("TN-01", "Tension lever plate (pair)", "S355J2", "laser", t=15,
                  outline=rect(yc - 40, zc - 40, yc + 40, zp + 40),
                  holes=[(yc, zp, 25.5), (yc, zr, 20.5), (yc, zc, 20.5)])
    for xf in (197.0, 228.0):
        sa.add_spec(lever, (xf, 0, 0), Y, Z, f"TN-01_lever_{xf:.0f}", color_key="head")
    yb0 = L.head_beam_half_len - 25
    lug = Plate("TN-02", "Lever pivot lug (pair)", "S355J2", "laser", t=12,
                outline=[(yb0, z1), (L.head_beam_half_len, z1), (L.head_beam_half_len, zp - 30),
                         (yc + 30, zp - 30), (yc + 30, zp + 30), (yb0, zp + 30)],
                holes=[(yc, zp, 25.5)])
    for xf in (182.0, 246.0):
        sa.add_spec(lug, (xf, 0, 0), Y, Z, f"TN-02_pivot_lug_{xf:.0f}", color_key="head")
    pin_p = Turned("TN-03", "Lever pivot pin Ø25 (circlips)", "C45", "turned", segments=[(25.0, 80.0)])
    sa.add_spec(pin_p, (180, yc, zp), X, Y, "TN-03_pivot_pin", color_key="pneumatic")
    rod = Turned("TN-04", "Tension rod (M24 one end, eye end welded)", "C45", "turned",
                 segments=[(30.0, yc - 33 - g["y_carr"])])
    sa.add_spec(rod, (x, g["y_carr"], zr), Y, X, "TN-04_tension_rod", color_key="head")
    eye = Plate("TN-05", "Rod / cylinder eye (machined)", "S355J2", "machined", t=14,
                outline=rect(0, 0, 53, 40), holes=[(33, 20, 20.5)])
    sa.add_spec(eye, (213, yc - 33, zr - 20), Y, Z, "TN-05_rod_eye")
    sa.add_spec(eye, (213, yc - 33, zc - 20), Y, Z, "TN-05_cylinder_eye")
    pin_r = Turned("TN-06", "Clevis pin Ø20 (circlips)", "C45", "turned", segments=[(20.0, 52.0)])
    for z in (zr, zc):
        sa.add_spec(pin_r, (194, yc, z), X, Y, f"TN-06_pin_{z:.0f}", color_key="pneumatic")
    body_len = L.tension_stroke + 120
    sq = L.tension_bore + 20
    y_rod = g["y_lev"] - 5
    sa.add(box(x - sq / 2, x + sq / 2, y_rod - body_len, y_rod, zc - sq / 2, zc + sq / 2),
           f"tension_cylinder_ISO15552_D{L.tension_bore:.0f}x{L.tension_stroke:.0f}", cots="tension_cylinder")
    sa.add(cyl_y(40, y_rod, yc - 33, x, zc), "tension_cylinder_rod", make=False)
    yb = y_rod - body_len
    brk = Plate("TN-07", "Tension cylinder rear bracket", "S355J2", "laser", t=20,
                outline=rect(160, L.base_tube[1], 280, zc + sq / 2),
                holes=[(x - 55, zc - 55, 14), (x + 55, zc - 55, 14), (x - 55, zc + 55, 14), (x + 55, zc + 55, 14)])
    sa.add_spec(brk, (0, yb, 0), X, Z, "TN-07_cylinder_bracket", color_key="head")
    return sa
