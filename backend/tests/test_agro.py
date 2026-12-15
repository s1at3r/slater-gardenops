from datetime import date, datetime, timedelta

from app.services.agro import (
    Hour,
    assess_disease_risk,
    c_days_to_f_days,
    gdd,
    sow_status,
    spray_windows,
    summarize_days,
)
from app.services.layout import bed_feet_needed, plant_counts

T0 = datetime(2027, 6, 1, 0, 0)


def hours(n: int, start: datetime = T0, **kw) -> list[Hour]:
    defaults = dict(temp_c=20.0, rh_pct=60.0, precip_mm=0.0, wind_kmh=8.0, gust_kmh=12.0)
    defaults.update(kw)
    return [
        Hour(time=start + timedelta(hours=i), is_day=6 <= (start + timedelta(hours=i)).hour < 20,
             **defaults)
        for i in range(n)
    ]


# ---------- degree days ----------
def test_gdd_basic_and_caps():
    assert gdd(25, 15, base_c=10) == 10  # (25+15)/2 - 10
    assert gdd(8, 2, base_c=10) == 0  # entirely below base
    assert gdd(36, 20, base_c=10) == 15  # high capped at 30
    assert gdd(20, 4, base_c=10) == 5  # low floored at base: (20+10)/2 - 10


def test_degree_day_unit_conversion():
    assert c_days_to_f_days(10) == 18


# ---------- disease ----------
def test_hutton_period_needs_two_consecutive_days():
    day1 = hours(24, T0, temp_c=14.0, rh_pct=95.0)
    day2 = hours(24, T0 + timedelta(days=1), temp_c=14.0, rh_pct=95.0)
    days = assess_disease_risk(summarize_days(day1 + day2))
    blight = [[r for r in d.risks if r["disease"] == "Late blight"][0] for d in days]
    assert [b["level"] for b in blight] == ["watch", "high"]


def test_cold_humid_days_are_not_hutton():
    days = assess_disease_risk(summarize_days(hours(48, temp_c=7.0, rh_pct=95.0)))
    assert not any(r["disease"] == "Late blight" for d in days for r in d.risks)


def test_downy_mildew_and_leaf_spot_from_wet_hours():
    dry = hours(12, T0, rh_pct=60.0)
    wet = hours(12, T0 + timedelta(hours=12), temp_c=18.0, rh_pct=96.0)
    [day] = assess_disease_risk(summarize_days(dry + wet))
    assert day.wet_hours == 12
    names = {r["disease"]: r["level"] for r in day.risks}
    assert names["Downy mildew"] == "high"
    assert names["Fungal leaf spots"] == "elevated"


def test_dry_day_has_no_risk():
    [day] = assess_disease_risk(summarize_days(hours(24)))
    assert day.risks == [] and day.wet_hours == 0


# ---------- spray windows ----------
def test_spray_window_is_daylight_and_calm():
    windows = spray_windows(hours(24), start=T0)
    assert len(windows) == 1
    w = windows[0]
    assert w["start"].hour == 6 and w["end"].hour == 20 and w["hours"] == 14


def test_rain_soon_after_closes_window():
    hs = hours(24)
    hs[14] = Hour(time=hs[14].time, temp_c=20, rh_pct=90, precip_mm=2.0, wind_kmh=8, gust_kmh=12)
    windows = spray_windows(hs, start=T0)
    # Hours 10-13 are within 4h of rain at 14:00, so the first window is 06:00-10:00.
    assert windows[0]["start"].hour == 6 and windows[0]["end"].hour == 10
    assert windows[1]["start"].hour == 15


def test_windy_or_dead_calm_is_not_sprayable():
    assert spray_windows(hours(24, wind_kmh=25.0), start=T0) == []
    assert spray_windows(hours(24, wind_kmh=1.0), start=T0) == []


# ---------- soil ----------
def test_sow_status():
    assert sow_status(10, recent_c=12, upcoming_c=13) == "ready"
    assert sow_status(10, recent_c=8, upcoming_c=11) == "soon"
    assert sow_status(10, recent_c=8, upcoming_c=9) == "too_cold"
    assert sow_status(10, recent_c=None, upcoming_c=None) == "unknown"


def test_summaries_average_soil_temperature():
    [day] = summarize_days(hours(24, soil_temp_c=11.0))
    assert day.soil_temp_c == 11.0 and day.day == date(2027, 6, 1)


# ---------- bed-feet ----------
def test_plant_counts_direct_and_transplant():
    lettuce = plant_counts(100, 4, 8, "direct", germination_pct=80)
    assert lettuce.plants == 600 and lettuce.seeds_or_cells == 750
    tomato = plant_counts(100, 1, 24, "transplant")
    assert tomato.plants == 50 and tomato.seeds_or_cells == 55
    assert plant_counts(None, 4, 8, "direct").plants is None


def test_bed_feet_needed():
    assert bed_feet_needed(600, 4, 8) == 100.0
