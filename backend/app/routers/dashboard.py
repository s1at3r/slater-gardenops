from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import Bed, Planting
from app.routers.care import _try_forecast, compute_tasks
from app.routers.greenhouse import sensor_statuses
from app.schemas import DashboardOut
from app.seed import get_profile
from app.services.planner import frost_date_for_season

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

UPCOMING_WINDOW = timedelta(days=21)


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
    )
