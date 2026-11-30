"""
FRANK - Phase 5: cost data (single source for the costing, like layout_params.py for the CAD).

All values are ASSUMPTION: estimated net purchase prices / internal rates in EUR, 2026, excluding
VAT, for a one-off machine built by a small Italian machine builder. Accuracy of the result about
+/-30 % (budget estimate): replace with supplier quotes (Festo, Siemens, motor / gearbox / flywheel
suppliers) and the shop's own hourly rates before quoting a customer.
"""
from __future__ import annotations

# ============================================================================ internal rates
RATES = dict(
    workshop_eur_h=42.0,          # fabrication / mechanical assembly
    electrical_eur_h=48.0,        # cabinet build, field wiring
    engineer_eur_h=60.0,          # PLC commissioning, safety validation
    laser_eur_h=90.0,             # laser / plasma machine hour incl. gas and operator
    machining_eur_h=55.0,         # lathe / milling
    press_brake_eur_bend=3.0,
    press_brake_setup_eur=20.0,   # per part number
    saw_eur_cut=2.5,
    paint_eur_m2=20.0,            # shot blasting + 2-coat paint
    contingency=0.10,             # on the direct cost
    price_factor=1.45,            # indicative list price = cost x factor (overheads, warranty, margin)
)

# ============================================================================ materials [EUR/kg]
MATERIAL_EUR_KG = {"S235JR": 1.35, "S355J2": 1.60, "S355J2H": 1.70, "C45": 2.20, "UHMW": 9.0}
TURNED_STOCK_FACTOR = 1.30        # bar stock / finished mass
SHEET_KG_M2_MM = 7.85             # kg per m2 per mm thickness
SHEET_MIN_USE = 0.40              # whole 3000 x 1500 sheets bought only if at least 40 % is used ...
PLATE_OFFCUT_FACTOR = 1.40        # ... otherwise plate cut to size / stock offcuts: net mass x factor

# fibre-laser cutting speed in mild steel [m/min] by thickness [mm]; pierce time [s] = a + b t
LASER_SPEED = {2: 8.0, 3: 5.0, 4: 4.0, 5: 3.2, 6: 2.6, 8: 1.8, 10: 1.4, 12: 1.1, 15: 0.8, 20: 0.5,
               25: 0.35}
PIERCE_S = (0.5, 0.15)
SHEET_HANDLING_MIN = 5.0          # per sheet

# fabrication (fit-up, welding, grinding) and sheet-metal assembly [h/kg]
FAB_H_KG_WELDED = 0.040           # members and plates >= 5 mm (40 h/t)
FAB_H_KG_SHEET = 0.040            # sheet-metal guards <= 3 mm (bending done, bolting / riveting)
# machining
TURNED_H = dict(setup=0.75, per_kg=0.06, per_keyway=0.30, per_seat=0.20)
MACHINED_PLATE_H = dict(each=0.6, per_kg=0.05, setup=0.5)

# ============================================================================ make-part services
SERVICES = {
    "HD-01": ("PU coating 5 mm of the hold-down roller tube (outsourced)", 150.0),
}
QTY_OVERRIDE = {
    # the CAD shows only the pushers on the upper chain run: real quantity = pushers per strand x 2
    "CB-03": "pushers",
}

