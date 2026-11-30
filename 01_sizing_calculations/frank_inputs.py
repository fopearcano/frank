"""
FRANK - Automatic horizontal band-saw pallet dismantler.
Phase 1 design inputs: the SINGLE SOURCE OF TRUTH for all sizing scripts.

Unit convention: SI base units (m, kg, s, N, Pa, W) unless the identifier
carries an explicit unit suffix (_mm, _bar, _rpm, _kW, _m_min, _NL_min ...).

Every value that is not a customer specification is tagged ASSUMPTION in the
comment and must be confirmed with supplier data or tests before release.
"""
from __future__ import annotations

from dataclasses import dataclass

G = 9.81            # [m/s^2]
P_ATM_BAR = 1.013   # [bar abs] reference for normal litres (NL)


# =============================================================================
# Materials and cutting-model constants
# =============================================================================
@dataclass(frozen=True)
class NailSpec:
    name: str
    d: float        # shank diameter [m]
    kc11: float     # Kienzle specific cutting force at h = 1 mm [N/mm^2]
    mc: float       # Kienzle exponent [-]


@dataclass(frozen=True)
class WoodSpec:
    name: str
    density: float          # [kg/m^3] at 15-20 % moisture content
    k_ref: float            # specific cutting resistance, band sawing, at h_ref [N/mm^2]
    h_ref_mm: float = 0.10  # reference chip thickness [mm]
    exponent: float = 0.30  # size effect: k ~ h^-exponent


# ASSUMPTION: Kienzle data for medium-carbon wire (EPAL) and ~50 HRC hardened nails.
NAIL_EPAL = NailSpec("EPAL twisted nail d3.8, not hardened", 3.8e-3, 2100.0, 0.25)
NAIL_HARDENED = NailSpec("Hardened twisted nail d4.5 (~50 HRC)", 4.5e-3, 3300.0, 0.25)
# ASSUMPTION: band-sawing specific cutting resistance (literature ranges).
WOOD_SOFT = WoodSpec("Softwood (spruce/pine)", 470.0, 40.0)
WOOD_HARD = WoodSpec("Hardwood (oak/beech)", 720.0, 75.0)

K_SAW = 1.20        # ASSUMPTION saw-tooth geometry vs. turning reference (low rake, set, edge radius)
K_WEAR = 1.15       # ASSUMPTION dull teeth at end of blade life
C_FEED_NAIL = 0.90  # ASSUMPTION feed (thrust) force / tangential force, steel nails, worn teeth
C_FEED_WOOD = 0.50  # ASSUMPTION feed force / tangential force, wood
C_VERT = 0.25       # ASSUMPTION vertical force / tangential force, bounding value (hold-down)
C_VERT_NET = 0.03   # ASSUMPTION net out-of-plane force / tangential force, set asymmetry (deflection)

# Nail-position scatter and Monte Carlo settings for peak-load estimation
NAIL_SCATTER_SIGMA = 3.0e-3   # ASSUMPTION 1-sigma nail position scatter along feed [m]
MC_SAMPLES = 100
MC_QUANTILE = 0.95            # design peak = 95th percentile of the per-pass peak
MC_SEED = 20261129
PROFILE_DS = 1.0e-4           # spatial resolution of cut-line profiles [m]


# =============================================================================
# Pallets / design load cases (DLC)
# Coordinates: X = feed direction, Y = across the conveyor (= band direction).
# Pallet travels UPSIDE DOWN for the top-deck pass: deck boards lie on the
# conveyor, the blade runs at deck-board thickness and its kerf is placed
# entirely inside the stringer boards (top pass) or blocks (bottom pass), so
# the deck boards are released without being scored.
# =============================================================================
@dataclass(frozen=True)
class PalletSpec:
    key: str
    description: str
    length_x: float              # dimension along the feed [m]
    span_y: float                # dimension across the feed, cut by the blade [m]
    height: float                # [m]
    mass: float                  # [kg]
    deck_boards_x: tuple         # top-deck board widths along X [m] (end boards flush)
    nails_per_crossing: tuple    # nails per deck-board / stringer-line crossing, per board
    stringer_lines: int          # stringer-board / block lines across the span
    stringer_width: float        # width of stringer boards and blocks along Y [m]
    block_rows_x: tuple          # block-row widths along X [m]
    nails_per_block: tuple       # bottom-deck nails per block, per block row
    top_pattern: str             # 'diagonal' or 'row' (row = nails parallel to the blade)
    nail: NailSpec
    wood: WoodSpec


