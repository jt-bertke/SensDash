#sensors.py -- the catalog of every value SensDash knows how to show, plus the few
# settings that describe the car. It is plain Python (no Qt, no python-OBD) so the
# Raspberry Pi can reuse it later.
#
# To teach SensDash a new value, add ONE line to CATALOG. Nothing else needs to change.

from dataclasses import dataclass
from typing import Optional

#settings you edit by hand
UNIT_SYSTEM = "imperial"       #"imperial" (mph, F) or "metric" (km/h, C)
ENGINE_DISPLACEMENT_L = 3.7    #only used to estimate fuel economy on cars with no MAF or
VOLUMETRIC_EFFICIENCY = 0.80   # fuel-rate value (a guess; calibrate against a tank of gas)


#How often a value is read:
FAST = "fast"   #every pass
SLOW = "slow"   #a couple of these per pass, taking turns (each refreshes about once a second)
RARE = "rare"   #one every few passes (things like fuel level that barely change)


@dataclass(frozen=True)
class Metric:
    key: str                  #name used in packets and by the UI
    label: str                #name shown on a card
    command: Optional[str]    #python-OBD command name (None = calculated, not read from the car)
    imperial: tuple           #(unit to convert to or None, label shown, low, high)
    metric: tuple             #same, for metric
    group: str = SLOW
    decimals: int = 0


PERCENT = (None, "%", 0, 100)
KPA = ("kilopascal", "kPa", 0, 110)
TRIM = (None, "%", -25, 25)

CATALOG = [
    #--- fast ---
    Metric("rpm",               "Engine Speed",       "RPM",              (None, "RPM", 0, 7000),        (None, "RPM", 0, 7000),        FAST),
    Metric("vehicle_speed",     "Vehicle Speed",      "SPEED",            ("mph", "mph", 0, 140),        ("kph", "km/h", 0, 220),       FAST),
    Metric("throttle_position", "Throttle Position",  "THROTTLE_POS",     PERCENT,                       PERCENT,                       FAST),
    Metric("engine_load",       "Engine Load",        "ENGINE_LOAD",      PERCENT,                       PERCENT,                       FAST),
    Metric("intake_pressure",   "Manifold Pressure",  "INTAKE_PRESSURE",  KPA,                           KPA,                           FAST),
    Metric("maf",               "Air Flow",           "MAF",              (None, "g/s", 0, 300),         (None, "g/s", 0, 300),         FAST, 1),
    Metric("fuel_rate",         "Fuel Rate",          "FUEL_RATE",        ("gallon / hour", "gal/h", 0, 20), ("liter / hour", "L/h", 0, 70), FAST, 1),

    #--- slow ---
    Metric("coolant_temp",      "Coolant Temp",       "COOLANT_TEMP",     ("degF", "\u00b0F", 100, 260), ("degC", "\u00b0C", 40, 125),  SLOW),
    Metric("oil_temp",          "Oil Temp",           "OIL_TEMP",         ("degF", "\u00b0F", 100, 300), ("degC", "\u00b0C", 40, 150),  SLOW),
    Metric("intake_temp",       "Intake Air Temp",    "INTAKE_TEMP",      ("degF", "\u00b0F", 0, 200),   ("degC", "\u00b0C", -20, 95),  SLOW),
    Metric("ambient_temp",      "Ambient Temp",       "AMBIANT_AIR_TEMP", ("degF", "\u00b0F", -20, 120), ("degC", "\u00b0C", -30, 50),  SLOW),  #(sic) python-OBD spells it this way
    Metric("battery_voltage",   "Battery Voltage",    "ELM_VOLTAGE",      ("volt", "V", 10, 16),         ("volt", "V", 10, 16),         SLOW, 1),  #voltage the adapter sees at the OBD port
    Metric("accelerator_pos",   "Accelerator Pedal",  "ACCELERATOR_POS_D", PERCENT,                      PERCENT,                       SLOW),
    Metric("timing_advance",    "Timing Advance",     "TIMING_ADVANCE",   (None, "\u00b0", -10, 60),     (None, "\u00b0", -10, 60),     SLOW),
    Metric("short_trim_b1",     "Short Fuel Trim B1", "SHORT_FUEL_TRIM_1", TRIM,                         TRIM,                          SLOW, 1),
    Metric("long_trim_b1",      "Long Fuel Trim B1",  "LONG_FUEL_TRIM_1", TRIM,                          TRIM,                          SLOW, 1),
    Metric("short_trim_b2",     "Short Fuel Trim B2", "SHORT_FUEL_TRIM_2", TRIM,                         TRIM,                          SLOW, 1),
    Metric("long_trim_b2",      "Long Fuel Trim B2",  "LONG_FUEL_TRIM_2", TRIM,                          TRIM,                          SLOW, 1),
    Metric("commanded_ratio",   "Commanded Air/Fuel", "COMMANDED_EQUIV_RATIO", (None, "\u03bb", 0.5, 1.5), (None, "\u03bb", 0.5, 1.5), SLOW, 2),
    Metric("catalyst_temp_b1s1", "Catalyst Temp B1S1", "CATALYST_TEMP_B1S1", ("degF", "\u00b0F", 200, 1600), ("degC", "\u00b0C", 100, 900), SLOW),

    #--- rare ---
    Metric("fuel_level",        "Fuel Level",         "FUEL_LEVEL",       PERCENT,                       PERCENT,                       RARE),
    Metric("barometric_pressure", "Barometric Pressure", "BAROMETRIC_PRESSURE", ("kilopascal", "kPa", 60, 110), ("kilopascal", "kPa", 60, 110), RARE),
]

