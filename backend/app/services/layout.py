"""Bed-feet math for market-garden plantings. Pure functions, no database."""

import math
from dataclasses import dataclass

DEFAULT_GERMINATION_PCT = 80.0
TRANSPLANT_OVERAGE = 1.10  # start 10% extra transplants to cover losses


def _ceil(x: float) -> int:
    """Round up, ignoring floating-point noise (50 * 1.1 is 55.000000000000007)."""
    return math.ceil(round(x, 6))


@dataclass(frozen=True)
class PlantCounts:
    plants: int | None
    seeds_or_cells: int | None  # seeds to sow (direct) or plug cells to start (transplant)


def plant_counts(
    bed_feet: float | None,
    rows: int | None,
    in_row_spacing_in: float | None,
    sow_method: str,
    germination_pct: float | None = None,
) -> PlantCounts:
    """Plants that fit in `bed_feet` of bed, and how many seeds or cells to start for them.

    Example: 100 bed-feet of lettuce, 4 rows, 8" in-row spacing -> 150 plants per row, 600 plants.
    """
    if not bed_feet or not rows or not in_row_spacing_in:
        return PlantCounts(None, None)
    per_row = math.floor(bed_feet * 12 / in_row_spacing_in)
    plants = per_row * rows
    if sow_method == "transplant":
        return PlantCounts(plants, _ceil(plants * TRANSPLANT_OVERAGE))
    germ = (germination_pct or DEFAULT_GERMINATION_PCT) / 100
    return PlantCounts(plants, _ceil(plants / max(germ, 0.05)))


def bed_feet_needed(plants: int, rows: int, in_row_spacing_in: float) -> float:
    """Inverse of plant_counts: bed-feet required to fit a number of plants."""
    per_row = math.ceil(plants / rows)
    return round(per_row * in_row_spacing_in / 12, 1)