# EPAL (EN 13698-1) fed with the 800 mm side leading -> blade span 1200 mm.
DLC_A = PalletSpec(
    "DLC-A", "EPAL 800x1200, softwood, EPAL nails d3.8 (reference)",
    0.800, 1.200, 0.144, 25.0,
    (0.145, 0.100, 0.145, 0.100, 0.145), (3, 2, 3, 2, 3),
    3, 0.145, (0.100, 0.145, 0.100), (4, 5, 4),
    "diagonal", NAIL_EPAL, WOOD_SOFT)

DLC_B = PalletSpec(
    "DLC-B", "800x1200 block pallet, hardwood, hardened nails d4.5",
    0.800, 1.200, 0.144, 38.0,
    (0.145, 0.100, 0.145, 0.100, 0.145), (3, 2, 3, 2, 3),
    3, 0.145, (0.100, 0.145, 0.100), (4, 5, 4),
    "row", NAIL_HARDENED, WOOD_HARD)

# Oversized heavy-duty pallet fed with the 1200 mm side leading -> span 1300 mm.
DLC_C = PalletSpec(
    "DLC-C", "Oversized 1200x1300 HD block pallet, hardwood, hardened nails d4.5 (worst case)",
    1.200, 1.300, 0.160, 75.0,
    (0.145,) * 7, (3,) * 7,
    4, 0.145, (0.145, 0.145, 0.145), (5, 5, 5),
    "row", NAIL_HARDENED, WOOD_HARD)

DESIGN_LOAD_CASES = (DLC_A, DLC_B, DLC_C)

# Throughput (owner decision 2026-11-29: manual machine, max 70 pallets/h, 2 passes;
# the original 180-200 pallets/h target was dropped - see CLAUDE.md).
TARGET_PPH = 70.0            # line rate, limited by manual handling [complete pallets/h]
CAPACITY_MARGIN = 1.25       # saw capacity must exceed the target by this factor
ROBUST_K_SCALE = 1.25        # cutting-energy uncertainty used for the robustness check
THROUGHPUT_REQUIRED_PPH = {p.key: TARGET_PPH * CAPACITY_MARGIN for p in DESIGN_LOAD_CASES}


# =============================================================================
# Process / layout
# =============================================================================
@dataclass(frozen=True)
class ProcessSpec:
    passes_per_pallet: int = 2           # top-deck pass + bottom-deck pass (pallet flipped)
    operator_utilisation: float = 0.90   # ASSUMPTION fraction of pusher slots loaded (saw capacity)
    operators: int = 2                   # ASSUMPTION infeed (load + flip) and outfeed (sorting)
    handling_moves_per_pallet: int = 2   # load upside down + flip/re-feed the frame
    reference_mass: float = 25.0         # [kg] EN 1005-2 / ISO 11228-1 reference mass (adult workers)
    working_height: float = 0.85         # [m] infeed / return roller-table height (slide, not lift)
    pusher_pitch: float = 56 * 0.0254    # [m] 56 links of 16B = 1422 mm: 1200 mm feed length + loading gap
    feed_min: float = 2.0 / 60.0         # [m/s]  (2 m/min)
    feed_max: float = 15.0 / 60.0        # [m/s]  (15 m/min)
    clear_cutting_width: float = 1.40    # [m] between blade guides (1300 max span + 2x50)
    guide_margin: float = 0.12           # [m] guide arm + clearance, each side
    guide_span: float = 1.50             # [m] distance between blade-guide centres
    pallet_height_min: float = 0.100
    pallet_height_max: float = 0.165


PROCESS = ProcessSpec()


