"""Hold-down rollers (guided cylinders) and portal, tunnel guards, chip hopper + extraction.
Phase 2b: make parts as manufacturing specs (parts_lib). Units mm."""
from __future__ import annotations

import math

from build123d import Vector

from cad_lib import SubAssembly, box, cyl_x, cyl_y, cyl_z, rhs_x, rhs_z
from layout_params import L
from parts_lib import Bent, Plate, Tray, Turned, rect, rhs_member, round_tube_member

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
NX, NY, NZ = (-1, 0, 0), (0, -1, 0), (0, 0, -1)


# ============================================================================ hold-down
def hold_down_geometry() -> dict:
    zr = L.z_roller_nom
    r_hi = L.z_bed_nom + L.pallet_h_max + 20 + L.roller_d / 2      # roller axis, cylinder retracted
    block_h, yoke_t, guide_h = 50.0, 12.0, 35.0
    z_cb = r_hi + block_h / 2 + yoke_t + guide_h                    # cylinder body bottom (fixed)
    z_ct = z_cb + L.hd_stroke + 80
    return dict(zr=zr, block_h=block_h, yoke_t=yoke_t, guide_h=guide_h, z_cb=z_cb, z_ct=z_ct)


def hold_down() -> SubAssembly:
    sa = SubAssembly("hold_down", "roller")
    g = hold_down_geometry()
    zr, z_cb, z_ct = g["zr"], g["z_cb"], g["z_ct"]
    hw = L.clear_width / 2
    yc = L.hd_cyl_y
    body = L.hd_bore + 12
    tube = round_tube_member("HD-01", "Hold-down roller tube (PU coated 5 mm after welding)",
                             L.roller_d, 8, 2 * (hw - 10))
    disc = Plate("HD-02", "Roller end disc (bearing 6206 seat)", "S235JR", "laser", t=15,
                 outline=[(67 * math.cos(a * math.pi / 18), 67 * math.sin(a * math.pi / 18)) for a in range(36)],
                 holes=[(0, 0, 62)])
    axle = Turned("HD-03", "Roller axle", "C45", "turned", segments=[(30.0, 2 * (yc + 25))],
                  features="bearing seats Ø30 k6 at ±675; flats for anti-rotation in the axle blocks")
    block = Plate("HD-04", "Roller axle block (machined)", "S355J2", "machined", t=50,
                  outline=rect(0, 0, 60, g["block_h"]), holes=[(30, g["block_h"] / 2, 30)])
    yoke = Plate("HD-05", "Guided-cylinder yoke plate", "S355J2", "laser", t=g["yoke_t"],
                 outline=rect(0, 0, 100, 52), holes=[(50, 26, 17), (12, 26, 16.5), (88, 26, 16.5)])
    xbar = Plate("HD-06", "Cylinder crossbar (flat bar 100x12)", "S235JR", "laser", t=12,
                 outline=rect(0, 0, 100, 2 * (yc + 26)),
                 holes=[(50 + dx, yc + 26 + s * yc + dy, 11) for s in (-1, 1) for dx in (-19, 19) for dy in (-19, 19)])
    for x in L.roller_x:
        sa.add(cyl_y(L.roller_d, -(hw - 10), hw - 10, x, zr) - cyl_y(L.roller_d - 16, -hw, hw, x, zr),
               f"HD-01_roller_tube_{x:.0f}", spec=tube)
        for s in (-1, 1):
            sa.add_spec(disc, (x, s * (hw - 25), zr), X, Z, f"HD-02_end_disc_{x:.0f}_{s:+d}")
        sa.add_spec(axle, (x, -(yc + 25), zr), Y, X, f"HD-03_axle_{x:.0f}")
        for s in (-1, 1):
            y = s * yc
            sa.add_spec(block, (x - 30, y + 25, zr - g["block_h"] / 2), X, Z, f"HD-04_axle_block_{x:.0f}_{s:+d}",
                        color_key="pneumatic")
            zy = zr + g["block_h"] / 2
            sa.add_spec(yoke, (x - 50, y - 26, zy), X, Y, f"HD-05_yoke_{x:.0f}_{s:+d}", color_key="pneumatic")
            zg = z_cb - g["guide_h"]
            sa.add(cyl_z(L.hd_rod, zy + g["yoke_t"], zg, x, y), f"hd_cylinder_rod_{x:.0f}_{s:+d}",
                   color_key="pneumatic", make=False)
            for dx in (-38, 38):
                sa.add(cyl_z(16, zy + g["yoke_t"], zy + g["yoke_t"] + 180, x + dx, y), f"guide_rod_D16_{x:.0f}_{s:+d}_{dx:+d}",
                       color_key="pneumatic", make=False)
            sa.add(box(x - 50, x + 50, y - body / 2, y + body / 2, zg, z_cb)
                   - cyl_z(17, zg - 1, z_cb + 1, x - 38, y) - cyl_z(17, zg - 1, z_cb + 1, x + 38, y),
                   f"guide_unit_FENG-40_{x:.0f}_{s:+d}", cots="hd_cylinder", color_key="pneumatic")
            sa.add(box(x - body / 2, x + body / 2, y - body / 2, y + body / 2, z_cb, z_ct),
                   f"hd_cylinder_ISO15552_D{L.hd_bore:.0f}x{L.hd_stroke:.0f}_{x:.0f}_{s:+d}", cots="hd_cylinder",
                   color_key="pneumatic")
        sa.add_spec(xbar, (x - 50, -(yc + 26), z_ct), X, Y, f"HD-06_crossbar_{x:.0f}", color_key="frame")
    zt = L.portal_top_z
    bh = 80.0
    beam = rhs_member("HD-07", "Portal beam", 40, bh, 4, (L.portal_post_x[1] + 20) - (L.portal_post_x[0] - 20))
    post = rhs_member("HD-08", "Portal post", 40, 40, 3, (zt - bh) - L.base_tube[1])
    for s in (-1, 1):
        sa.add(rhs_x(40, bh, 4, L.portal_post_x[0] - 20, L.portal_post_x[1] + 20, s * yc, zt - bh / 2),
               f"HD-07_portal_beam_{s:+d}", spec=beam, color_key="frame")
        for x in L.portal_post_x:
            sa.add(rhs_z(40, 40, 3, L.base_tube[1], zt - bh, x, s * L.portal_post_y), f"HD-08_post_{x:.0f}_{s:+d}",
                   spec=post, color_key="frame")
    return sa


