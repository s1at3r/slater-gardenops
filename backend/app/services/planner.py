"""Crop timing math, based on the garden's last spring frost date.

Kept free of database code so it is easy to unit test and reuse.
"""

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class CropTiming:
    sow_method: str  # "direct" | "transplant"
    days_to_maturity: int
    start_indoors_weeks_before_frost: int | None
    plant_out_weeks_from_frost: int


@dataclass(frozen=True)
class PlannedDates:
    start_indoors: date | None
    plant_out: date
    expected_harvest: date


def frost_date_for_season(last_frost: date, season: int) -> date:
    """Project the stored last-frost month/day onto the requested season (year)."""
    try:
        return last_frost.replace(year=season)
    except ValueError:  # Feb 29 on a non-leap year
        return last_frost.replace(year=season, day=28)


def plan_dates(
    timing: CropTiming,
    last_frost: date,
    *,
    plant_out: date | None = None,
) -> PlannedDates:
    """Work out sowing, plant-out and harvest dates for one planting.

    If ``plant_out`` is given it wins; otherwise it is derived from the frost date.
    For transplanted crops, days to maturity are counted from transplant (seed-packet convention).
    """
    if plant_out is None:
        plant_out = last_frost + timedelta(weeks=timing.plant_out_weeks_from_frost)

    start_indoors = None
    if timing.sow_method == "transplant" and timing.start_indoors_weeks_before_frost is not None:
        # Keep the same lead time before plant-out that the crop wants before frost.
        lead_weeks = timing.start_indoors_weeks_before_frost + timing.plant_out_weeks_from_frost
        start_indoors = plant_out - timedelta(weeks=max(lead_weeks, 1))

    harvest = plant_out + timedelta(days=timing.days_to_maturity)
    return PlannedDates(start_indoors, plant_out, harvest)


def succession_dates(first: date, count: int, interval_days: int) -> list[date]:
    return [first + timedelta(days=interval_days * i) for i in range(count)]


def fits_before_fall_frost(
    harvest: date, first_fall_frost: date | None, frost_tolerant: bool
) -> bool:
    if first_fall_frost is None or frost_tolerant:
        return True
    return harvest <= first_fall_frost.replace(year=harvest.year)