# =============================================================================
# Blade
# =============================================================================
@dataclass(frozen=True)
class BladeSpec:
    key: str
    width: float          # [m]
    thickness: float      # [m]
    kerf: float           # tooth set width [m]
    tpi: str
    pitch: float          # mean tooth pitch [m]
    sigma_min: float      # tension stress range [Pa] (bi-metal <= 1-1/4": 172-241 MPa)
    sigma_nom: float
    sigma_max: float
    E: float = 206e9      # backing steel Young's modulus [Pa]
    alpha_th: float = 11.5e-6


BLADE_27 = BladeSpec("27x0.9", 0.027, 0.0009, 0.0014, "5/8 TPI variable", 25.4e-3 / 6.5,
                     175e6, 210e6, 240e6)
BLADE_34 = BladeSpec("34x1.1", 0.034, 0.0011, 0.0017, "5/8 TPI variable", 25.4e-3 / 6.5,
                     175e6, 220e6, 240e6)
BLADES = (BLADE_27, BLADE_34)
DESIGN_BLADE = BLADE_34   # largest kerf and tension -> governs power and tensioner


# =============================================================================
# Cutting head
# =============================================================================
@dataclass(frozen=True)
class CuttingHeadSpec:
    wheel_diameter: float = 0.600
    wheel_mass: float = 60.0              # ASSUMPTION each, balanced cast iron (supplier to confirm)
    wheel_gyration_factor: float = 0.70   # ASSUMPTION I = k*m*r^2, spoked wheel with heavy rim
    wheel_pulley_inertia: float = 0.35    # ASSUMPTION [kg m^2] SPB 400 cast-iron pulley
    motor_pulley_inertia: float = 0.02    # ASSUMPTION [kg m^2] SPB 160 pulley
    tyre_friction: float = 0.30           # ASSUMPTION PU/rubber tyre incl. mist contamination
    wrap_angle_deg: float = 180.0
    blade_speed_nom: float = 18.0         # [m/s] (~3540 ft/min)
    blade_speed_min: float = 10.0
    blade_speed_max: float = 22.0
    idle_power_ref: float = 1.2e3         # ASSUMPTION [W] at nominal speed (bearings, flexing, guides, windage)
    idle_power_exp: float = 1.5
    belt_efficiency: float = 0.96
    motor_pulley_d: float = 0.160         # SPB pitch diameters [m]
    wheel_pulley_d: float = 0.400
    belt_section: str = "SPB"
    belt_power_per_belt: float = 7.0e3    # ASSUMPTION preliminary SPB dd160 @ ~1450 rpm rating
    belt_service_factor: float = 1.3
    belt_correction: float = 0.92         # arc + length correction
    vfd_overload: float = 1.5             # heavy-duty VFD: 150 % for 60 s
    max_speed_dip: float = 0.10           # max transient blade-speed drop
    traction_safety: float = 1.2          # band/wheel traction safety factor
    braking_time_target: float = 8.0      # [s] (<= 10 s)
    brake_safety: float = 1.5
    accel_torque_fraction: float = 1.0    # start-up torque / T_n
    speed_loop_sat_error: float = 0.05    # VFD speed loop: torque limit reached at 5 % error
    speed_loop_ki: float = 4.0            # [1/s] integral gain / proportional gain


HEAD = CuttingHeadSpec()


