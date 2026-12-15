from datetime import date

from app.services.planner import (
    CropTiming,
    fits_before_fall_frost,
    frost_date_for_season,
    plan_dates,
    succession_dates,
)

FROST = date(2027, 4, 20)
TOMATO = CropTiming("transplant", 75, 7, 2)
LETTUCE = CropTiming("direct", 45, None, -3)
BROCCOLI = CropTiming("transplant", 60, 6, -2)


def test_transplant_crop_dates():
    p = plan_dates(TOMATO, FROST)
    assert p.plant_out == date(2027, 5, 4)  # 2 weeks after frost
    assert p.start_indoors == date(2027, 3, 2)  # 7 weeks before frost
    assert p.expected_harvest == date(2027, 7, 18)  # 75 days after plant-out


def test_cool_season_transplant_before_frost():
    p = plan_dates(BROCCOLI, FROST)
    assert p.plant_out == date(2027, 4, 6)
    assert p.start_indoors == date(2027, 3, 9)  # still 6 weeks before frost


def test_direct_sow_has_no_indoor_start():
    p = plan_dates(LETTUCE, FROST)
    assert p.start_indoors is None
    assert p.plant_out == date(2027, 3, 30)


def test_explicit_plant_out_overrides_frost_math():
    p = plan_dates(TOMATO, FROST, plant_out=date(2027, 5, 20))
    assert p.plant_out == date(2027, 5, 20)
    assert p.start_indoors == date(2027, 3, 18)


def test_succession_dates():
    assert succession_dates(date(2027, 4, 1), 3, 14) == [
        date(2027, 4, 1),
        date(2027, 4, 15),
        date(2027, 4, 29),
    ]


def test_frost_date_projects_to_season_and_handles_leap_day():
    assert frost_date_for_season(date(2024, 4, 20), 2027) == date(2027, 4, 20)
    assert frost_date_for_season(date(2024, 2, 29), 2027) == date(2027, 2, 28)


def test_fall_frost_check():
    fall = date(2026, 10, 15)
    assert fits_before_fall_frost(date(2027, 10, 1), fall, frost_tolerant=False)
    assert not fits_before_fall_frost(date(2027, 10, 30), fall, frost_tolerant=False)
    assert fits_before_fall_frost(date(2027, 10, 30), fall, frost_tolerant=True)