# ============================================================================ mechanical COTS
# CAD COTS label (prefix of cots_layout.csv 'item') -> (description, specification, unit EUR, unit)
# unit EUR 0.0 with a 'see ...' specification = priced in another section or included in another line
COTS_MECH = {
    "Frame-return table_gravity_roller_D50": ("Gravity roller Ø50, zinc plated, frame-return table", "", 12.0, "pc"),
    "Outfeed table_gravity_roller_D50": ("Gravity roller Ø50, outfeed table", "", 12.0, "pc"),
    "Staging table_gravity_roller_D50": ("Gravity roller Ø50, staging table", "", 12.0, "pc"),
    "bevel_gearbox_1to1_low": ("Bevel gearbox 1:1, bed-adjustment line shaft", "", 180.0, "pc"),
    "bevel_gearbox_1to2_high": ("Bevel gearbox 1:2, handwheel", "", 200.0, "pc"),
    "blade_cutting_strand": ("Band-saw blade M42 bi-metal 34 x 1.1, 5/8 TPI, welded", "length from sizing", 110.0, "pc"),
    "blade_return_strand": ("(blade, see above)", "included", 0.0, "pc"),
    "blade_wrap": ("(blade, see above)", "included", 0.0, "pc"),
    "cabinet_plinth": ("(cabinet plinth, see electrical)", "see electrical", 0.0, "pc"),
    "chain_16B-1_carrying": ("Roller chain ISO 606 16B-1", "per metre, 2 strands", 28.0, "m"),
    "chain_16B-1_return": ("(chain, see above)", "included", 0.0, "pc"),
    "chain_guide_UHMW_40x10": ("UHMW-PE chain guide 40 x 10", "per metre", 9.0, "m"),
    "cutting_motor_18k5_IEC180M_brake": ("Cutting motor 18.5 kW 4-pole IE3 IEC 180M B3 with spring-applied brake",
                                         ">= 41 Nm brake, thermistors", 1800.0, "pc"),
    "cutting_motor_shaft": ("(cutting motor)", "included", 0.0, "pc"),
    "cutting_motor_terminal_box": ("(cutting motor)", "included", 0.0, "pc"),
    "drive_flywheel_rim": ("Flywheel Ø600, cast iron, balanced G6.3, bored + keyed", "drive wheel", 850.0, "pc"),
    "drive_flywheel_hub": ("(flywheel)", "included", 0.0, "pc"),
    "drive_flywheel_web": ("(flywheel)", "included", 0.0, "pc"),
    "idler_flywheel_rim": ("Flywheel Ø600, cast iron, balanced G6.3, bored + keyed", "idler wheel", 850.0, "pc"),
    "idler_flywheel_hub": ("(flywheel)", "included", 0.0, "pc"),
    "idler_flywheel_web": ("(flywheel)", "included", 0.0, "pc"),
    "drive_tyre_PU": ("PU tyre cast on the wheel rim", "", 150.0, "pc"),
    "idler_tyre_PU": ("PU tyre cast on the wheel rim", "", 150.0, "pc"),
    "drive_pillow_block_UCP212": ("Pillow-block bearing UCP212", "", 45.0, "pc"),
    "idler_pillow_block_UCP212": ("Pillow-block bearing UCP212", "", 45.0, "pc"),
    "flange_bearing_UCF210": ("Flange bearing UCF210", "", 35.0, "pc"),
    "guide_backup_bearing": ("Blade guide set: carbide pads + back-up bearing", "per side", 350.0, "pc"),
    "linear_rail": ("Profile rail size 25, cut to length", "tension carriage", 120.0, "pc"),
    "linear_block": ("Profile-rail carriage size 25, flanged", "", 90.0, "pc"),
    "wheel_pulley_SPB400x4": ("V-belt pulley SPB 400 x 4 grooves + taper bush", "", 280.0, "pc"),
    "motor_pulley_SPB160x4": ("V-belt pulley SPB 160 x 4 grooves + taper bush", "", 90.0, "pc"),
    "feed_gearbox_helical_bevel_i40_hollow45": ("Helical-bevel gearbox i = 40, hollow shaft Ø45, torque arm",
                                                ">= 561 Nm", 850.0, "pc"),
    "feed_motor_1k5_IEC90L": ("Feed motor 1.5 kW 4-pole IE3 IEC 90L", "", 220.0, "pc"),
    "handwheel_D300_position_indicator": ("Handwheel Ø300 + digital position indicator + clamp", "", 180.0, "pc"),
    "handwheel_hub": ("(handwheel)", "included", 0.0, "pc"),
    "screw_jack_Tr30x6": ("Screw jack Tr 30x6, self-locking, translating screw", "", 320.0, "pc"),
    "jack_screw_Tr30x6": ("(screw jack spindle)", "included", 0.0, "pc"),
    "sprocket_16B_z17": ("Sprocket 16B-1 z17, bored + keyed", "", 55.0, "pc"),
    "sync_chain_10B": ("Jack synchronisation: chain 10B-1 + 8 sprockets + tensioner", "lump", 450.0, "set"),
    "sync_chain_10B_cross": ("(synchronisation chain)", "included", 0.0, "pc"),
    "sync_chain_10B_to_handwheel": ("(synchronisation chain)", "included", 0.0, "pc"),
    "extraction_manifold_3in_1out": ("Extraction manifold 2 x Ø120 + Ø80 -> Ø180, galvanised", "", 180.0, "pc"),
    "extraction_spigot": ("Extraction spigot, galvanised", "", 25.0, "pc"),
    "spiral_duct_D120_hopper": ("Spiral duct Ø120 + clamps", "", 40.0, "pc"),
    "spiral_duct_D180_outlet": ("Spiral duct Ø180 + clamps", "", 30.0, "pc"),
    "electrical_cabinet": ("(cabinet, see electrical)", "see electrical", 0.0, "pc"),
    "operator_console_E_stop": ("(operator station, see electrical)", "see electrical", 0.0, "pc"),
    "tension_cylinder": ("(cylinder 1A1, see pneumatics)", "see pneumatics", 0.0, "pc"),
    "hd_cylinder": ("(cylinders 2A1-2A8, see pneumatics)", "see pneumatics", 0.0, "pc"),
    "guide_unit_FENG": ("(guide units, see pneumatics 2A1-2A8)", "see pneumatics", 0.0, "pc"),
    "guide_rod": ("(guide units, see pneumatics)", "see pneumatics", 0.0, "pc"),
    "trip_flap_safety_hinge_switch": ("(safety hinge switches -BG3, see electrical)", "see electrical", 0.0, "pc"),
}