# =============================================================================
# PLC load control of the feed (current/power feedback from the cutting VFD)
# =============================================================================
@dataclass(frozen=True)
class LoadControlSpec:
    setpoint: float = 1.0          # cutting-motor power setpoint [x P_n] (tuned per motor)
    v_entry: float = 12.0 / 60.0   # [m/s] fallback only: tuned per motor by calc_cutting_head
    entry_scan_m_min: tuple = tuple(range(2, 16))   # entry feeds evaluated by the tuning [m/min]
    setpoint_scan: tuple = (1.0, 0.9, 0.8, 0.7)     # setpoints evaluated by the tuning [x P_n]
    entry_length: float = 0.15     # [m] from the pallet leading edge
    tau_filter: float = 0.15       # [s] PT1 filter on measured motor power
    ki: float = 0.2                # [m/s^2] feed rate of change per unit relative power error (tuned, PM > 60 deg)
    a_dec: float = 1.0             # [m/s^2] max feed deceleration (feed VFD ramp)
    a_acc: float = 0.15            # [m/s^2] max feed acceleration
    memory_factor: float = 1.3     # in-pass feed cap = factor x learnt sustainable feed
    learn_threshold: float = 0.3   # instantaneous cutting share of (setpoint - idle): 'in cut' gate
    learn_settle: float = 2.0      # learning starts after learn_settle x tau_filter in the cut
    power_feed_exponent: float = 0.7  # P_cut ~ v_feed^0.7 (1 - size-effect exponent)
    speed_guard: float = 0.08      # filtered blade-speed drop forcing max feed deceleration (pre-stall guard)
    overload_level: float = 1.20   # [x P_n] overload warning -> feed to minimum ...
    overload_time: float = 2.0     # [s] ... when exceeded for this time
    jam_level: float = 1.45        # [x P_n] jam / stall -> feed stop + reverse ...
    jam_time: float = 0.5          # [s] ... when exceeded for this time
    jam_speed: float = 0.85        # blade speed fraction treated as stall (immediate)
    jam_reverse: float = 0.05      # [m] feed reverse after a jam
    slip_limit: float = 0.03       # relative speed deviation between the wheels -> blade stop


LOAD_CONTROL = LoadControlSpec()


# =============================================================================
# Feed conveyor
# =============================================================================
@dataclass(frozen=True)
class FeedSpec:
    chain: str = "ISO 606 16B-1"
    chain_pitch: float = 0.0254
    chain_breaking_load: float = 60.0e3   # [N] ISO 606 minimum
    chain_mass: float = 2.7               # [kg/m]
    sprocket_teeth: int = 17
    lower_strands: int = 2                # infeed/board conveyor
    pushers_per_strand: int = 7           # sets the lower conveyor centre distance (~4.8 m)
    upper_strands: int = 0                # no outfeed frame conveyor (D-14): frames ride on the
    upper_length: float = 2.5             # released deck boards carried by the lower chains
    mu_chain_guide: float = 0.20          # ASSUMPTION chain on UHMW-PE guide, dusty
    static_factor: float = 1.3            # breakaway / sliding friction
    mu_side_guide: float = 0.30
    side_guide_share: float = 0.5         # share of lateral band drag taken by side guides
    pallets_on_conveyor: int = 4
    accel_time: float = 0.5               # [s] 0 -> v_max
    eta_gear: float = 0.94                # helical-bevel gearbox
    eta_chain: float = 0.95
    eta_outfeed: float = 0.97             # synchronous outfeed transmission (only if upper_strands > 0)
    motor_rpm_50hz: float = 1440.0        # 4-pole
    gear_ratios: tuple = (25.0, 28.0, 31.5, 35.5, 40.0, 45.0, 50.0, 56.0, 63.0)
    gear_service_factor: float = 1.5
    chain_strand_share: float = 0.6       # unequal load sharing between strands
    chain_sf_continuous: float = 7.0
    chain_sf_jam: float = 3.0


FEED = FeedSpec()


# =============================================================================
# Pneumatics (6-8 bar line, no hydraulics)
# =============================================================================
@dataclass(frozen=True)
class PneumaticSpec:
    p_supply_min_bar: float = 6.0
    p_supply_max_bar: float = 8.0
    p_design_max_bar: float = 4.5         # max regulated pressure used for sizing (1.5 bar headroom)
    p_regulator_min_bar: float = 0.5      # lowest controllable regulated pressure
    eta_dynamic: float = 0.90             # cylinder force efficiency, moving
    eta_static: float = 0.95              # cylinder force efficiency, static (tensioner)
    # Hold-down rollers
    hd_rollers: int = 4                   # 2 infeed + 2 outfeed
    hd_cyl_per_roller: int = 2
    hd_roller_mass: float = 35.0          # ASSUMPTION roller D150x1450 PU-coated + arms [kg]
    hd_rollers_near_blade: int = 2
    hd_mu_top: float = 0.40               # PU roller on wood
    hd_mu_bottom: float = 0.25            # wood on chain / outfeed conveyor
    hd_safety: float = 1.5
    hd_min_roller_force: float = 400.0    # practical floor per roller [N]
    hd_clearance_up: float = 0.020
    hd_overtravel_down: float = 0.015
    hd_lift_safety: float = 2.0
    # Blade tensioner
    tension_lever_ratios: tuple = (1.0, 2.0, 2.5, 3.0)
    tension_lever_efficiency: float = 0.97
    tension_blade_change_slack: float = 0.020   # carriage travel for blade change [m]
    tension_blade_length_tol: float = 0.005     # +/- blade length tolerance [m]
    tension_delta_temp: float = 40.0            # [K] blade warm-up
    tension_stroke_margin: float = 0.010
    tension_reservoir: float = 10.0e-3          # [m^3] dedicated reservoir behind check valve
    tension_carriage_disturbance: float = 0.005 # [m] carriage motion for pressure-stability check
    # Air consumption
    dead_volume_factor: float = 1.2
    mist_nozzles: int = 2
    mist_nozzle_NL_min: float = 60.0
    blow_nozzles: int = 1
    blow_nozzle_NL_min: float = 100.0
    blow_duty: float = 0.5
    leakage_factor: float = 1.10
    compressor_kW_per_m3_min: float = 6.5       # ASSUMPTION specific power at 7-8 bar


