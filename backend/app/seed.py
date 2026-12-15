"""Starter crop library. Timings are typical seed-packet values; edit them to match your varieties.

Soil temperatures are common minimums for reliable germination or planting out (°F in the table,
stored as °C). GDD base is 50°F (10°C) for warm-season crops and 40°F (4.4°C) for cool-season
crops. Rows per bed assume a standard 30-inch market-garden bed. Seed life is typical viability in
cool, dry storage; actual life varies by lot, so germination tests win over these numbers.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Crop, GardenProfile


def f_to_c(f: float) -> float:
    return round((f - 32) * 5 / 9, 1)


WARM, COOL = 10.0, 4.4

# name, family, sow_method, days, indoor_wks, out_wks, spacing_in, water, hardy,
# rows_per_bed, min_soil_f, gdd_base_c
STARTER_CROPS = [
    ("Tomato", "Solanaceae", "transplant", 75, 7, 2, 24, 1.5, False, 1, 60, WARM),
    ("Pepper", "Solanaceae", "transplant", 70, 9, 2, 18, 1.0, False, 2, 65, WARM),
    ("Eggplant", "Solanaceae", "transplant", 75, 9, 3, 24, 1.0, False, 1, 65, WARM),
    ("Broccoli", "Brassicaceae", "transplant", 60, 6, -2, 18, 1.0, True, 2, 45, COOL),
    ("Cabbage", "Brassicaceae", "transplant", 70, 6, -2, 18, 1.0, True, 2, 45, COOL),
    ("Kale", "Brassicaceae", "transplant", 55, 5, -3, 12, 1.0, True, 2, 45, COOL),
    ("Lettuce", "Asteraceae", "direct", 45, None, -3, 8, 1.0, True, 4, 40, COOL),
    ("Spinach", "Amaranthaceae", "direct", 40, None, -4, 4, 1.0, True, 4, 40, COOL),
    ("Peas", "Fabaceae", "direct", 60, None, -5, 2, 1.0, True, 2, 45, COOL),
    ("Bush Beans", "Fabaceae", "direct", 55, None, 1, 4, 1.0, False, 2, 60, WARM),
    ("Carrot", "Apiaceae", "direct", 70, None, -2, 2, 1.0, True, 4, 45, COOL),
    ("Beet", "Amaranthaceae", "direct", 55, None, -2, 3, 1.0, True, 3, 50, COOL),
    ("Radish", "Brassicaceae", "direct", 25, None, -4, 2, 1.0, True, 4, 45, COOL),
    ("Onion", "Amaryllidaceae", "transplant", 100, 10, -3, 4, 1.0, True, 4, 45, COOL),
    ("Garlic", "Amaryllidaceae", "direct", 240, None, -20, 6, 0.5, True, 4, None, COOL),
    ("Cucumber", "Cucurbitaceae", "direct", 55, None, 2, 12, 1.5, False, 1, 65, WARM),
    ("Zucchini", "Cucurbitaceae", "direct", 50, None, 2, 36, 1.5, False, 1, 65, WARM),
    ("Winter Squash", "Cucurbitaceae", "direct", 100, None, 2, 48, 1.5, False, 1, 65, WARM),
    ("Sweet Corn", "Poaceae", "direct", 80, None, 2, 10, 1.5, False, 2, 60, WARM),
    ("Potato", "Solanaceae", "direct", 90, None, -2, 12, 1.5, False, 1, 45, COOL),
    ("Basil", "Lamiaceae", "transplant", 60, 6, 2, 10, 1.0, False, 3, 65, WARM),
]


# Typical years of seed viability in good storage (None for crops grown from tubers/cloves).
SEED_LIFE_YEARS = {
    "Tomato": 4, "Pepper": 2, "Eggplant": 4, "Broccoli": 3, "Cabbage": 4, "Kale": 4,
    "Lettuce": 3, "Spinach": 2, "Peas": 3, "Bush Beans": 3, "Carrot": 3, "Beet": 4,
    "Radish": 4, "Onion": 1, "Garlic": None, "Cucumber": 5, "Zucchini": 4,
    "Winter Squash": 4, "Sweet Corn": 2, "Potato": None, "Basil": 5,
}


def _market_fields(row: tuple) -> dict:
    rows_per_bed, min_soil_f, gdd_base = row[9], row[10], row[11]
    return {
        "rows_per_bed": rows_per_bed,
        "min_soil_temp_c": f_to_c(min_soil_f) if min_soil_f is not None else None,
        "gdd_base_c": gdd_base,
        "seed_life_years": SEED_LIFE_YEARS.get(row[0]),
    }


def seed_starter_data(db: Session) -> None:
    if db.scalar(select(func.count()).select_from(GardenProfile)) == 0:
        db.add(GardenProfile(id=1))

    if db.scalar(select(func.count()).select_from(Crop)) == 0:
        for row in STARTER_CROPS:
            name, family, method, dtm, indoor, out, spacing, water, hardy = row[:9]
            db.add(
                Crop(
                    name=name,
                    family=family,
                    sow_method=method,
                    days_to_maturity=dtm,
                    start_indoors_weeks_before_frost=indoor,
                    plant_out_weeks_from_frost=out,
                    spacing_in=spacing,
                    water_in_per_week=water,
                    frost_tolerant=hardy,
                    **_market_fields(row),
                )
            )
    else:
        # Upgrades from older versions: fill new fields on starter crops the user hasn't set.
        by_name = {row[0]: row for row in STARTER_CROPS}
        for crop in db.scalars(select(Crop).where(Crop.variety.is_(None))):
            row = by_name.get(crop.name)
            if row is None:
                continue
            for field, value in _market_fields(row).items():
                if getattr(crop, field) is None:
                    setattr(crop, field, value)
    db.commit()


def get_profile(db: Session) -> GardenProfile:
    profile = db.get(GardenProfile, 1)
    if profile is None:
        profile = GardenProfile(id=1)
        db.add(profile)
        db.commit()
    return profile
