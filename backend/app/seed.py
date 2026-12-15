"""Starter crop library. Timings are typical seed-packet values; edit them to match your varieties.

Columns: name, family, sow_method, days_to_maturity, start_indoors_weeks_before_frost,
plant_out_weeks_from_frost, spacing_in, water_in_per_week, frost_tolerant
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Crop, GardenProfile

STARTER_CROPS = [
    ("Tomato", "Solanaceae", "transplant", 75, 7, 2, 24, 1.5, False),
    ("Pepper", "Solanaceae", "transplant", 70, 9, 2, 18, 1.0, False),
    ("Eggplant", "Solanaceae", "transplant", 75, 9, 3, 24, 1.0, False),
    ("Broccoli", "Brassicaceae", "transplant", 60, 6, -2, 18, 1.0, True),
    ("Cabbage", "Brassicaceae", "transplant", 70, 6, -2, 18, 1.0, True),
    ("Kale", "Brassicaceae", "transplant", 55, 5, -3, 12, 1.0, True),
    ("Lettuce", "Asteraceae", "direct", 45, None, -3, 8, 1.0, True),
    ("Spinach", "Amaranthaceae", "direct", 40, None, -4, 4, 1.0, True),
    ("Peas", "Fabaceae", "direct", 60, None, -5, 2, 1.0, True),
    ("Bush Beans", "Fabaceae", "direct", 55, None, 1, 4, 1.0, False),
    ("Carrot", "Apiaceae", "direct", 70, None, -2, 2, 1.0, True),
    ("Beet", "Amaranthaceae", "direct", 55, None, -2, 3, 1.0, True),
    ("Radish", "Brassicaceae", "direct", 25, None, -4, 2, 1.0, True),
    ("Onion", "Amaryllidaceae", "transplant", 100, 10, -3, 4, 1.0, True),
    ("Garlic", "Amaryllidaceae", "direct", 240, None, -20, 6, 0.5, True),
    ("Cucumber", "Cucurbitaceae", "direct", 55, None, 2, 12, 1.5, False),
    ("Zucchini", "Cucurbitaceae", "direct", 50, None, 2, 36, 1.5, False),
    ("Winter Squash", "Cucurbitaceae", "direct", 100, None, 2, 48, 1.5, False),
    ("Sweet Corn", "Poaceae", "direct", 80, None, 2, 10, 1.5, False),
    ("Potato", "Solanaceae", "direct", 90, None, -2, 12, 1.5, False),
    ("Basil", "Lamiaceae", "transplant", 60, 6, 2, 10, 1.0, False),
]


def seed_starter_data(db: Session) -> None:
    if db.scalar(select(func.count()).select_from(GardenProfile)) == 0:
        db.add(GardenProfile(id=1))
    if db.scalar(select(func.count()).select_from(Crop)) == 0:
        for name, family, method, dtm, indoor, out, spacing, water, hardy in STARTER_CROPS:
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
                )
            )
    db.commit()


def get_profile(db: Session) -> GardenProfile:
    profile = db.get(GardenProfile, 1)
    if profile is None:
        profile = GardenProfile(id=1)
        db.add(profile)
        db.commit()
    return profile