PNEU = PneumaticSpec()


# =============================================================================
# FD-01 future development (owner decision 2026-11-30): pneumatic two-page "book" turnover
# flipper, NOT installed in the base machine. Only the provisions are sized here.
# =============================================================================
@dataclass(frozen=True)
class FlipperProvision:
    cylinders: int = 2                    # one per page, each page turns 90 deg via a lever
    bore: float = 0.125                   # ASSUMPTION ISO 15552, from page torque ~ 600 Nm
    rod: float = 0.032
    stroke: float = 0.200
    p_bar: float = 4.5
    spare_di: int = 8                     # PLC provisions: page end positions, presence, door
    spare_do: int = 4                     # valve coils
    spare_valves: int = 2                 # 5/3 positions on the valve terminal


FLIPPER = FlipperProvision()


# =============================================================================
# Phase 3 - pneumatic circuit design inputs (03_pneumatics)
# =============================================================================
@dataclass(frozen=True)
class PneumaticCircuitSpec:
    supplier: str = "Festo"               # D-18: single pneumatic supplier (owner delegated, 2026-11-30)
    supplier_alt: str = "SMC"             # priced alternative for Phase 5
    main_regulator_bar: float = 5.5       # main regulator after the FRL (supply 6-8 bar)
    supply_low_bar: float = 5.0           # pressure switch: below -> controlled stop
    tension_release_bar: float = 2.0      # rod-side pressure retracting the carriage (blade change)
    tension_hold_min_bar: float = 4.2     # reservoir must stay above max tension setpoint + margin
    tension_leak_NL_min: float = 0.5      # ASSUMPTION leakage of the tension circuit
    blow_bar: float = 3.0
    hd_stroke_time: float = 0.5           # [s] ASSUMPTION hold-down roller up/down time
    hd_simultaneous_rollers: int = 2      # rollers moving at the same time (worst case)
    flipper_stroke_time: float = 1.5      # [s] FD-01 provision, one page cylinder
    valve_dp_allow_bar: float = 0.3       # pressure drop allowed across a valve at peak flow
    qn_ref_p2_abs_bar: float = 6.013      # QN reference: 6 bar g inlet, 1 bar drop
    main_velocity_max: float = 15.0       # [m/s] main line design velocity
    branch_velocity_max: float = 25.0     # [m/s] short valve-to-cylinder lines
    tubes_mm: tuple = ((6, 4), (8, 6), (10, 8), (12, 9), (16, 12))       # PA/PU tube OD/ID
    pipes_mm: tuple = (("DN15", 16.1), ("DN20", 21.6), ("DN25", 27.2))   # main distribution
    hd_line_length: float = 3.0           # [m] valve terminal to each hold-down cylinder line
    header_length: float = 3.0            # [m] DN header after the safety valve
    safety_valve_qn_exhaust: float = 2500.0   # [NL/min] ASSUMPTION exhaust capacity, G1/2 safety valve
    exhaust_residual_bar: float = 0.5     # "exhausted" threshold for the exhaust-time estimate


