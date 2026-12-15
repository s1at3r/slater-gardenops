"""Database models.

Conventions:
- Garden dimensions use feet/inches (most home gardeners in the US think that way).
- Sensor readings are stored in metric (Celsius, percent, lux); the UI converts for display.
"""

from datetime import date, datetime, timezone
from enum import StrEnum

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BedKind(StrEnum):
    raised = "raised"
    in_ground = "in_ground"
    container = "container"
    greenhouse = "greenhouse"
    orchard = "orchard"


class SowMethod(StrEnum):
    direct = "direct"
    transplant = "transplant"


class PlantingStatus(StrEnum):
    planned = "planned"
    started = "started"  # seeds started indoors
    transplanted = "transplanted"
    sown = "sown"  # direct sown in place
    growing = "growing"
    harvesting = "harvesting"
    done = "done"
    failed = "failed"


class CareKind(StrEnum):
    water = "water"
    fertilize = "fertilize"
    amend = "amend"
    pest = "pest"
    prune = "prune"
    weed = "weed"
    harvest = "harvest"
    note = "note"


class GardenProfile(Base):
    """Single-row table holding site-wide settings."""

    __tablename__ = "garden_profile"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), default="My Garden")
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    timezone: Mapped[str] = mapped_column(String(64), default="auto")
    usda_zone: Mapped[str | None] = mapped_column(String(8))
    last_spring_frost: Mapped[date | None] = mapped_column(Date)
    first_fall_frost: Mapped[date | None] = mapped_column(Date)
    units: Mapped[str] = mapped_column(String(10), default="imperial")  # imperial | metric
    greenhouse_min_temp_c: Mapped[float] = mapped_column(Float, default=4.0)
    greenhouse_max_temp_c: Mapped[float] = mapped_column(Float, default=35.0)
    greenhouse_max_humidity_pct: Mapped[float] = mapped_column(Float, default=90.0)


class Bed(Base):
    __tablename__ = "beds"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20), default=BedKind.raised)
    length_ft: Mapped[float | None] = mapped_column(Float)
    width_ft: Mapped[float | None] = mapped_column(Float)
    location: Mapped[str | None] = mapped_column(String(200))
    soil_notes: Mapped[str | None] = mapped_column(Text)
    irrigation: Mapped[str | None] = mapped_column(String(120))  # drip, soaker, hand, sprinkler
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    plantings: Mapped[list["Planting"]] = relationship(back_populates="bed")


class Crop(Base):
    """A crop/variety in the user's library, with the timing data the planner needs."""

    __tablename__ = "crops"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    variety: Mapped[str | None] = mapped_column(String(120))
    family: Mapped[str | None] = mapped_column(String(60))  # for crop rotation
    sow_method: Mapped[str] = mapped_column(String(20), default=SowMethod.direct)
    days_to_maturity: Mapped[int] = mapped_column(Integer, default=60)
    # Weeks before last spring frost to start seeds indoors (transplant crops only).
    start_indoors_weeks_before_frost: Mapped[int | None] = mapped_column(Integer)
    # Weeks relative to last spring frost to plant out / direct sow (negative = before frost).
    plant_out_weeks_from_frost: Mapped[int] = mapped_column(Integer, default=0)
    spacing_in: Mapped[float | None] = mapped_column(Float)
    water_in_per_week: Mapped[float | None] = mapped_column(Float)
    frost_tolerant: Mapped[bool] = mapped_column(default=False)
    notes: Mapped[str | None] = mapped_column(Text)

    plantings: Mapped[list["Planting"]] = relationship(back_populates="crop")


class Planting(Base):
    __tablename__ = "plantings"

    id: Mapped[int] = mapped_column(primary_key=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    bed_id: Mapped[int | None] = mapped_column(ForeignKey("beds.id"))
    season: Mapped[int] = mapped_column(Integer)
    quantity: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default=PlantingStatus.planned)
    start_indoors_date: Mapped[date | None] = mapped_column(Date)
    plant_out_date: Mapped[date | None] = mapped_column(Date)
    expected_harvest_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    crop: Mapped[Crop] = relationship(back_populates="plantings")
    bed: Mapped[Bed | None] = relationship(back_populates="plantings")


class CareEvent(Base):
    """Anything done to the garden: watering, fertilizing, pest control, harvests..."""

    __tablename__ = "care_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    bed_id: Mapped[int | None] = mapped_column(ForeignKey("beds.id", ondelete="SET NULL"))
    planting_id: Mapped[int | None] = mapped_column(
        ForeignKey("plantings.id", ondelete="SET NULL")
    )
    amount: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(20))  # gal, in, lb, oz, minutes...
    product: Mapped[str | None] = mapped_column(String(120))  # e.g. "Fish emulsion"
    npk: Mapped[str | None] = mapped_column(String(20))  # e.g. "5-1-1"
    notes: Mapped[str | None] = mapped_column(Text)


class CareSchedule(Base):
    """A recurring task, e.g. 'water bed 2 every 3 days' or 'feed tomatoes every 14 days'."""

    __tablename__ = "care_schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    bed_id: Mapped[int | None] = mapped_column(ForeignKey("beds.id", ondelete="CASCADE"))
    planting_id: Mapped[int | None] = mapped_column(ForeignKey("plantings.id", ondelete="CASCADE"))
    every_days: Mapped[int] = mapped_column(Integer)
    product: Mapped[str | None] = mapped_column(String(120))
    # When true, a watering task is skipped if enough rain is forecast.
    skip_if_rain: Mapped[bool] = mapped_column(default=True)
    active: Mapped[bool] = mapped_column(default=True)
    notes: Mapped[str | None] = mapped_column(Text)


class Sensor(Base):
    __tablename__ = "sensors"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(80), unique=True)  # device id used in MQTT topic
    name: Mapped[str] = mapped_column(String(120))
    location: Mapped[str | None] = mapped_column(String(120))  # e.g. "Greenhouse north bench"
    bed_id: Mapped[int | None] = mapped_column(ForeignKey("beds.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id: Mapped[int] = mapped_column(primary_key=True)
    sensor_id: Mapped[int] = mapped_column(ForeignKey("sensors.id", ondelete="CASCADE"), index=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
    temperature_c: Mapped[float | None] = mapped_column(Float)
    humidity_pct: Mapped[float | None] = mapped_column(Float)
    soil_moisture_pct: Mapped[float | None] = mapped_column(Float)
    light_lux: Mapped[float | None] = mapped_column(Float)
