"""Sensor reading ingest (shared by the HTTP endpoint and the MQTT listener) and alert rules."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import GardenProfile, Sensor, SensorReading
from app.schemas import ReadingIn

STALE_AFTER = timedelta(minutes=30)


def as_utc(dt: datetime) -> datetime:
    """SQLite drops tzinfo; treat naive datetimes as UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def ingest_reading(db: Session, reading: ReadingIn, auto_register: bool = True) -> SensorReading:
    sensor = db.scalar(select(Sensor).where(Sensor.key == reading.sensor_key))
    if sensor is None:
        if not auto_register:
            raise LookupError(f"Unknown sensor {reading.sensor_key!r}")
        sensor = Sensor(key=reading.sensor_key, name=reading.sensor_key)
        db.add(sensor)
        db.flush()

    row = SensorReading(
        sensor_id=sensor.id,
        recorded_at=reading.recorded_at or datetime.now(timezone.utc),
        temperature_c=reading.temperature_c,
        humidity_pct=reading.humidity_pct,
        soil_moisture_pct=reading.soil_moisture_pct,
        light_lux=reading.light_lux,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def alerts_for(reading: SensorReading | None, profile: GardenProfile | None) -> list[str]:
    if reading is None or profile is None:
        return []
    alerts: list[str] = []
    t = reading.temperature_c
    if t is not None and t <= profile.greenhouse_min_temp_c:
        alerts.append(f"Too cold: {t:.1f}°C (min {profile.greenhouse_min_temp_c:.0f}°C)")
    if t is not None and t >= profile.greenhouse_max_temp_c:
        alerts.append(
            f"Too hot: {t:.1f}°C (max {profile.greenhouse_max_temp_c:.0f}°C), vent or shade"
        )
    h = reading.humidity_pct
    if h is not None and h >= profile.greenhouse_max_humidity_pct:
        alerts.append(f"Humidity {h:.0f}%: increase airflow to prevent mildew")
    s = reading.soil_moisture_pct
    if s is not None and s < 20:
        alerts.append(f"Soil moisture low ({s:.0f}%)")
    return alerts


def is_stale(reading: SensorReading | None, now: datetime | None = None) -> bool:
    if reading is None:
        return True
    now = now or datetime.now(timezone.utc)
    return now - as_utc(reading.recorded_at) > STALE_AFTER
