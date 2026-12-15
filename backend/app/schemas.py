from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import (
    BedKind,
    CareKind,
    HarvestGrade,
    PlantingStatus,
    SeedTxnKind,
    SeedUnit,
    SowMethod,
)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Garden profile ----------
class ProfileIn(BaseModel):
    name: str = "My Garden"
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    timezone: str = "auto"
    usda_zone: str | None = None
    last_spring_frost: date | None = None
    first_fall_frost: date | None = None
    units: str = Field(default="imperial", pattern="^(imperial|metric)$")
    greenhouse_min_temp_c: float = 4.0
    greenhouse_max_temp_c: float = 35.0
    greenhouse_max_humidity_pct: float = 90.0


class ProfileOut(ProfileIn, ORM):
    id: int


# ---------- Fields and blocks ----------
class FieldIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    area_acres: float | None = Field(default=None, gt=0)
    notes: str | None = None


class BlockIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    notes: str | None = None


class BlockOut(BlockIn, ORM):
    id: int
    field_id: int
    bed_count: int = 0
    bed_feet: float = 0
    bed_feet_in_use: float = 0


class FieldOut(FieldIn, ORM):
    id: int
    blocks: list[BlockOut] = []
    bed_count: int = 0
    bed_feet: float = 0
    bed_feet_in_use: float = 0


class BulkBedsIn(BaseModel):
    """Create a run of identical beds, e.g. 12 beds of 100 ft x 30 in named A1..A12."""

    count: int = Field(ge=1, le=200)
    prefix: str = Field(default="", max_length=40)
    start_number: int = Field(default=1, ge=0)
    length_ft: float | None = Field(default=None, gt=0)
    width_ft: float | None = Field(default=None, gt=0)
    kind: BedKind = BedKind.in_ground
    irrigation: str | None = None


# ---------- Beds ----------
class BedIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    block_id: int | None = None
    kind: BedKind = BedKind.raised
    length_ft: float | None = Field(default=None, gt=0)
    width_ft: float | None = Field(default=None, gt=0)
    location: str | None = None
    soil_notes: str | None = None
    irrigation: str | None = None


class BedOut(BedIn, ORM):
    id: int
    created_at: datetime
    area_sqft: float | None = None
    block_name: str | None = None
    field_id: int | None = None
    field_name: str | None = None


# ---------- Crops ----------
class CropIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    variety: str | None = None
    family: str | None = None
    sow_method: SowMethod = SowMethod.direct
    days_to_maturity: int = Field(default=60, gt=0, le=1000)
    start_indoors_weeks_before_frost: int | None = Field(default=None, ge=0, le=20)
    # Negative = before last spring frost. Fall-planted crops like garlic go as low as -30.
    plant_out_weeks_from_frost: int = Field(default=0, ge=-30, le=30)
    spacing_in: float | None = Field(default=None, gt=0)
    water_in_per_week: float | None = Field(default=None, ge=0)
    frost_tolerant: bool = False
    notes: str | None = None
    rows_per_bed: int | None = Field(default=None, ge=1, le=12)
    germination_pct: float | None = Field(default=None, gt=0, le=100)
    min_soil_temp_c: float | None = Field(default=None, ge=-5, le=40)
    gdd_base_c: float | None = Field(default=None, ge=-5, le=30)
    gdd_to_maturity: float | None = Field(default=None, gt=0)
    seed_life_years: int | None = Field(default=None, ge=0, le=50)
    min_stock_seeds: int | None = Field(default=None, ge=0)


class CropOut(CropIn, ORM):
    id: int


# ---------- Plantings ----------
class PlantingIn(BaseModel):
    crop_id: int
    bed_id: int | None = None
    season: int | None = None
    quantity: int | None = Field(default=None, gt=0)
    status: PlantingStatus = PlantingStatus.planned
    start_indoors_date: date | None = None
    plant_out_date: date | None = None
    expected_harvest_date: date | None = None
    notes: str | None = None
    bed_feet: float | None = Field(default=None, gt=0)
    rows: int | None = Field(default=None, ge=1, le=12)
    auto_schedule: bool = Field(
        default=True,
        description="Fill in any missing dates from the crop's timing and your frost dates.",
    )


class PlantingUpdate(BaseModel):
    bed_id: int | None = None
    quantity: int | None = None
    bed_feet: float | None = Field(default=None, gt=0)
    rows: int | None = Field(default=None, ge=1, le=12)
    status: PlantingStatus | None = None
    start_indoors_date: date | None = None
    plant_out_date: date | None = None
    expected_harvest_date: date | None = None
    notes: str | None = None