#Calculated from other values, so it has no command of its own
FUEL_ECONOMY = Metric("instant_mpg", "Fuel Economy", None, (None, "mpg", 0, 40), (None, "L/100km", 0, 30), FAST, 1)

BY_KEY = {m.key: m for m in CATALOG + [FUEL_ECONOMY]}


#What the UI is told about a value: its name, unit label, sensible range, decimals
def describe(metric, unit_system=UNIT_SYSTEM):
    unit, unit_label, low, high = getattr(metric, unit_system)
    return {"label": metric.label, "unit": unit_label, "lo": low, "hi": high, "decimals": metric.decimals}


#Picks the best way to work out fuel economy from what THIS car reports
def fuel_economy_method(keys):
    if "vehicle_speed" not in keys:
        return None
    if "fuel_rate" in keys:
        return "fuel_rate"         #most accurate: the car reports fuel use directly
    if "maf" in keys:
        return "maf"               #air flow, assuming a normal gasoline mixture
    if {"rpm", "intake_pressure", "intake_temp"} <= set(keys):
        return "speed_density"     #air flow estimated from manifold pressure
    return None


#Estimates air flow (g/s) from manifold pressure, RPM and intake temperature.
def estimate_air_flow(rpm, map_kpa, intake_c):
    if rpm is None or map_kpa is None or intake_c is None:
        return None
    intake_k = intake_c + 273.15
    return (
        (rpm * map_kpa) / (120 * intake_k)
        * VOLUMETRIC_EFFICIENCY * ENGINE_DISPLACEMENT_L * 28.97 / 8.314
    )


#Instant fuel economy in mpg (US) or None when it can't be worked out.
# Gasoline engines run about 14.7 parts air to 1 part fuel (times the commanded ratio, normally 1.0)
# and gasoline is about 2,800 g/gallon, so mpg = 11.43 * mph * ratio / air g/s.
def compute_mpg(method, speed_mph, rpm=None, map_kpa=None, intake_c=None,
                maf_gps=None, fuel_gph=None, ratio=1.0):
    if speed_mph is None:
        return None
    if method == "fuel_rate":
        if fuel_gph is None or fuel_gph < 0.05:
            return None
        return min(99.9, speed_mph / fuel_gph)
    if method == "speed_density":
        maf_gps = estimate_air_flow(rpm, map_kpa, intake_c)
    if maf_gps is None or maf_gps < 0.5:
        return None
    return min(99.9, 11.43 * speed_mph * ratio / maf_gps)


def mpg_to_l_per_100km(mpg):
    if mpg is None or mpg < 0.1:
        return None
    return 235.215 / mpg
