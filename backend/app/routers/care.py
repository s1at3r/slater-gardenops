from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Bed, CareEvent, CareSchedule, Planting
from app.schemas import (
    CareEventIn,
    CareEventOut,
    CareScheduleIn,
    CareScheduleOut,
    CareTaskOut,
    WeatherOut,
)
from app.seed import get_profile
from app.services import weather as weather_svc
from app.services.greenhouse import as_utc

router = APIRouter(prefix="/api/care", tags=["care"])


def _check_refs(db: Session, bed_id: int | None, planting_id: int | None) -> None:
    if bed_id is not None and db.get(Bed, bed_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Bed not found")
    if planting_id is not None and db.get(Planting, planting_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Planting not found")


# ---------- Events (the log) ----------
@router.get("/events", response_model=list[CareEventOut])
def list_events(
    kind: str | None = None,
    bed_id: int | None = None,
    days: int = Query(default=90, ge=1, le=3650),
    db: Session = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    stmt = select(CareEvent).where(CareEvent.occurred_at >= since)
    if kind:
        stmt = stmt.where(CareEvent.kind == kind)
    if bed_id is not None:
        stmt = stmt.where(CareEvent.bed_id == bed_id)
    return db.scalars(stmt.order_by(CareEvent.occurred_at.desc())).all()


@router.post("/events", response_model=CareEventOut, status_code=status.HTTP_201_CREATED)
def log_event(body: CareEventIn, db: Session = Depends(get_db)):
    _check_refs(db, body.bed_id, body.planting_id)
    data = body.model_dump()
    data["occurred_at"] = data["occurred_at"] or datetime.now(timezone.utc)
    event = CareEvent(**data)
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(event_id: int, db: Session = Depends(get_db)):
    event = db.get(CareEvent, event_id)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found")
    db.delete(event)
    db.commit()


# ---------- Schedules ----------
@router.get("/schedules", response_model=list[CareScheduleOut])
def list_schedules(db: Session = Depends(get_db)):
    return db.scalars(select(CareSchedule).order_by(CareSchedule.id)).all()


@router.post("/schedules", response_model=CareScheduleOut, status_code=status.HTTP_201_CREATED)
def create_schedule(body: CareScheduleIn, db: Session = Depends(get_db)):
    _check_refs(db, body.bed_id, body.planting_id)
    sched = CareSchedule(**body.model_dump())
    db.add(sched)
    db.commit()
    db.refresh(sched)
    return sched


@router.put("/schedules/{schedule_id}", response_model=CareScheduleOut)
def update_schedule(schedule_id: int, body: CareScheduleIn, db: Session = Depends(get_db)):
    sched = db.get(CareSchedule, schedule_id)
    if sched is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Schedule not found")
    _check_refs(db, body.bed_id, body.planting_id)
    for field, value in body.model_dump().items():
        setattr(sched, field, value)
    db.commit()
    return sched


@router.delete("/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule(schedule_id: int, db: Session = Depends(get_db)):
    sched = db.get(CareSchedule, schedule_id)
    if sched is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Schedule not found")
    db.delete(sched)
    db.commit()


# ---------- Tasks (what's due) ----------
def _target_label(db: Session, s: CareSchedule) -> str:
    if s.planting_id:
        p = db.get(Planting, s.planting_id)
        if p:
            return f"{p.crop.name}" + (f" in {p.bed.name}" if p.bed else "")
    if s.bed_id:
        bed = db.get(Bed, s.bed_id)
        if bed:
            return bed.name
    return "Whole garden"


def _try_forecast(db: Session) -> WeatherOut | None:
    profile = get_profile(db)
    if profile.latitude is None or profile.longitude is None:
        return None
    try:
        return weather_svc.get_forecast(
            profile.latitude, profile.longitude, profile.timezone, profile.units
        )
    except weather_svc.WeatherUnavailable:
        return None


def compute_tasks(
    db: Session, today: date | None = None, forecast: WeatherOut | None = None
) -> list[CareTaskOut]:
    today = today or date.today()
    skip_water = weather_svc.should_skip_watering(forecast)
    tasks: list[CareTaskOut] = []

    for s in db.scalars(select(CareSchedule).where(CareSchedule.active.is_(True))):
        stmt = select(func.max(CareEvent.occurred_at)).where(CareEvent.kind == s.kind)
        if s.planting_id:
            stmt = stmt.where(CareEvent.planting_id == s.planting_id)
        elif s.bed_id:
            stmt = stmt.where(CareEvent.bed_id == s.bed_id)
        last = db.scalar(stmt)
        last = as_utc(last) if last else None
        due_on = (last.date() + timedelta(days=s.every_days)) if last else today
        tasks.append(
            CareTaskOut(
                schedule=CareScheduleOut.model_validate(s),
                target=_target_label(db, s),
                last_done=last,
                due_on=due_on,
                overdue_days=max((today - due_on).days, 0),
                skipped_for_rain=bool(s.kind == "water" and s.skip_if_rain and skip_water),
            )
        )
    tasks.sort(key=lambda t: t.due_on)
    return tasks


@router.get("/tasks", response_model=list[CareTaskOut])
def list_tasks(
    due_only: bool = Query(default=False, description="Only tasks due today or earlier"),
    db: Session = Depends(get_db),
):
    tasks = compute_tasks(db, forecast=_try_forecast(db))
    if due_only:
        tasks = [t for t in tasks if t.due_on <= date.today()]
    return tasks