# mechanical items not modelled in the CAD: (description, qty or a key computed by the BOM, unit EUR, unit)
EXTRA_MECH = [
    ("V-belt SPB, matched set", "v_belts", 22.0, "pc"),
    ("Deep-groove bearing 6206-2RS, hold-down rollers", 8, 6.0, "pc"),
    ("Chain attachment link K1 16B (pushers)", "pushers", 9.0, "pc"),
    ("Strip curtain PVC, infeed / outfeed openings", 2, 120.0, "pc"),
    ("Extraction hoses housings -> manifold + clamps", 1, 150.0, "set"),
    ("Levelling feet / anchors", 8, 15.0, "pc"),
    ("Fasteners, keys, pins, washers, thread locker, lubricants", 1, 600.0, "lump"),
    ("Nameplate, CE marking, safety pictograms", 1, 80.0, "set"),
]

# ============================================================================ pneumatics (Phase 3 tags)
PNEU_EUR = {
    "0Z1": 160.0, "0Z2": 150.0, "0V0": 170.0, "0S1": 180.0, "0V1": 1100.0, "0Z3": 25.0, "0Z4": 750.0,
    "1V6": 110.0, "1V1": 25.0, "1Z1": 380.0, "1V2": 260.0, "1Z2": 35.0, "1S1": 220.0, "1V4": 90.0,
    "1V3": 120.0, "1V5": 25.0, "1Z3": 10.0, "1A1": 650.0, "1S2": 250.0, "1S3": 90.0,
    "2V1": 140.0, "2V2": 140.0, "2V3": 140.0, "2V4": 140.0, "2V5": 140.0, "2V6-2V13": 18.0,
    "2A1-2A8": 330.0, "2S1-2S4": 45.0, "2Z1": 15.0,
    "3V1": 95.0, "3Z1": 650.0, "3Z2-3Z3": 60.0, "4V1": 90.0, "4V2": 95.0, "4Z1-4Z2": 25.0,
    "5V1-5V2": 15.0,
}
PNEU_EXTRA = [("Tubing PA 6/8, push-in fittings, DN15 aluminium distribution, brackets", 1, 450.0, "lump")]

