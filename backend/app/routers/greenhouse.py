from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Sensor, SensorReading
from app.schemas import ReadingIn, ReadingOut, SensorIn, SensorOut, SensorStatus
from app.seed import get_profile
from app.services.greenhouse import alerts_for, ingest_reading, is_stale

router = APIRouter(prefix="/api/greenhouse", tags=["greenhouse"])


def _get_sensor_or_404(db: Session, sensor_id: int) -> Sensor:
    sensor = db.get(Sensor, sensor_id)
    if sensor is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sensor not found")
    return sensor


def sensor_statuses(db: Session) -> list[SensorStatus]:
    profile = get_profile(db)
    out = []
    for sensor in db.scalars(select(Sensor).order_by(Sensor.name)):
        latest = db.scalar(
            select(SensorReading)
            .where(SensorReading.sensor_id == sensor.id)
            .order_by(SensorReading.recorded_at.desc())
            .limit(1)
        )
        out.append(
            SensorStatus(
                sensor=SensorOut.model_validate(sensor),
                latest=ReadingOut.model_validate(latest) if latest else None,
                alerts=alerts_for(latest, profile),
                stale=is_stale(latest),
            )
        )
    return out


@router.get("/sensors", response_model=list[SensorStatus])
def list_sensors(db: Session = Depends(get_db)):
    return sensor_statuses(db)


@router.post("/sensors", response_model=SensorOut, status_code=status.HTTP_201_CREATED)
def create_sensor(body: SensorIn, db: Session = Depends(get_db)):
    if db.scalar(select(Sensor).where(Sensor.key == body.key)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A sensor with that key already exists")
    sensor = Sensor(**body.model_dump())
    db.add(sensor)
    db.commit()
    db.refresh(sensor)
    return sensor


@router.put("/sensors/{sensor_id}", response_model=SensorOut)
def update_sensor(sensor_id: int, body: SensorIn, db: Session = Depends(get_db)):
    sensor = _get_sensor_or_404(db, sensor_id)
    clash = db.scalar(select(Sensor).where(Sensor.key == body.key, Sensor.id != sensor_id))
    if clash:
        raise HTTPException(status.HTTP_409_CONFLICT, "A sensor with that key already exists")
    for field, value in body.model_dump().items():
        setattr(sensor, field, value)
    db.commit()
    return sensor


@router.delete("/sensors/{sensor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sensor(sensor_id: int, db: Session = Depends(get_db)):
    db.delete(_get_sensor_or_404(db, sensor_id))
    db.commit()


@router.get("/sensors/{sensor_id}/readings", response_model=list[ReadingOut])
def readings(
    sensor_id: int,
    hours: int = Query(default=24, ge=1, le=24 * 90),
    db: Session = Depends(get_db),
):
    _get_sensor_or_404(db, sensor_id)
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    stmt = (
        select(SensorReading)
        .where(SensorReading.sensor_id == sensor_id, SensorReading.recorded_at >= since)
        .order_by(SensorReading.recorded_at)
    )
    return db.scalars(stmt).all()


@router.post("/readings", response_model=ReadingOut, status_code=status.HTTP_201_CREATED)
def post_reading(body: ReadingIn, db: Session = Depends(get_db)):
    """HTTP alternative to MQTT for devices that can only make web requests.

    Unknown sensor keys are registered automatically so a new device shows up straight away.
    """
    return ingest_reading(db, body)