class PlantingOut(ORM):
    id: int
    crop_id: int
    bed_id: int | None
    season: int
    quantity: int | None
    status: PlantingStatus
    start_indoors_date: date | None
    plant_out_date: date | None
    expected_harvest_date: date | None
    notes: str | None
    bed_feet: float | None = None
    rows: int | None = None
    crop: CropOut
    bed_name: str | None = None
    plants: int | None = None
    seeds_or_cells: int | None = None


class SuccessionIn(BaseModel):
    crop_id: int
    bed_id: int | None = None
    first_plant_out: date
    count: int = Field(ge=1, le=26)
    interval_days: int = Field(ge=1, le=120)
    quantity: int | None = None
    bed_feet: float | None = Field(default=None, gt=0)
    rows: int | None = Field(default=None, ge=1, le=12)


# ---------- Care ----------
class CareEventIn(BaseModel):
    kind: CareKind
    occurred_at: datetime | None = None
    bed_id: int | None = None
    planting_id: int | None = None
    amount: float | None = Field(default=None, ge=0)
    unit: str | None = None
    product: str | None = None
    npk: str | None = Field(default=None, pattern=r"^\d+(\.\d+)?-\d+(\.\d+)?-\d+(\.\d+)?$")
    notes: str | None = None


class CareEventOut(CareEventIn, ORM):
    id: int
    occurred_at: datetime


class CareScheduleIn(BaseModel):
    kind: CareKind
    bed_id: int | None = None
    planting_id: int | None = None
    every_days: int = Field(ge=1, le=365)
    product: str | None = None
    skip_if_rain: bool = True
    active: bool = True
    notes: str | None = None


class CareScheduleOut(CareScheduleIn, ORM):
    id: int


class CareTaskOut(BaseModel):
    schedule: CareScheduleOut
    target: str
    last_done: datetime | None
    due_on: date
    overdue_days: int
    skipped_for_rain: bool = False


# ---------- Weather ----------
class WeatherDay(BaseModel):
    day: date
    temp_max: float
    temp_min: float
    precipitation: float
    precipitation_probability: float | None = None
    et0: float | None = None
    weather_code: int | None = None


class WeatherOut(BaseModel):
    units: str
    fetched_at: datetime
    current_temp: float | None
    current_humidity: float | None
    days: list[WeatherDay]
    frost_alert_dates: list[date]
    rain_next_3_days: float
    watering_advice: str


class SoilPoint(BaseModel):
    day: date
    temp: float | None
    observed: bool


class SowReadiness(BaseModel):
    crop_id: int
    crop: str
    min_soil_temp: float
    status: str  # ready | soon | too_cold | unknown


class DegreeDayPoint(BaseModel):
    day: date
    gdd: float
    observed: bool


class PlantingProgress(BaseModel):
    planting_id: int
    crop: str
    bed: str | None
    planted: date
    gdd: float
    gdd_target: float | None
    percent: float | None
    history_complete: bool


class DiseaseRisk(BaseModel):
    disease: str
    level: str  # watch | elevated | high
    reason: str
    crops: str


class DiseaseDay(BaseModel):
    day: date
    wet_hours: int
    risks: list[DiseaseRisk]


class SprayWindow(BaseModel):
    start: datetime
    end: datetime
    hours: int
    max_wind: float | None


class FieldConditionsOut(BaseModel):
    units: str
    temp_unit: str
    wind_unit: str
    soil_temp_now: float | None
    soil: list[SoilPoint]
    sow_readiness: list[SowReadiness]
    gdd_base: float
    gdd_season_total: float
    gdd_season_start: date
    gdd_daily: list[DegreeDayPoint]
    plantings: list[PlantingProgress]
    disease: list[DiseaseDay]
    spray_windows: list[SprayWindow]
    history_days: int


# ---------- Seed inventory ----------
class SeedLotIn(BaseModel):
    crop_id: int
    asset_tag: str | None = Field(
        default=None, max_length=40, pattern=r"^[A-Za-z0-9_\-.]+$",
        description="Leave blank to auto-assign SEED-00001 style tags.",
    )
    variety: str | None = None
    vendor: str | None = None
    vendor_sku: str | None = None
    lot_number: str | None = None
    packed_for_year: int | None = Field(default=None, ge=1900, le=2200)
    received_on: date | None = None
    unit: SeedUnit = SeedUnit.seeds
    seeds_per_gram: float | None = Field(default=None, gt=0)
    cost: float | None = Field(default=None, ge=0)
    organic: bool = False
    treated: bool = False
    saved_seed: bool = False
    storage_location: str | None = None
    germination_pct: float | None = Field(default=None, ge=0, le=100)
    notes: str | None = None


