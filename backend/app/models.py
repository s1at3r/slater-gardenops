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


class SeedUnit(StrEnum):
    seeds = "seeds"
    g = "g"
    oz = "oz"
    lb = "lb"  # seed potatoes, garlic, onion sets


class SeedTxnKind(StrEnum):
    receive = "receive"  # stock arrives (purchase, saved seed, gift)
    sow = "sow"  # checked out to a planting
    adjust = "adjust"  # correction, signed
    count = "count"  # physical count reconciliation; stores the delta
    germ_test = "germ_test"  # seeds used in a germination test
    dispose = "dispose"  # composted, given away, expired


class HarvestGrade(StrEnum):
    a = "a"
    b = "b"
    seconds = "seconds"
    cull = "cull"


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


class Field(Base):
    """A field or growing area, e.g. "North field" or "Home garden"."""

    __tablename__ = "fields"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    area_acres: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    blocks: Mapped[list["Block"]] = relationship(
        back_populates="field", order_by="Block.name"
    )


class Block(Base):
    """A group of beds managed together (same crop family, irrigation zone or rotation slot)."""

    __tablename__ = "blocks"

    id: Mapped[int] = mapped_column(primary_key=True)
    field_id: Mapped[int] = mapped_column(ForeignKey("fields.id"))
    name: Mapped[str] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)

    field: Mapped[Field] = relationship(back_populates="blocks")
    beds: Mapped[list["Bed"]] = relationship(back_populates="block", order_by="Bed.id")


class Bed(Base):
    """A bed. For market gardens, length_ft is the bed's usable length in bed-feet."""

    __tablename__ = "beds"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    block_id: Mapped[int | None] = mapped_column(ForeignKey("blocks.id"))
    kind: Mapped[str] = mapped_column(String(20), default=BedKind.raised)
    length_ft: Mapped[float | None] = mapped_column(Float)
    width_ft: Mapped[float | None] = mapped_column(Float)
    location: Mapped[str | None] = mapped_column(String(200))
    soil_notes: Mapped[str | None] = mapped_column(Text)
    irrigation: Mapped[str | None] = mapped_column(String(120))  # drip, soaker, hand, sprinkler
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    plantings: Mapped[list["Planting"]] = relationship(back_populates="bed")
    block: Mapped[Block | None] = relationship(back_populates="beds")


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
    # Market-garden layout: rows across a standard bed; spacing_in is the in-row spacing.
    rows_per_bed: Mapped[int | None] = mapped_column(Integer)
    germination_pct: Mapped[float | None] = mapped_column(Float)
    # Weather-driven timing.
    min_soil_temp_c: Mapped[float | None] = mapped_column(Float)  # to direct sow / plant out
    gdd_base_c: Mapped[float | None] = mapped_column(Float)  # growing degree day base temp
    gdd_to_maturity: Mapped[float | None] = mapped_column(Float)  # in °C-days, variety specific
    # Inventory: how many years seed stays viable in good storage, and the stock to keep on hand.
    seed_life_years: Mapped[int | None] = mapped_column(Integer)
    min_stock_seeds: Mapped[int | None] = mapped_column(Integer)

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
    bed_feet: Mapped[float | None] = mapped_column(Float)  # how much of the bed this uses
    rows: Mapped[int | None] = mapped_column(Integer)  # overrides crop.rows_per_bed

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


class WeatherHistory(Base):
    """One row per past day, kept so growing degree days can be summed since planting.

    Filled automatically from the forecast service's recent-past data. Always metric.
    """

    __tablename__ = "weather_history"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    tmax_c: Mapped[float | None] = mapped_column(Float)
    tmin_c: Mapped[float | None] = mapped_column(Float)
    precip_mm: Mapped[float | None] = mapped_column(Float)
    et0_mm: Mapped[float | None] = mapped_column(Float)
    soil_temp_c: Mapped[float | None] = mapped_column(Float)  # daily mean at 6 cm
    wet_hours: Mapped[int | None] = mapped_column(Integer)


class SeedLot(Base):
    """A seed lot treated as an asset: one packet, bag or batch of saved seed.

    Quantities live in the append-only ledger (`SeedTransaction`); on-hand stock is the sum.
    """

    __tablename__ = "seed_lots"

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_tag: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    variety: Mapped[str | None] = mapped_column(String(120))  # if the crop entry is generic
    vendor: Mapped[str | None] = mapped_column(String(120))
    vendor_sku: Mapped[str | None] = mapped_column(String(60))
    lot_number: Mapped[str | None] = mapped_column(String(60))
    packed_for_year: Mapped[int | None] = mapped_column(Integer)
    received_on: Mapped[date | None] = mapped_column(Date)
    unit: Mapped[str] = mapped_column(String(10), default=SeedUnit.seeds)
    seeds_per_gram: Mapped[float | None] = mapped_column(Float)
    cost: Mapped[float | None] = mapped_column(Float)
    organic: Mapped[bool] = mapped_column(default=False)
    treated: Mapped[bool] = mapped_column(default=False)
    saved_seed: Mapped[bool] = mapped_column(default=False)
    storage_location: Mapped[str | None] = mapped_column(String(120))  # e.g. "Fridge bin 2"
    germination_pct: Mapped[float | None] = mapped_column(Float)  # latest test or packet value
    germ_tested_on: Mapped[date | None] = mapped_column(Date)
    retired: Mapped[bool] = mapped_column(default=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    crop: Mapped[Crop] = relationship()
    transactions: Mapped[list["SeedTransaction"]] = relationship(
        back_populates="lot",
        order_by="SeedTransaction.occurred_at",
        cascade="all, delete-orphan",
    )


class SeedTransaction(Base):
    """Ledger entry. Never edited; mistakes are fixed with an `adjust` entry (audit trail)."""

    __tablename__ = "seed_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    lot_id: Mapped[int] = mapped_column(ForeignKey("seed_lots.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[float] = mapped_column(Float)  # signed, in the lot's unit
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    planting_id: Mapped[int | None] = mapped_column(
        ForeignKey("plantings.id", ondelete="SET NULL")
    )
    note: Mapped[str | None] = mapped_column(Text)

    lot: Mapped[SeedLot] = relationship(back_populates="transactions")


class HarvestRecord(Base):
    __tablename__ = "harvests"

    id: Mapped[int] = mapped_column(primary_key=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    planting_id: Mapped[int | None] = mapped_column(
        ForeignKey("plantings.id", ondelete="SET NULL")
    )
    bed_id: Mapped[int | None] = mapped_column(ForeignKey("beds.id", ondelete="SET NULL"))
    harvested_on: Mapped[date] = mapped_column(Date, index=True)
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(20))  # lb, oz, kg, bunch, each, pint, head...
    grade: Mapped[str] = mapped_column(String(10), default=HarvestGrade.a)
    destination: Mapped[str | None] = mapped_column(String(30))  # market, csa, wholesale...
    price_per_unit: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    crop: Mapped[Crop] = relationship()
    planting: Mapped[Planting | None] = relationship()
    bed: Mapped[Bed | None] = relationship()
