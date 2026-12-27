"""Weather risk classification. Pure functions, no I/O."""
from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return self.name.replace("_", " ").title()


# Lower bounds (inclusive) of MODERATE, HIGH, SEVERE, NO_TRAVEL.
# The PDF's ranges share endpoints (e.g. rain "0.10-0.25" / "0.25-0.50"); we treat the
# lower bound as inclusive. Rain/snow "No Travel" is strictly ">", so 1.00 / 3.0 stay Severe.
WIND = (25, 35, 45, 55)  # mph, NO_TRAVEL is >= 55
RAIN = (0.10, 0.25, 0.50, 1.00)  # in/hr
SNOW = (0.5, 1.0, 2.0, 3.0)  # in/hr


def _level(value: float, bounds: tuple, nt_inclusive: bool) -> Risk:
    mod, high, severe, nt = bounds
    if value > nt or (nt_inclusive and value >= nt):
        return Risk.NO_TRAVEL
    if value >= severe:
        return Risk.SEVERE
    if value >= high:
        return Risk.HIGH
    if value >= mod:
        return Risk.MODERATE
    return Risk.LOW


def classify_wind(mph: float) -> Risk:
    return _level(mph, WIND, nt_inclusive=True)


def classify_rain(in_hr: float) -> Risk:
    return _level(in_hr, RAIN, nt_inclusive=False)


def classify_snow(in_hr: float) -> Risk:
    return _level(in_hr, SNOW, nt_inclusive=False)


def apply_load_rules(wind_mph: float, load_lb: float, base: Risk) -> Risk:
    if wind_mph >= 55:
        return Risk.NO_TRAVEL
    if 45 <= wind_mph < 55 and load_lb > 30_000:
        return Risk.NO_TRAVEL
    if 35 <= wind_mph < 45 and load_lb > 40_000:
        return max(base, Risk.SEVERE)
    return base


def classify(wind_mph: float, rain_in_hr: float, snow_in_hr: float, load_lb: float) -> Risk:
    """Worst of the three conditions, then the load-weight overrides."""
    base = max(classify_wind(wind_mph), classify_rain(rain_in_hr), classify_snow(snow_in_hr))
    return apply_load_rules(wind_mph, load_lb, base)