PNEU_CIRCUIT = PneumaticCircuitSpec()


# =============================================================================
# Automation (Phase 4): PLC timing, sensors, sequences
# =============================================================================
@dataclass(frozen=True)
class AutomationSpec:
    plc_cycle: float = 0.010             # [s] cyclic interrupt OB30 running the machine control
    power_delay: float = 0.012           # [s] ASSUMPTION drive power value -> PLC (smoothing + PROFINET)
    cut_ref_speed_rpm: float = 1800.0    # cutting VFD reference speed p2000 (> motor speed at 22 m/s)
    feed_ref_speed_rpm: float = 1500.0   # feed VFD reference speed p2000
    encoder_ppr: int = 1024              # ASSUMPTION conveyor encoder on the idler (tail) sprocket shaft
    encoder_quad: int = 4                # HSC A/B quadrature evaluation (x4)
    cut_ramp_up: float = 15.0            # [s] cutting VFD ramp-up 0 -> nominal (belt life, sizing 2.7)
    feed_ramp_time: float = 0.10         # [s] ASSUMPTION feed VFD ramp 0 <-> 15 m/min (p1120 / p1121)
    ss1_margin: float = 1.0              # [s] SS1 delay (p9652) = OFF3 ramp from max speed + margin
    wheel_ppr: int = 60                  # ASSUMPTION targets per revolution on each wheel hub disc
    wheel_window: float = 0.20           # [s] averaging window of the wheel speeds
    slip_delay: float = 0.30             # [s] slip / band-break detection delay
    slip_min_speed: float = 0.5          # slip check active above this fraction of the set blade speed
    sensor_x: float = -1.10              # [m] infeed laser height sensor (X from the blade), centre line
    presence_height: float = 0.030       # [m] measured height above this = pallet present
    gap_bridge: float = 0.15             # [m] gaps shorter than this belong to the same pallet
                                         #     (pallet-to-pallet gap >= pusher pitch - 1.2 m = 0.22 m)
    length_range: tuple = (0.70, 1.30)   # [m] plausible pallet length along the feed
    exit_x: float = 1.60                 # [m] pallet leaves the tracking (past the outfeed rollers)
    approach_margin: float = 0.05        # [m] entry feed reached this far before the blade
    roller_on_offset: float = 0.08       # [m] roller lowers when the leading edge is past its axis by this
    roller_off_offset: float = 0.08      # [m] roller rises before the trailing edge reaches its axis - this
    height_tolerance: float = 0.010      # [m] plausibility band around the 100-165 mm pallet height
    extraction_timeout: float = 10.0     # [s] airflow must be confirmed within this time
    extraction_runon: float = 30.0       # [s] extraction keeps running after the blade stops
    blade_speed_tol: float = 0.02        # 'at speed' band
    runup_timeout_factor: float = 1.5    # x run-up time from the sizing
    blow_interval: float = 30.0          # [s] ASSUMPTION blow-off pulse interval while running
    blow_pulse: float = 0.5              # [s]
    cycle_stop_clearance: float = 0.10   # [m] cycle stop: trailing edge past the blade before stopping
    jog_feed: float = 2.0 / 60.0         # [m/s] manual hold-to-run feed
    tension_settle: float = 2.0          # [s] tension pressure stable before 'tension OK'
    carriage_window_mm: tuple = (5.0, 35.0)   # ASSUMPTION working range of the tension carriage (40 mm stroke)
    carriage_release_mm: float = 2.0     # carriage retracted (blade change) below this
    start_warning: float = 3.0           # [s] horn before the blade starts
    tension_lost_delay: float = 0.5      # [s] tension outside the window while running -> stop
    airflow_lost_delay: float = 2.0      # [s] extraction airflow lost while running -> stop
    idle_tau: float = 5.0                # [s] idle-power tare filter (blade running, no pallet)
    ai_span_pressure_bar: float = 10.0   # 1S1 0-10 bar = 4-20 mA
    ai_span_carriage_mm: float = 50.0    # 1S2 0-50 mm = 4-20 mA
    ai_span_height: float = 0.25         # [m] height sensor taught 0-250 mm above the conveyor = 4-20 mA
    fd01_installed: bool = False         # FD-01 turnover flipper (future development)


