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


# ============================================================================ public price survey
# input/price_survey_2026-11-30.csv: 78 offers collected on 2026-11-30 by a delegated web-research agent of
# this session (page reads; rows marked 'found (search snippet only)' were NOT read on the page).
# Use rules: status 'found' -> documented; 'search snippet' -> estimate; UK / GBP offers -> reference only
# (FX, duty and import VAT not documented). Net price from the shown price:
#   vat 'excl' -> net = price; 'incl' -> net = price / (1 + VAT of the seller country);
#   'unknown' -> treated as net (conservative: Italian VAT is added on top).
SURVEY_FILE = "input/price_survey_2026-11-30.csv"
SELLER_VAT = {"IT": 0.22, "DE": 0.19}
# key -> (csv row index, expected item_id, seller country, quantity factor, note)
SURVEY_USE = {
    "motor_11kW": (0, "M1", "IT", 1.0, "ATTI IE3 160M B3, motor only"),
    "motor_7k5": (2, "M2", "IT", 1.0, "ATTI IE3 132M B3"),
    "motor_11kW_brake": (4, "M3", "IT", 1.0, "ATTI IE3 brake motor 160M; brake torque not stated (>= 25 Nm needed, to confirm)"),
    "vfd_11kW_sto": (6, "V1", "IT", 1.0, "Toshiba VF-S15 15/11 kW with STO; braking transistor and STO certificate to confirm"),
    "vfd_1k5_sto": (11, "V2", "IT", 1.0, "Toshiba VF-S15 2.2/1.5 kW with STO"),
    "brake_resistor": (15, "V3", "IT", 1.0, "RESROPPE125-35 2.2 kW 35 ohm; check the drive minimum resistance"),
    "plc_compact": (52, "L1", "DE", 1.0, "S7-1200 CPU 1212C DC/DC/DC (CPU only)"),
    "safety_relay": (42, "S1", "DE", 1.0, "Siemens 3SK1111 (instantaneous, stop cat. 0)"),
    "safety_relay_delayed": (45, "S1", "DE", 1.0, "Siemens 3SK1122 - delayed outputs NOT confirmed on the page: verify"),
    "guard_lock": (46, "S2", "DE", 1.0, "Siemens 3SE5322 with guard locking; actuator not included"),
    "hinge_switch": (48, "S3", "DE", 1.0, "Schmersal TESK-LA (B2B price excl. VAT)"),
    "estop": (50, "S4", "DE", 1.0, "Siemens 3SU1851 E-stop station, metal enclosure, 2 NC (confirm)"),
    "cabinet_small": (56, "E1", "IT", 1.0, "Hager FL716L 600x600x250, list price"),
    "main_switch": (58, "E2", "DE", 1.0, "Schneider VCF3 63 A padlockable"),
    "extraction_unit": (61, "X1", "DE", 1.0, "Holzkraft ASA 2803 2,800 m3/h (new old stock 2022); filter class for "
                                            "hardwood dust to check; range 409 (BAMATO) - 1,435 (Cormak) EUR net"),
    "compressor": (65, "A1", "IT", 1.0, "ABAC EXT A39B 200 L (compressor only, distribution extra)"),
}
# baseline (Phase 5) lines replaced by documented prices: line-id regex -> (csv row, item_id, country, factor, note)
BASELINE_DOCUMENTED = {
    r"^CM:chain_16B-1_carrying": (28, "C1", "IT", 1.0, "ATTI 16B-1 economy grade, per metre"),
    r"^CM:.*gravity_roller_D50": (36, "R1", "IT", 1.0, "ATTI GL/8 D50 x 600 mm"),
    r"^CM:blade_cutting_strand": (22, "B1", "IT", 6.365, "GARANT M42 34x1.1 per metre x 6.365 m (Greek shop, net)"),
    r"^EL:-SF1\.\.-SF4:": (50, "S4", "DE", 1.0, "Siemens 3SU1851 E-stop station"),
    r"^EL:-BG1/-BG2:": (46, "S2", "DE", 1.0, "Siemens 3SE5322 guard locking"),
    r"^EL:-BG3:": (48, "S3", "DE", 1.0, "Schmersal TESK-LA hinge switch"),
}