class SeedLotCreate(SeedLotIn):
    quantity_received: float = Field(gt=0)


class SeedTxnIn(BaseModel):
    kind: SeedTxnKind
    quantity: float = Field(description="Positive for receive/sow/dispose; signed for adjust.")
    planting_id: int | None = None
    note: str | None = None


class SeedCountIn(BaseModel):
    counted: float = Field(ge=0, description="Quantity physically on hand, in the lot's unit.")
    note: str | None = None


class GermTestIn(BaseModel):
    sown: int = Field(gt=0)
    sprouted: int = Field(ge=0)
    note: str | None = None


class SeedTxnOut(ORM):
    id: int
    lot_id: int
    kind: str
    quantity: float
    occurred_at: datetime
    planting_id: int | None
    note: str | None
    asset_tag: str | None = None


class SeedLotOut(SeedLotIn, ORM):
    id: int
    asset_tag: str
    retired: bool
    germ_tested_on: date | None
    created_at: datetime
    crop_name: str = ""
    on_hand: float = 0
    seeds_on_hand: float | None = None
    state: str = "active"
    expires_year: int | None = None


class SeedLotDetail(SeedLotOut):
    transactions: list[SeedTxnOut] = []


class SeedCropSummary(BaseModel):
    crop_id: int
    crop: str
    lots: int
    seeds_on_hand: float | None
    seeds_needed: int
    shortfall: int
    min_stock_seeds: int | None
    status: str  # ok | reorder | short | no_stock | unknown
    oldest_usable_tag: str | None


class SowFromInventoryOut(BaseModel):
    planting_id: int
    seeds_needed: int
    seeds_issued: float
    transactions: list[SeedTxnOut]
    shortfall: float


# ---------- Harvests ----------
class HarvestIn(BaseModel):
    crop_id: int | None = Field(default=None, description="Taken from the planting if omitted.")
    planting_id: int | None = None
    bed_id: int | None = None
    harvested_on: date | None = None
    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=20)
    grade: HarvestGrade = HarvestGrade.a
    destination: str | None = Field(default=None, max_length=30)
    price_per_unit: float | None = Field(default=None, ge=0)
    notes: str | None = None


class HarvestOut(ORM):
    id: int
    crop_id: int
    planting_id: int | None
    bed_id: int | None
    harvested_on: date
    quantity: float
    unit: str
    grade: str
    destination: str | None
    price_per_unit: float | None
    notes: str | None
    crop_name: str = ""
    bed_name: str | None = None
    revenue: float | None = None


class HarvestCropSummary(BaseModel):
    crop_id: int
    crop: str
    totals: dict[str, float]  # unit -> quantity
    revenue: float
    bed_feet: float
    revenue_per_bed_foot: float | None
    yield_per_bed_foot: dict[str, float]
    harvests: int
    cull_pct: float | None


class HarvestSummaryOut(BaseModel):
    season: int
    revenue: float
    harvests: int
    by_crop: list[HarvestCropSummary]
    by_destination: dict[str, float]  # destination -> revenue


# ---------- Greenhouse ----------
class SensorIn(BaseModel):
    key: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_\-.]+$")
    name: str
    location: str | None = None
    bed_id: int | None = None


class SensorOut(SensorIn, ORM):
    id: int
    created_at: datetime


class ReadingIn(BaseModel):
    sensor_key: str
    recorded_at: datetime | None = None
    temperature_c: float | None = Field(default=None, ge=-60, le=80)
    humidity_pct: float | None = Field(default=None, ge=0, le=100)
    soil_moisture_pct: float | None = Field(default=None, ge=0, le=100)
    light_lux: float | None = Field(default=None, ge=0)


class ReadingOut(ORM):
    id: int
    sensor_id: int
    recorded_at: datetime
    temperature_c: float | None
    humidity_pct: float | None
    soil_moisture_pct: float | None
    light_lux: float | None


class SensorStatus(BaseModel):
    sensor: SensorOut
    latest: ReadingOut | None
    alerts: list[str]
    stale: bool


# ---------- Dashboard ----------
class DashboardOut(BaseModel):
    garden_name: str
    bed_count: int
    active_plantings: int
    upcoming: list[dict]
    tasks_due: list[CareTaskOut]
    greenhouse: list[SensorStatus]
    days_to_last_frost: int | None
    field: "FieldSummary | None" = None


class FieldSummary(BaseModel):
    soil_temp_now: float | None
    temp_unit: str
    next_spray_window: SprayWindow | None
    disease_alerts: list[str]
    sow_ready: list[str]


DashboardOut.model_rebuild()