AUTOMATION = AutomationSpec()


# =============================================================================
# Functional safety (Phase 4): operating profile and component data for the PL verification
# (EN ISO 13849-1). Typical values - replace with the manufacturers' SISTEMA libraries.
# =============================================================================
@dataclass(frozen=True)
class SafetySpec:
    days_per_year: int = 230             # ASSUMPTION operating profile
    hours_per_day: float = 16.0          # ASSUMPTION 2 shifts
    mission_time_years: float = 20.0     # EN ISO 13849-1 default
    beta_ccf: float = 0.05               # ASSUMPTION common-cause factor (CCF score >= 65)
    mttfd_cap_years: float = 100.0       # cap per channel (Cat. 2/3)
    guard_lock_margin: float = 1.2       # guard-lock release delay = margin x worst-case run-down
    # demands per day [1/day] - ASSUMPTION
    demands: tuple = (("estop", 1.0), ("door", 6.0), ("trip_flap", 2.0), ("blade_break", 0.01),
                      ("exhaust", 10.0), ("release", 2.0))


SAFETY = SafetySpec()

# Component reliability data. kind: B10d [cycles] or PFHd [1/h] (certified subsystem).
# ASSUMPTION: EN ISO 13849-1 Annex C typical values / typical manufacturer data.
SAFETY_COMPONENTS = {
    "estop":       dict(kind="B10d", value=1.0e5, dc=0.99, demand="estop",
                        note="E-stop device, 2 NC (EN ISO 13849-1 Table C.1)"),
    "door_lock":   dict(kind="B10d", value=2.0e6, dc=0.99, demand="door",
                        note="interlock with guard locking, 2 channels (Table C.1)"),
    "trip_switch": dict(kind="B10d", value=5.0e6, dc=0.99, demand="trip_flap",
                        note="2 safety hinge switches, positive opening (typical manufacturer value)"),
    "break_switch": dict(kind="B10d", value=2.0e7, dc=0.99, demand="blade_break",
                         note="1S3 position switch, positive opening, 2 NC (Table C.1)"),
    "safety_valve": dict(kind="B10d", value=2.0e6, dc=0.99, demand="exhaust",
                         note="0V1 redundant monitored safety valve (manufacturer data to confirm)"),
    "release_valve": dict(kind="B10d", value=2.0e7, dc=0.0, demand="release",
                          note="1V3 5/2 valve (Table C.1 pneumatic components)"),
    "f_cpu":       dict(kind="PFHd", value=2.0e-9, note="S7-1200 F-CPU (Siemens data to confirm)"),
    "f_di":        dict(kind="PFHd", value=1.0e-9, note="SM 1226 F-DI (Siemens data to confirm)"),
    "f_dq":        dict(kind="PFHd", value=1.0e-9, note="SM 1226 F-DQ (Siemens data to confirm)"),
    "drive_sto":   dict(kind="PFHd", value=5.0e-8, pl="d",
                        note="SINAMICS G120 Safety Integrated STO/SS1 via PROFIsafe, PL d (to confirm)"),
}


# =============================================================================
# Conveyor-bed height adjustment (D-12, adopted from the owner's reference machine):
# the blade is fixed, the conveyor bed is raised/lowered by 4 screw jacks
# synchronised by a roller chain and driven by a handwheel.
# =============================================================================
@dataclass(frozen=True)
class BedAdjustSpec:
    board_thickness_min: float = 0.015    # [m] deck boards to be released
    board_thickness_max: float = 0.025
    stroke_margin: float = 0.010          # each end
    jacks: int = 6                        # 3 pairs: middle pair next to the cut (CAD 2b, bed deflection)
    screw: str = "Tr 30x6"
    screw_d: float = 0.030
    screw_pitch: float = 0.006
    screw_core_d: float = 0.023
    screw_mu: float = 0.10                # ASSUMPTION steel on bronze nut, greased
    screw_eta: float = 0.30               # ASSUMPTION overall efficiency, self-locking screw
    bed_mass: float = 600.0               # conveyor bed + feed drive, from CAD layout 2a (603 kg)
    uneven_factor: float = 1.5            # load share of the most loaded jack
    chain_eta: float = 0.95
    handwheel_d: float = 0.300
    handwheel_force_max: float = 100.0    # [N] ergonomic limit for repeated handwheel operation
    reductions: tuple = (1.0, 2.0, 3.0, 4.0)   # bevel / chain reduction options