# ============================================================================ guards
def guards() -> SubAssembly:
    sa = SubAssembly("guards", "guard")
    x0, x1 = L.tunnel_x
    yw = L.tunnel_wall_y
    t = L.sheet_t
    zr = L.tunnel_roof_z
    zw0 = L.z_bed_nom - 50
    H = zr - zw0
    fl = 25.0
    for s, side, pn in ((1, "R", "TG-01"), (-1, "L", "TG-02")):
        wall = Bent(pn, f"Tunnel side wall {side}", "S235JR", "press_brake", t=t, width=x1 - x0,
                    segs=[fl, H], angles=[90])
        x_w = wall.seg_start(1)
        d0, d1 = zr - (L.z_blade + 10), zr - (L.z_blade - 10)
        w0, w1 = ((-5 - x0), (L.blade_w + 11 - x0)) if s > 0 else ((x1 - (L.blade_w + 11)), (x1 + 5))
        wall.cutouts_flat = [rect(x_w + d0, w0, x_w + d1, w1)]
        if s > 0:
            sa.add_spec(wall, (x0, yw + fl, zr), NY, NZ, f"{pn}_side_wall")
        else:
            sa.add_spec(wall, (x1, -(yw + fl), zr), Y, NZ, f"{pn}_side_wall")
    Wr = (x1 + 2) - (x0 - 2)
    Hr = yw + fl + 3
    roof = Tray("TG-03", "Tunnel roof panel (pair, bolted along the centre seam)", "S235JR", "press_brake",
                t=t, W=Wr, H=Hr, f=25.0)
    sa.add_spec(roof, (x0 - 2, Hr, zr + t), X, NY, "TG-03_roof_R")
    sa.add_spec(roof, (x0 - 2, 0, zr + t), X, NY, "TG-03_roof_L")
    hw = L.clear_width / 2
    zo0, zo1 = L.tunnel_open_z
    end = Plate("TG-04", "Tunnel end wall (opening 215 mm high, strip curtain)", "S235JR", "laser", t=t,
                outline=[(-yw, L.z_bed_nom - 5), (-(hw + 30), L.z_bed_nom - 5), (-(hw + 30), zo1), (hw + 30, zo1),
                         (hw + 30, L.z_bed_nom - 5), (yw, L.z_bed_nom - 5), (yw, zr), (-yw, zr)],
                holes=[(y, zr - 15, 9) for y in (-600, -200, 200, 600)] + [(y, zo1 + 20, 9) for y in (-650, 0, 650)])
    sa.add_spec(end, (x1 - t, 0, 0), Y, Z, "TG-04_end_wall_outfeed")
    # infeed: cut-out up to the trip-flap hinge line; the flap closes Z zo1..ztf (SF-04)
    ztf = L.trip_flap_top_z
    end_in = Plate("TG-06", "Tunnel end wall infeed (opening + trip-flap cut-out)", "S235JR", "laser", t=t,
                   outline=[(-yw, L.z_bed_nom - 5), (-(hw + 30), L.z_bed_nom - 5), (-(hw + 30), ztf), (hw + 30, ztf),
                            (hw + 30, L.z_bed_nom - 5), (yw, L.z_bed_nom - 5), (yw, zr), (-yw, zr)],
                   holes=[(y, zr - 15, 9) for y in (-600, -200, 200, 600)] + [(y, ztf + 20, 9) for y in (-650, 0, 650)]
                   + [(s_ * L.trip_flap_hinge_y + dy, ztf + dz, 6.6) for s_ in (-1, 1) for dy in (-20, 20)
                      for dz in (25, 55)])
    sa.add_spec(end_in, (x0, 0, 0), Y, Z, "TG-06_end_wall_infeed")
    ft = L.trip_flap_t
    flap = Plate("TF-01", "Trip flap (hangs on 2 safety hinge switches, swings into the tunnel)", "S235JR",
                 "laser", t=ft, outline=rect(-(hw + 25), zo1 + 2, hw + 25, ztf - 2),
                 holes=[(s_ * L.trip_flap_hinge_y + dy, ztf - 22, 6.6) for s_ in (-1, 1) for dy in (-20, 20)])
    sa.add_spec(flap, (x0 + t + 1, 0, 0), Y, Z, "TF-01_trip_flap")
    for s_ in (-1, 1):
        yh = s_ * L.trip_flap_hinge_y
        sa.add(box(x0 + t, x0 + t + 30, yh - 35, yh + 35, ztf, ztf + 75), f"trip_flap_safety_hinge_switch_{s_:+d}",
               cots="hinge_switch", color_key="guard")
    zs = L.z_return_strand
    rg = Bent("TG-05", "Return-strand guard channel", "S235JR", "press_brake", t=t,
              width=2 * (L.housing_y_in - 3), segs=[58.0, 50.0, 58.0], angles=[90, 90])
    sa.add_spec(rg, (L.blade_w + 12, L.housing_y_in - 3, zs + 25), NX, NZ, "TG-05_return_strand_guard")
    return sa