def _survey_rows():
    import csv
    import pathlib
    p = pathlib.Path(__file__).resolve().parent / SURVEY_FILE
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def survey_price(row: int, item: str, country: str, factor: float, note: str) -> dict:
    """Net price record from a survey row (documented only if read on the page)."""
    r = _survey_rows()[row]
    if r["item_id"] != item:
        raise KeyError(f"survey row {row} is {r['item_id']}, expected {item}")
    price = float(str(r["price"]).split()[0].replace(",", ""))
    if r["currency"] != "EUR":
        raise ValueError(f"survey row {row}: {r['currency']} offers are reference only")
    vat = r["vat"].strip()
    net = price / (1 + SELLER_VAT[country]) if vat == "incl" else price
    status = "documented" if r["status"].strip() == "found" else "estimate"
    return dict(eur=round(net * factor, 2), status=status,
                source=f"{r['seller']} {r['url']} ({r['date_checked']}, shown {r['price']} {r['currency']} "
                       f"VAT {vat})", note=note, condition=r["condition"])


for _k, _args in SURVEY_USE.items():
    PRICES.setdefault(_k, dict(desc=_k))
    PRICES[_k].update(survey_price(*_args))
PRICES["cabinet_parts"].update(desc="Fuses / MCBs, contactors, 24 V PSU, terminals, ducts (main switch separate)",
                               eur=640.0)
PRICES["motor_7k5_brake"].update(eur=round(PRICES["motor_7k5"]["eur"] + PRICES["motor_11kW_brake"]["eur"]
                                           - PRICES["motor_11kW"]["eur"], 2),
                                 note="estimate = 7.5 kW motor + brake premium of the 11 kW ATTI pair")
PRICES["plc_compact"]["desc"] = "Compact standard PLC S7-1200 CPU 1212C DC/DC/DC"
PRICES["plc_analog"] = dict(desc="Analogue signal board / module (power feedback in, feed reference out)",
                            eur=110.0, status="estimate", condition="new")
PRICES["guard_lock_actuator"] = dict(desc="Actuator for the guard-locking switch", eur=35.0, status="estimate",
                                     condition="new")
PRICES["sensors_basic"].update(eur=620.0, note="snippets: encoder ~300, inductive ifm ~73 each, photocell, airflow "
                                               "switch (search snippets, not page reads)")

# ============================================================================ further levers beyond R1 (NOT applied)
# Estimated net savings against R1; each needs a design change and / or a verification before it can be applied.
LEVERS = [
    ("L1", "Lighter fixed frame and conveyor bed (no moving bed after A3), shorter roller tables", 1300.0,
     "phase 3 CAD: mass and stiffness near the cut"),
    ("L2", "Plain / knurled steel hold-down rollers instead of PU coating", 600.0,
     "marking of recovered boards, grip on wet wood"),
    ("L3", "Smaller feed gearbox sized for the redesign load cases (or used gearmotor)", 500.0,
     "phase 2 feed force at 60 pallets/h; used part condition"),
    ("L4", "Fixed feed per batch, no automatic load control (no PLC analogue loop, fewer sensors)", 1100.0,
     "phase 2 simulation with constant feed (simulate_pass v_const): stall / jam margin, throughput"),
    ("L5", "7.5 kW instead of 11 kW (if phase 2 passes the owner's load cases)", 460.0,
     "phase 2 per-DLC result, jam-threshold margin"),
    ("L6", "Fastener / operator-station / indication allowances trimmed to the R1 scope", 600.0,
     "count from the phase 3 assemblies"),
    ("L7", "Used motor, inverter and gearmotor (with transport and inspection lines)", 1200.0,
     "real listings, condition, STO certificate of the used inverter"),
]