BED = BedAdjustSpec()


# =============================================================================
# Chip and dust extraction (D-13): hardwood dust is carcinogenic (EU OEL 2 mg/m3)
# =============================================================================
@dataclass(frozen=True)
class ExtractionSpec:
    """Branch design (Phase 2b): chips are carried by the band into the drive-wheel housing
    (band exit side), fall through the conveyor into the hopper, and some reach the idler housing."""
    exit_housing_flow: float = 0.25       # [m3/s] ASSUMPTION drive-wheel housing (band exit, chips)
    hopper_flow: float = 0.25             # [m3/s] ASSUMPTION chip hopper under the cut
    idler_housing_flow: float = 0.105     # [m3/s] ASSUMPTION idler-wheel housing (keeps tyre clean)
    duct_velocity_dry: float = 20.0       # [m/s] EN 12779 conveying velocity, dry chips (< 18 % MC)
    duct_velocity_wet: float = 28.0       # [m/s] EN 12779 conveying velocity, wet chips
    duct_velocity_design: float = 22.0
    duct_diameters: tuple = (0.063, 0.080, 0.100, 0.120, 0.140, 0.150, 0.160, 0.180, 0.200, 0.225, 0.250)
    machine_pressure_loss: float = 1200.0 # [Pa] ASSUMPTION hoods + hopper + branches on the machine
    system_pressure: float = 2500.0       # [Pa] ASSUMPTION total for a dedicated fan + filter
    fan_efficiency: float = 0.60


EXTRACTION = ExtractionSpec()


# =============================================================================
# Component catalogues (typical IE3 / ISO data - confirm with chosen supplier)
# =============================================================================
@dataclass(frozen=True)
class Motor:
    power: float     # rated shaft power [W]
    rpm: float       # rated speed at 50 Hz
    current: float   # rated current at 400 V [A]
    inertia: float   # rotor inertia [kg m^2]
    frame: str


CUTTING_MOTORS = (   # IE3, 4-pole, 400 V 50 Hz
    Motor(7.5e3, 1465, 14.6, 0.040, "IEC 132M"),
    Motor(11.0e3, 1470, 21.0, 0.072, "IEC 160M"),
    Motor(15.0e3, 1470, 28.5, 0.093, "IEC 160L"),
    Motor(18.5e3, 1475, 35.0, 0.160, "IEC 180M"),
    Motor(22.0e3, 1475, 41.5, 0.190, "IEC 180L"),
    Motor(30.0e3, 1478, 56.0, 0.330, "IEC 200L"),
)

FEED_MOTORS = (      # IE3, 4-pole, for helical-bevel gearmotors
    Motor(0.75e3, 1435, 1.7, 0.0023, "IEC 80M"),
    Motor(1.1e3, 1440, 2.4, 0.0035, "IEC 90S"),
    Motor(1.5e3, 1440, 3.3, 0.0048, "IEC 90L"),
    Motor(2.2e3, 1450, 4.6, 0.0091, "IEC 100L"),
    Motor(3.0e3, 1450, 6.1, 0.0120, "IEC 100L"),
    Motor(4.0e3, 1455, 8.0, 0.0160, "IEC 112M"),
)

# ISO 15552 bores with standard piston-rod diameters [m]
ISO15552_BORES = (
    (0.032, 0.012), (0.040, 0.016), (0.050, 0.020), (0.063, 0.020), (0.080, 0.025),
    (0.100, 0.025), (0.125, 0.032), (0.160, 0.040), (0.200, 0.040), (0.250, 0.050),
    (0.320, 0.063),
)
ISO15552_STROKES = (0.025, 0.040, 0.050, 0.080, 0.100, 0.125, 0.160, 0.200, 0.250,
                    0.320, 0.400, 0.500)
