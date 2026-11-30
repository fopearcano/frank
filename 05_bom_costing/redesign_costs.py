"""
FRANK redesign (60 pallets/h, owner's budget cap) - cost data for the architecture study.
Linked to cost_data.py (baseline prices) and to the imported budget workbook (cap, VAT, reserve,
compliance assumption). Prices here are ADDITIONS for the alternative architectures.

Every price record has a status:
  documented - public price with URL and date (price survey in input/price_survey_*.csv)
  estimate   - qualified estimate (no public price found yet); never mixed with documented totals
  missing    - no value: the configuration total cannot be declared complete
All prices are NET of VAT unless the record says vat_in_price=True (then net = price / (1 + VAT)).
"""
from __future__ import annotations

# ---------------------------------------------------------------------------- perimeter (owner, 2026-11-30)
PERIMETER = dict(
    included=["materials and purchased components (new or used, as declared per line)",
              "external paid services (coatings, balancing, machining done outside)",
              "transport / collection / refurbishment of purchased items (explicit lines)",
              "VAT per purchase document", "conformity activities and tests", "site items if needed "
              "(extraction unit, compressed air, electrical supply)"],
    excluded=["owner's construction work (fabrication, welding, assembly, wiring, painting labour)",
              "in-house machine hours (laser, press brake, saw, lathe, mill): owner's workshop",
              "commercial margins / list price"],
)
CONSUMABLES = dict(        # estimate: in-house fabrication consumables per kg of steel bought
    eur_per_kg_steel=0.25,     # welding wire / gas / discs / paint material (ASSUMPTION estimate)
)

# budget-workbook group keys (Budget!B18:B23)
GROUPS = {"frame_guards_tables": "Frame, guards, tunnel, roller tables and materials",
          "cutting_group": "Cutting group incl. braking and tensioning",
          "feed": "Powered mechanical feed",
          "hold_down_height": "Hold-down and height adjustment",
          "control_safety": "Cabinet, drives, safety and wiring",
          "extraction_consumables": "Extraction fittings and consumables"}

# ---------------------------------------------------------------------------- price records (additions)
# key: (description, unit price, unit, status, source/url, date, condition, vat_in_price, note)
P = dict
PRICES = {
    "motor_11kW": P(desc="Motor 11 kW 4-pole IE3 B3 IEC 160M", eur=780.0, status="estimate", condition="new"),
    "motor_11kW_brake": P(desc="Motor 11 kW 4-pole IE3 B3 with spring-applied brake", eur=1150.0,
                          status="estimate", condition="new"),
    "motor_7k5_brake": P(desc="Motor 7.5 kW 4-pole IE3 B3 with spring-applied brake", eur=850.0,
                         status="estimate", condition="new"),
    "vfd_18k5_sto": P(desc="Inverter 18.5 kW 400 V heavy duty with STO + brake chopper (no PROFIsafe)",
                      eur=1900.0, status="estimate", condition="new"),
    "motor_7k5": P(desc="Motor 7.5 kW 4-pole IE3 B3 IEC 132M", eur=520.0, status="estimate", condition="new"),
    "vfd_11kW_sto": P(desc="Inverter 11 kW 400 V with STO + brake chopper", eur=1150.0, status="estimate",
                      condition="new"),
    "vfd_7k5_sto": P(desc="Inverter 7.5 kW 400 V with STO + brake chopper", eur=850.0, status="estimate",
                     condition="new"),
    "brake_resistor": P(desc="Braking resistor for 7.5-11 kW inverter", eur=150.0, status="estimate", condition="new"),
    "vfd_1k5_sto": P(desc="Inverter 1.5 kW 400 V with STO", eur=330.0, status="estimate", condition="new"),
    "plc_compact": P(desc="Compact standard PLC (S7-1200 CPU 1212C DC/DC/DC class) + analog I/O board",
                     eur=520.0, status="estimate", condition="new"),
    "plc_dio": P(desc="Digital I/O expansion 8 DI / 8 DQ", eur=230.0, status="estimate", condition="new"),
    "safety_relay": P(desc="Safety relay E-stop / guard, PL d-e", eur=220.0, status="estimate", condition="new"),
    "safety_relay_delayed": P(desc="Safety relay with delayed outputs (stop cat. 1 / SS1 by time)", eur=330.0,
                              status="estimate", condition="new"),
    "guard_lock": P(desc="Guard-locking interlock, solenoid, power to unlock", eur=230.0, status="estimate",
                    condition="new"),
    "hinge_switch": P(desc="Safety hinge switch (trip flap)", eur=150.0, status="estimate", condition="new"),
    "estop": P(desc="E-stop push button in enclosure, 2 NC", eur=60.0, status="estimate", condition="new"),
    "pushbuttons": P(desc="Operator station: start, stop, reset, selector, jog, potentiometer", eur=180.0,
                     status="estimate", condition="new"),
    "cabinet_small": P(desc="Wall enclosure 800 x 600 x 250 + mounting plate", eur=280.0, status="estimate",
                       condition="new"),
    "cabinet_parts": P(desc="Main switch, fuses / MCBs, contactors, 24 V PSU, terminals, ducts", eur=700.0,
                       status="estimate", condition="new"),
    "cables": P(desc="Motor, sensor and control cables, glands, conduit", eur=650.0, status="estimate", condition="new"),
    "sensors_basic": P(desc="Photocell + conveyor encoder + 2 wheel-speed sensors + airflow switch", eur=420.0,
                       status="estimate", condition="new"),
    "spring_hold_down": P(desc="Spring-loaded hold-down arms: springs, pivot pins, bushes (4 rollers)", eur=260.0,
                          status="estimate", condition="new"),
    "steel_spring_arms": P(desc="Steel for 4 hold-down arms (approx. 30 kg)", eur=45.0, status="estimate", condition="new"),
    "batch_height": P(desc="Batch height adjustment: 4 threaded supports M30, nuts, spacer gauges, dial gauge",
                      eur=160.0, status="estimate", condition="new"),
    "spring_tension": P(desc="Mechanical blade tension: screw, disc-spring stack, thrust bearing, scale",
                        eur=190.0, status="estimate", condition="new"),
    "blade_break_switch": P(desc="Position switch, positive opening (blade break, carriage over-travel)",
                            eur=70.0, status="estimate", condition="new"),
    "mql_electric": P(desc="Electric drip / micro-dosing lubricator for the band (no compressed air)", eur=180.0,
                      status="estimate", condition="new"),
    "flywheel_inhouse": P(desc="Flywheel blank Ø600 steel (rim + disc + hub) + external dynamic balancing",
                          eur=330.0, status="estimate", condition="new", note="turning Ø600 may need an external lathe"),
    "blade_guides_simple": P(desc="Roller blade guides (2 sides) with hardened rollers", eur=180.0,
                             status="estimate", condition="new"),
    "solenoid_valves_wired": P(desc="Individual solenoid valves on a manifold, wired (per valve)", eur=85.0,
                               status="estimate", condition="new"),
    "extraction_unit": P(desc="Wood-chip extractor ~2,500 m3/h, 400 V (site item)", eur=950.0, status="estimate",
                         condition="new"),
    "compressor": P(desc="Piston compressor ~200 L, 3 kW + distribution (site item)", eur=1100.0,
                    status="estimate", condition="new"),
    "used_saw_group": P(desc="Used horizontal band-saw head (wheels, bearings, guides), collection + overhaul",
                        eur=None, status="missing", condition="used", note="needs a real listing and inspection"),
}
