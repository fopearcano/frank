"""
FRANK - Phase 2a layout parameters.

All CAD geometry is in MILLIMETRES (build123d native unit). Values that come
from the sizing are read from `01_sizing_calculations/frank_inputs.py` (inputs)
and `01_sizing_calculations/results/sizing_results.json` (computed results);
they are never re-typed here. This file only adds CAD-specific geometry
(section sizes, clearances, positions) — the single source for those.

Global coordinate system (origin on the floor):
  X  feed direction (pallets travel +X); X = 0 at the blade tooth tips
  Y  across the machine, band direction; Y = 0 on the machine centre line
  Z  up; Z = 0 floor
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
from dataclasses import dataclass, field

ROOT = pathlib.Path(__file__).resolve().parents[1]
SIZING = ROOT / "01_sizing_calculations"
sys.path.insert(0, str(SIZING))

import frank_inputs as FI  # noqa: E402

RES = json.loads((SIZING / "results" / "sizing_results.json").read_text())

MM = 1000.0  # m -> mm


@dataclass(frozen=True)
class Layout:
    # ------------------------------------------------------------- from sizing (mm)
    wheel_d: float = FI.HEAD.wheel_diameter * MM
    wheel_cd: float = RES["blade"]["wheel_center_distance"] * MM
    blade_w: float = FI.DESIGN_BLADE.width * MM
    blade_t: float = FI.DESIGN_BLADE.thickness * MM
    kerf: float = FI.DESIGN_BLADE.kerf * MM
    clear_width: float = FI.PROCESS.clear_cutting_width * MM
    guide_span: float = FI.PROCESS.guide_span * MM
    pallet_h_min: float = FI.PROCESS.pallet_height_min * MM
    pallet_h_max: float = FI.PROCESS.pallet_height_max * MM
    pusher_pitch: float = FI.PROCESS.pusher_pitch * MM
    chain_pitch: float = FI.FEED.chain_pitch * MM
    sprocket_pd: float = RES["feed"]["sprocket_pitch_diameter"] * MM
    sprocket_cd: float = RES["feed"]["lower_center_distance"] * MM
    board_t_min: float = FI.BED.board_thickness_min * MM
    board_t_max: float = FI.BED.board_thickness_max * MM
    bed_stroke: float = RES["bed_adjust"]["stroke"] * MM
    tension_bore: float = RES["pneumatics"]["tensioner"]["bore"] * MM
    tension_stroke: float = RES["pneumatics"]["tensioner"]["stroke"] * MM
    tension_ratio: float = RES["pneumatics"]["tensioner"]["ratio"]
    carriage_stroke: float = RES["pneumatics"]["tensioner"]["carriage_stroke"] * MM
    hd_bore: float = RES["pneumatics"]["hold_down"]["bore"] * MM
    hd_rod: float = RES["pneumatics"]["hold_down"]["rod"] * MM
    hd_stroke: float = RES["pneumatics"]["hold_down"]["stroke"] * MM
    duct_d: float = RES["extraction"]["outlet_d"] * MM
    hopper_branch_d: float = RES["extraction"]["branches"]["hopper"]["d"] * MM

    # ------------------------------------------------------------- CAD geometry (mm)
    z_bed_nom: float = 850.0          # conveyor top = deck-board underside (working height)
    board_t_nom: float = 22.0         # EPAL deck board
    rim_width: float = 50.0           # wheel rim along X
    rim_front_x: float = 6.0          # teeth overhang the tyre by 6 mm
    rim_depth: float = 40.0           # radial
    web_t: float = 20.0
    hub_d: float = 160.0
    hub_len: float = 100.0
    wheel_shaft_d: float = 60.0
    bearing_x: tuple = (165.0, 285.0)  # pillow blocks on the head beam
    pulley_x0: float = 330.0          # V-belt pulleys X range start (4 x SPB)
    pulley_len: float = 100.0
    wheel_pulley_d: float = FI.HEAD.wheel_pulley_d * MM
    motor_pulley_d: float = FI.HEAD.motor_pulley_d * MM
    housing_gap: float = 20.0         # wheel rim to housing inner wall (radial / lateral)
    tunnel_wall_y: float = 797.0      # inner face of the tunnel side walls
    housing_wall: float = 3.0
    housing_x: tuple = (-90.0, 110.0)
    guide_block_len_y: float = 70.0
    guide_block_h: float = 44.0
    head_beam_x: tuple = (120.0, 320.0)   # RHS 200x120x8 along Y
    head_beam_h: float = 120.0
    head_beam_half_len: float = 1330.0
    head_column_y: float = 1150.0         # columns under the head beam
    base_tube: tuple = (80.0, 120.0, 5.0)  # RHS b x h x t (h vertical)
    base_rail_y: float = 600.0            # longitudinal base rails at +/- Y
    motor_axis_yz: tuple = (-850.0, 260.0)  # cutting motor shaft (IEC 180M, inboard)
    motor_body_d: float = 360.0
    motor_body_len: float = 700.0
    motor_x0: float = 470.0
    # conveyor
    chain_y: float = 350.0                # chain strands at +/- Y
    tail_x: float = -2700.0               # infeed (idler) sprocket centre
    chain_h: float = 21.0
    chain_w: float = 33.0
    uhmw_t: float = 10.0
    channel: tuple = (65.0, 160.0, 7.5, 10.5)   # UPN 160: flange, height, web, flange thk
    side_frame: tuple = (50.0, 100.0, 4.0)      # RHS along X at the bed sides
    side_frame_gap_x: tuple = (-130.0, 230.0)   # cut-out for blade guides / housings
    cross_member_x: tuple = (-2600.0, -1800.0, -1000.0, -400.0, 600.0, 1300.0, 2000.0)
    pusher: tuple = (40.0, 30.0, 10.0)          # X x Y x Z, height < thinnest deck board
    jack_x: tuple = (-1800.0, -400.0, 1300.0)   # 2b: middle pair next to the cut (bed deflection)
    jack_body: tuple = (140.0, 140.0, 120.0)
    handwheel_xyz: tuple = (-2150.0, -900.0, 950.0)
    handwheel_d: float = FI.BED.handwheel_d * MM
    # hold-down
    roller_x: tuple = (-700.0, -300.0, 300.0, 700.0)
    roller_d: float = 150.0
    hd_cyl_y: float = 770.0
    portal_post_x: tuple = (-975.0, 1300.0)   # outfeed posts clear of the cutting motor
    portal_post_y: float = 776.0
    portal_top_z: float = 1479.0              # 2b: guided cylinders retracted at 165 mm pallets, RHS 80x40
    # guards
    tunnel_x: tuple = (-1000.0, 1325.0)
    tunnel_half_w: float = 800.0
    tunnel_roof_z: float = 1490.0
    tunnel_open_z: tuple = (845.0, 1060.0)      # opening height 215 mm
    # Phase 5 (D-20, SF-04): trip flap closing the infeed opening between Z 1060 and the new lintel,
    # hung on two safety hinge switches, swings into the tunnel when pushed
    trip_flap_top_z: float = 1200.0             # infeed end-wall cut-out top = hinge line
    trip_flap_t: float = 3.0
    trip_flap_hinge_y: float = 600.0
    sheet_t: float = 2.0
    # extraction
    hopper_top: tuple = (-250.0, 150.0, 690.0, 635.0)   # x0, x1, half_y, z (below lowered bed)
    hopper_bot: tuple = (-100.0, 40.0, 200.0, 450.0)
    duct_axis_z: float = 560.0
    duct_end_x: float = 1600.0
    # handling
    staging_x: tuple = (-4250.0, -2850.0)
    outfeed_table_x: tuple = (2250.0, 3450.0)
    return_table_y: tuple = (1750.0, 2350.0)
    return_table_x: tuple = (-2700.0, 2000.0)
    cabinet: tuple = (-1700.0, -900.0, -2050.0, -1650.0, 0.0, 2000.0)
    # FD-01 future turnover flipper: floor area kept free at the outfeed end (x0, x1, y0, y1, z0, z1)
    flipper_zone: tuple = (3450.0, 4950.0, -800.0, 1750.0, 0.0, 1500.0)

    # ------------------------------------------------------------- derived
    @property
    def r_wheel(self) -> float:
        return self.wheel_d / 2

    @property
    def z_blade(self) -> float:
        """Band mid-thickness of the cutting (upper) strand."""
        return self.z_bed_nom + self.board_t_nom + self.kerf / 2

    @property
    def z_wheel(self) -> float:
        return self.z_blade - self.r_wheel - self.blade_t / 2

    @property
    def z_return_strand(self) -> float:
        return self.z_wheel - self.r_wheel - self.blade_t / 2

    @property
    def y_wheel(self) -> float:
        return self.wheel_cd / 2

    @property
    def x_wheel(self) -> float:
        """Wheel mid-plane (rim centre along X)."""
        return self.rim_front_x + self.rim_width / 2

    @property
    def head_x(self) -> float:
        return self.tail_x + self.sprocket_cd

    @property
    def z_sprocket(self) -> float:
        return self.z_bed_nom - self.chain_h / 2 - self.sprocket_pd / 2

    @property
    def housing_y_in(self) -> float:
        return self.y_wheel - self.r_wheel - self.housing_gap

    @property
    def housing_y_out(self) -> float:
        return self.y_wheel + self.r_wheel + self.housing_gap + self.housing_wall

    @property
    def housing_z(self) -> tuple:
        h = self.r_wheel + self.housing_gap + 40.0
        return (self.z_wheel - h, self.z_wheel + h)

    @property
    def guide_y(self) -> float:
        return self.guide_span / 2

    @property
    def head_beam_z(self) -> tuple:
        """Beam top = wheel axis - pillow-block centre height (70) - carriage/spacer (55)."""
        top = self.z_wheel - 70.0 - 55.0
        return (top - self.head_beam_h, top)

    @property
    def z_roller_nom(self) -> float:
        return self.z_bed_nom + 144.0 + self.roller_d / 2


L = Layout()

# Materials (density kg/m3) and display colours
DENSITY = {"steel": 7850.0, "cast_iron": 7200.0, "uhmw": 950.0, "pu": 1200.0,
           "rubber": 1200.0, "aluminium": 2700.0, "wood": 550.0}
COLORS = {
    "frame": (0.30, 0.33, 0.36), "head": (0.55, 0.58, 0.62), "wheel": (0.20, 0.20, 0.22),
    "blade": (0.85, 0.85, 0.90), "guard": (0.93, 0.80, 0.10), "conveyor": (0.25, 0.40, 0.65),
    "chain": (0.10, 0.10, 0.10), "uhmw": (0.95, 0.95, 0.95), "motor": (0.15, 0.45, 0.35),
    "pneumatic": (0.70, 0.72, 0.75), "roller": (0.85, 0.45, 0.10), "extraction": (0.60, 0.60, 0.60),
    "handling": (0.45, 0.47, 0.50), "cabinet": (0.88, 0.88, 0.85), "pallet": (0.80, 0.62, 0.38),
    "pallet_env": (0.95, 0.75, 0.45),
}

# COTS masses where the envelope volume is not representative [kg]
COTS_MASS = {
    "cutting_motor": 165.0,      # IEC 180M 18.5 kW IE3 typical
    "feed_gearmotor": 45.0,      # 1.5 kW helical-bevel i=40 typical
    "tension_cylinder": 14.0,
    "hd_cylinder": 1.6,
    "screw_jack": 12.0,
    "cabinet": 180.0,
    "bearing": 6.0,
    "wheel_pulley": 28.0,        # SPB 400 x 4 grooves, cast iron
    "motor_pulley": 6.0,         # SPB 160 x 4 grooves
    "hinge_switch": 0.5,         # safety hinge switch (trip flap)
}