# ============================================================================ electrical / automation
# Phase 4 hardware list: item prefix -> unit EUR
ELEC_EUR = {
    "Siemens S7-1200 F-CPU": 1250.0,
    "SM 1221 DI 16": 230.0,
    "SM 1231 AI 4": 330.0,
    "SM 1226 F-DI 16": 620.0,
    "SM 1226 F-DQ 4": 520.0,
    "HMI panel 7": 700.0,
    "PROFINET switch": 160.0,
    "SINAMICS G120: CU240E-2 PN-F + PM240-2|-TA1": 3650.0,    # 18.5 kW HO + braking resistor
    "SINAMICS G120: CU240E-2 PN-F + PM240-2|-TA2": 1150.0,
    "Incremental encoder": 220.0,
    "Laser distance sensor": 420.0,
    "Inductive sensor": 60.0,
    "Interlock with guard locking": 380.0,
    "Safety hinge switch": 170.0,
    "Position switch, nail drawer": 40.0,
    "Differential pressure switch": 90.0,
    "Emergency stop": 75.0,
    "Push buttons": 35.0,
    "Stack light": 160.0,
    "Interface relay": 25.0,
    "24 V DC power supply": 180.0,
}
CABINET = [
    ("Floor-standing enclosure 800 x 400 x 1900 + plinth", 1, 950.0, "pc"),
    ("Main disconnect switch 63 A, lockable, door coupled", 1, 150.0, "pc"),
    ("Fuses / fuse holders and circuit breakers for the drives and 24 V distribution", 1, 280.0, "set"),
    ("Terminals, DIN rails, cable ducts, wire markers", 1, 430.0, "lump"),
    ("Cabinet fan with filter + outlet filter (drive losses ~0.6 kW)", 1, 150.0, "set"),
    ("Cabinet light and service socket", 1, 60.0, "set"),
    ("Operator station enclosures (infeed, outfeed)", 2, 90.0, "pc"),
    ("Motor cables, shielded (cutting 4G10, feed 4G1.5)", 1, 180.0, "lump"),
    ("Sensor / control cables, M12 cordsets, PROFINET cables", 1, 575.0, "lump"),
    ("Cable trays, protective conduit, machine junction boxes", 1, 460.0, "lump"),
    ("Earthing / equipotential bonding", 1, 60.0, "lump"),
]

# ============================================================================ labour per machine [h]
LABOUR = [
    ("Mechanical assembly: frame, head, wheels, blade guides, tensioner", "workshop_eur_h", 50.0),
    ("Mechanical assembly: conveyor, bed jacks, feed drive, roller tables", "workshop_eur_h", 45.0),
    ("Mechanical assembly: hold-down, guards, trip flap, extraction", "workshop_eur_h", 35.0),
    ("Pneumatic installation", "workshop_eur_h", 24.0),
    ("Electrical cabinet build", "electrical_eur_h", 60.0),
    ("Field wiring on the machine", "electrical_eur_h", 50.0),
    ("PLC / HMI / drive commissioning, safety validation (EN ISO 13849-2)", "engineer_eur_h", 40.0),
    ("Run-in and cutting tests with pallets", "workshop_eur_h", 16.0),
]

# ============================================================================ one-off costs (not per machine)
ONE_OFF = [
    ("CE file: risk assessment, technical file, operator manual (Phase 6, internal)", 80.0, "engineer_eur_h", None),
    ("Instrumented cutting test (open point 1)", None, None, 1500.0),
    ("Noise measurement EN ISO 3744 (emission values for the manual)", None, None, 1500.0),
    ("TIA Portal STEP 7 Basic + STEP 7 Safety Basic licences (if not owned)", None, None, 1800.0),
    ("Notified body (only if required for an Annex I machine, see Phase 6)", None, None, 8000.0),
]
OPTIONS = [
    ("FD-01 pneumatic turnover flipper (future development, CLAUDE.md section 5)", 6000.0, 9000.0),
    ("Spare-parts kit: 3 blades, belt set, guide pads, 2 PU tyres", 900.0, 1100.0),
]