# ============================================================================ extraction
def _quad_plate(pn, name, t, P, outward, holes3d=()):
    """Plate on the planar quad P = [B0, B1, T1, T0] (bottom edge B0->B1, top edge T0->T1);
    thickness grows on the outward side of the mould surface."""
    B0, B1, T1, T0 = [Vector(*p) for p in P]
    u = (B1 - B0).normalized()
    w = u.cross(T0 - B0).normalized()
    if w.dot(Vector(*outward)) < 0:
        B0, B1, T1, T0 = B1, B0, T0, T1
        u = (B1 - B0).normalized()
        w = u.cross(T0 - B0).normalized()
    v = w.cross(u)

    def uv(p):
        d = Vector(*p) - B0
        return (d.dot(u), d.dot(v))
    plate = Plate(pn, name, "S235JR", "laser", t=t, outline=[uv(p) for p in (B0, B1, T1, T0)],
                  holes=[(*uv(c), d) for c, d in holes3d])
    return plate, (B0.X, B0.Y, B0.Z), (u.X, u.Y, u.Z), (v.X, v.Y, v.Z)


def extraction() -> SubAssembly:
    sa = SubAssembly("extraction", "extraction")
    x0t, x1t, hyt, zt = L.hopper_top
    x0b, x1b, hyb, zb = L.hopper_bot
    T = {k: v for k, v in (("1", (x0t, -hyt, zt)), ("2", (x1t, -hyt, zt)), ("3", (x1t, hyt, zt)), ("4", (x0t, hyt, zt)))}
    B = {k: v for k, v in (("1", (x0b, -hyb, zb)), ("2", (x1b, -hyb, zb)), ("3", (x1b, hyb, zb)), ("4", (x0b, hyb, zb)))}
    za = L.duct_axis_z
    xa = x1b + (za - zb) / (zt - zb) * (x1t - x1b)
    db = L.hopper_branch_d
    faces = [
        ("EX-01", "Hopper front plate", [B["1"], B["4"], T["4"], T["1"]], NX, ()),
        ("EX-02", "Hopper back plate (extraction spigot)", [B["2"], B["3"], T["3"], T["2"]], X, (((xa, 0, za), db + 1),)),
        ("EX-03", "Hopper side plate (pair, mirrored)", [B["1"], B["2"], T["2"], T["1"]], NY, ()),
        ("EX-03", "Hopper side plate (pair, mirrored)", [B["4"], B["3"], T["3"], T["4"]], Y, ()),
    ]
    for pn, name, quad, out, holes in faces:      # mirrored side plates share the pn (flip over)
        plate, o, u, v = _quad_plate(pn, name, 3.0, quad, out, holes)
        sa.add_spec(plate, o, u, v, f"{pn}_{'R' if out == Y else 'L' if out == NY else 'F' if out == NX else 'B'}")
    fw, ft = 40.0, 6.0
    fb_fb = Plate("EX-08", "Hopper top flange, front/back (flat bar 40x6)", "S235JR", "laser", t=ft,
                  outline=rect(0, 0, fw, 2 * (hyt + fw)), holes=[(20, 40, 9), (20, hyt + fw, 9), (20, 2 * hyt + 40, 9)])
    fb_sd = Plate("EX-09", "Hopper top flange, side (flat bar 40x6)", "S235JR", "laser", t=ft,
                  outline=rect(0, 0, x1t - x0t, fw))
    sa.add_spec(fb_fb, (x0t - fw, -(hyt + fw), zt), X, Y, "EX-08_flange_front")
    sa.add_spec(fb_fb, (x1t, -(hyt + fw), zt), X, Y, "EX-08_flange_back")
    sa.add_spec(fb_sd, (x0t, hyt, zt), X, Y, "EX-09_flange_R")
    sa.add_spec(fb_sd, (x0t, -(hyt + fw), zt), X, Y, "EX-09_flange_L")
    sup_b = Plate("EX-06", "Hopper rear support (on head beam)", "S235JR", "laser", t=10,
                  outline=rect(x1t + 5, L.head_beam_z[1], x1t + 35, zt))
    sup_f = Plate("EX-07", "Hopper front support (on base rail)", "S235JR", "laser", t=10,
                  outline=rect(x0t - 35, L.base_tube[1], x0t - 5, zt))
    for s in (-1, 1):
        sa.add_spec(sup_b, (0, s * 400 + 5, 0), X, Z, f"EX-06_rear_support_{s:+d}")
        sa.add_spec(sup_f, (0, s * L.base_rail_y + 5, 0), X, Z, f"EX-07_front_support_{s:+d}")
    drawer = Tray("EX-05", "Nail drawer (pull-out, handle hole)", "S235JR", "press_brake", t=2.0,
                  W=(x1b - x0b) + 20, H=2 * hyb + 20, f=120.0)
    sa.add_spec(drawer, (x0b - 10, -(hyb + 10), zb - 120), X, Y, "EX-05_nail_drawer")
    # branch duct hopper -> manifold, manifold -> plant connection (COTS spiral duct)
    xm0, xm1 = L.duct_end_x - 150, L.duct_end_x + 150
    sa.add(cyl_x(db, xa, xm0, 0, za) - cyl_x(db - 2, xa - 1, xm0 + 1, 0, za), f"spiral_duct_D{db:.0f}_hopper",
           make=False)
    sa.add(box(xm0, xm1, -150, 150, za - 150, za + 140), "extraction_manifold_3in_1out", cots="bearing")
    d = L.duct_d
    sa.add(cyl_z(d, L.base_tube[1] + 40, za - 150, L.duct_end_x, 0)
           - cyl_z(d - 2, L.base_tube[1] + 39, za - 149, L.duct_end_x, 0), f"spiral_duct_D{d:.0f}_outlet", make=False)
    return sa
