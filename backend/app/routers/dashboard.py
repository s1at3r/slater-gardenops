from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import Bed, Planting
from app.routers.care import _try_forecast, compute_tasks
from app.routers.greenhouse import sensor_statuses
from app.schemas import DashboardOut, FieldSummary
from app.seed import get_profile
from app.services import weather as weather_svc
from app.services.field_conditions import build_field_conditions, record_history
from app.services.planner import frost_date_for_season

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

UPCOMING_WINDOW = timedelta(days=21)


def _field_summary(db: Session, profile) -> FieldSummary | None:
    """Today's soil, spray and disease picture, or None when there's no location or forecast."""
    if profile.latitude is None or profile.longitude is None:
        return None
    try:
        raw = weather_svc.get_raw_forecast(profile.latitude, profile.longitude, profile.timezone)
    except weather_svc.WeatherUnavailable:
        return None
    record_history(db, raw)
    fc = build_field_conditions(db, raw, profile)
    soon = [d for d in fc.disease if raw.today <= d.day <= raw.today + timedelta(days=2)]
    alerts = sorted(
        {f"{r.disease} ({r.level})" for d in soon for r in d.risks if r.level != "watch"}
    )
    return FieldSummary(
        soil_temp_now=fc.soil_temp_now,
        temp_unit=fc.temp_unit,
        next_spray_window=fc.spray_windows[0] if fc.spray_windows else None,
        disease_alerts=alerts,
        sow_ready=[r.crop for r in fc.sow_readiness if r.status == "ready"],
    )


@router.get("", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db)):
    today = date.today()
    profile = get_profile(db)

    active = db.scalars(
        select(Planting)
        .options(joinedload(Planting.crop), joinedload(Planting.bed))
        .where(Planting.status.not_in(["done", "failed"]))
    ).unique().all()

    upcoming = []
    horizon = today + UPCOMING_WINDOW
    for p in active:
        for label, when in (
            ("Start indoors", p.start_indoors_date),
            ("Plant out / sow", p.plant_out_date),
            ("Harvest", p.expected_harvest_date),
        ):
            if when and today - timedelta(days=3) <= when <= horizon:
                upcoming.append(
                    {
                        "date": when.isoformat(),
                        "action": label,
                        "crop": p.crop.name,
                        "bed": p.bed.name if p.bed else None,
                        "planting_id": p.id,
                    }
                )
    upcoming.sort(key=lambda u: u["date"])

    days_to_frost = None
    if profile.last_spring_frost:
        frost = frost_date_for_season(profile.last_spring_frost, today.year)
        if frost < today:
            frost = frost_date_for_season(profile.last_spring_frost, today.year + 1)
        days_to_frost = (frost - today).days

    tasks = [t for t in compute_tasks(db, today, _try_forecast(db)) if t.due_on <= today]

    return DashboardOut(
        garden_name=profile.name,
        bed_count=db.scalar(select(func.count()).select_from(Bed)) or 0,
        active_plantings=len(active),
        upcoming=upcoming,
        tasks_due=tasks,
        greenhouse=sensor_statuses(db),
        days_to_last_frost=days_to_frost,
        field=_field_summary(db, profile),
    )
