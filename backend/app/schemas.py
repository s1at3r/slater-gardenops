from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import BedKind, CareKind, PlantingStatus, SowMethod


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


# ---------- Beds ----------
class BedIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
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
    auto_schedule: bool = Field(
        default=True,
        description="Fill in any missing dates from the crop's timing and your frost dates.",
    )


class PlantingUpdate(BaseModel):
    bed_id: int | None = None
    quantity: int | None = None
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
    crop: CropOut
    bed_name: str | None = None


class SuccessionIn(BaseModel):
    crop_id: int
    bed_id: int | None = None
    first_plant_out: date
    count: int = Field(ge=1, le=26)
    interval_days: int = Field(ge=1, le=120)
    quantity: int | None = None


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
