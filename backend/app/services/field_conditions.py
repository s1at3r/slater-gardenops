"""Builds the 'field conditions' report: soil, degree days, disease risk and spray windows.

Also stores past days in `weather_history` so degree days can be summed since planting even
after they drop out of the forecast's recent-past window.
"""

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Crop, GardenProfile, Planting, WeatherHistory
from app.schemas import (
    DegreeDayPoint,
    DiseaseDay,
    DiseaseRisk,
    FieldConditionsOut,
    PlantingProgress,
    SoilPoint,
    SowReadiness,
    SprayWindow,
)
from app.services.agro import (
    assess_disease_risk,
    c_days_to_f_days,
    gdd,
    sow_status,
    spray_windows,
    summarize_days,
)
from app.services.weather import Forecast, kmh_out, temp_out

DEFAULT_GDD_BASE_C = 10.0


def record_history(db: Session, forecast: Forecast) -> int:
    """Upsert completed past days into weather_history. Returns how many rows were written."""
    summaries = {s.day: s for s in summarize_days(forecast.hours)}
    written = 0
    for d in forecast.past_days():
        if d.tmax_c is None or d.tmin_c is None:
            continue
        s = summaries.get(d.day)
        row = db.get(WeatherHistory, d.day) or WeatherHistory(day=d.day)
        row.tmax_c, row.tmin_c = d.tmax_c, d.tmin_c
        row.precip_mm, row.et0_mm = d.precip_mm, d.et0_mm
        row.soil_temp_c = s.soil_temp_c if s else None
        row.wet_hours = s.wet_hours if s else None
        db.add(row)
        written += 1
    db.commit()
    return written


def _gdd_by_day(db: Session, forecast: Forecast, since: date, base_c: float) -> dict[date, float]:
    """Degree days per day from `since` through the forecast: history first, then forecast."""
    values: dict[date, float] = {}
    for h in db.scalars(select(WeatherHistory).where(WeatherHistory.day >= since)):
        if h.tmax_c is not None and h.tmin_c is not None:
            values[h.day] = gdd(h.tmax_c, h.tmin_c, base_c)
    for d in forecast.days:
        if d.day >= since and d.day not in values and d.tmax_c is not None and d.tmin_c is not None:
            values[d.day] = gdd(d.tmax_c, d.tmin_c, base_c)
    return values


def _mean(values: list[float | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def build_field_conditions(
    db: Session, forecast: Forecast, profile: GardenProfile
) -> FieldConditionsOut:
    units = profile.units
    imperial = units == "imperial"
    today = forecast.today

    def dd(value_c: float) -> float:
        return round(c_days_to_f_days(value_c) if imperial else value_c, 1)

    summaries = assess_disease_risk(summarize_days(forecast.hours))
    soil_by_day: dict[date, float | None] = {s.day: s.soil_temp_c for s in summaries}
    for h in db.scalars(
        select(WeatherHistory).where(WeatherHistory.day >= today - timedelta(days=7))
    ):
        soil_by_day.setdefault(h.day, h.soil_temp_c)

    # Soil temperature: last 7 days and next 7.
    soil = [
        SoilPoint(day=d, temp=temp_out(soil_by_day[d], units), observed=d < today)
        for d in sorted(soil_by_day)
        if today - timedelta(days=7) <= d <= today + timedelta(days=7)
    ]
    now_hour = forecast.now.replace(minute=0, second=0, microsecond=0)
    soil_now = next(
        (h.soil_temp_c for h in forecast.hours if h.time == now_hour and h.soil_temp_c is not None),
        soil_by_day.get(today),
    )

    recent = _mean([soil_by_day.get(today - timedelta(days=i)) for i in range(1, 4)])
    upcoming = _mean([soil_by_day.get(today + timedelta(days=i)) for i in range(0, 4)])
    readiness = []
    for crop in db.scalars(select(Crop).where(Crop.min_soil_temp_c.is_not(None))):
        readiness.append(
            SowReadiness(
                crop_id=crop.id,
                crop=crop.name + (f" ({crop.variety})" if crop.variety else ""),
                min_soil_temp=temp_out(crop.min_soil_temp_c, units) or 0.0,
                status=sow_status(crop.min_soil_temp_c, recent, upcoming),
            )
        )
    order = {"ready": 0, "soon": 1, "too_cold": 2, "unknown": 3}
    readiness.sort(key=lambda r: (order.get(r.status, 9), r.min_soil_temp))

    # Degree days, base 10°C / 50°F.
    season_start = date(today.year, 1, 1)
    base_gdd = _gdd_by_day(db, forecast, season_start, DEFAULT_GDD_BASE_C)
    season_total = sum(v for d, v in base_gdd.items() if d <= today)
    gdd_daily = [
        DegreeDayPoint(day=d, gdd=dd(v), observed=d < today)
        for d, v in sorted(base_gdd.items())
        if today - timedelta(days=14) <= d <= today + timedelta(days=7)
    ]
    history_days = db.scalar(select(func.count()).select_from(WeatherHistory)) or 0

    # Degree days since planting for crops in the ground.
    progress = []
    plantings = db.scalars(
        select(Planting)
        .options(joinedload(Planting.crop), joinedload(Planting.bed))
        .where(Planting.status.not_in(["done", "failed"]), Planting.plant_out_date <= today)
    ).unique()
    for p in plantings:
        base = p.crop.gdd_base_c if p.crop.gdd_base_c is not None else DEFAULT_GDD_BASE_C
        if base == DEFAULT_GDD_BASE_C and p.plant_out_date >= season_start:
            by_day = base_gdd
        else:
            by_day = _gdd_by_day(db, forecast, p.plant_out_date, base)
        days_in_ground = (today - p.plant_out_date).days + 1
        span = [p.plant_out_date + timedelta(days=i) for i in range(days_in_ground)]
        total = sum(by_day.get(d, 0.0) for d in span)
        complete = all(d in by_day for d in span)
        target = p.crop.gdd_to_maturity
        progress.append(
            PlantingProgress(
                planting_id=p.id,
                crop=p.crop.name,
                bed=p.bed.name if p.bed else None,
                planted=p.plant_out_date,
                gdd=dd(total),
                gdd_target=dd(target) if target else None,
                percent=round(min(total / target * 100, 999), 0) if target else None,
                history_complete=complete,
            )
        )

    disease = [
        DiseaseDay(day=s.day, wet_hours=s.wet_hours, risks=[DiseaseRisk(**r) for r in s.risks])
        for s in summaries
        if today - timedelta(days=1) <= s.day <= today + timedelta(days=6)
    ]

    windows = [
        SprayWindow(
            start=w["start"], end=w["end"], hours=w["hours"],
            max_wind=kmh_out(w["max_wind_kmh"], units),
        )
        for w in spray_windows(forecast.hours, forecast.now)
    ]

    return FieldConditionsOut(
        units=units,
        temp_unit="°F" if imperial else "°C",
        wind_unit="mph" if imperial else "km/h",
        soil_temp_now=temp_out(soil_now, units),
        soil=soil,
        sow_readiness=readiness,
        gdd_base=50.0 if imperial else DEFAULT_GDD_BASE_C,
        gdd_season_total=dd(season_total),
        gdd_season_start=season_start,
        gdd_daily=gdd_daily,
        plantings=progress,
        disease=disease,
        spray_windows=windows,
        history_days=history_days,
    )
