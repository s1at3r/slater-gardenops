"""Weather from Open-Meteo (free, no API key): https://open-meteo.com/

Data is always fetched in metric and converted for display at the edge, so stored history and
agronomic calculations never mix units.
"""

import time
from dataclasses import dataclass
from datetime import date, datetime, timezone

import httpx

from app.config import get_settings
from app.schemas import WeatherDay, WeatherOut
from app.services.agro import Hour

FREEZING_C = 0.0
# Rain over the next 3 days that makes a scheduled watering skippable.
SKIP_RAIN_THRESHOLD = {"imperial": 0.5, "metric": 12.0}  # inches / mm

HOURLY_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "precipitation_probability",
    "wind_speed_10m",
    "wind_gusts_10m",
    "soil_temperature_6cm",
    "is_day",
]
DAILY_VARS = [
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "precipitation_probability_max",
    "et0_fao_evapotranspiration",
    "weather_code",
]


@dataclass(frozen=True)
class Day:
    day: date
    tmax_c: float | None
    tmin_c: float | None
    precip_mm: float | None
    precip_prob: float | None
    et0_mm: float | None
    weather_code: int | None


@dataclass(frozen=True)
class Forecast:
    """Metric forecast plus recent past days. `now` is local time at the garden."""

    fetched_at: datetime
    now: datetime
    current_temp_c: float | None
    current_rh: float | None
    current_wind_kmh: float | None
    days: list[Day]
    hours: list[Hour]

    @property
    def today(self) -> date:
        return self.now.date()

    def past_days(self) -> list[Day]:
        return [d for d in self.days if d.day < self.today]

    def coming_days(self) -> list[Day]:
        return [d for d in self.days if d.day >= self.today]


class WeatherUnavailable(Exception):
    pass


_cache: dict[tuple, tuple[float, Forecast]] = {}


# ---------- unit helpers ----------
def c_to_f(c: float) -> float:
    return c * 9 / 5 + 32


def mm_to_in(mm: float) -> float:
    return mm / 25.4


def temp_out(c: float | None, units: str) -> float | None:
    if c is None:
        return None
    return round(c_to_f(c), 1) if units == "imperial" else round(c, 1)


def precip_out(mm: float | None, units: str) -> float | None:
    if mm is None:
        return None
    return round(mm_to_in(mm), 2) if units == "imperial" else round(mm, 1)


def kmh_out(kmh: float | None, units: str) -> float | None:
    if kmh is None:
        return None
    return round(kmh / 1.609, 1) if units == "imperial" else round(kmh, 1)


# ---------- parsing ----------
def _col(block: dict, name: str, i: int):
    values = block.get(name) or []
    return values[i] if i < len(values) else None


def _flag(value) -> bool:
    return True if value is None else bool(value)


def parse_forecast(payload: dict) -> Forecast:
    daily = payload.get("daily") or {}
    days = [
        Day(
            day=date.fromisoformat(d),
            tmax_c=_col(daily, "temperature_2m_max", i),
            tmin_c=_col(daily, "temperature_2m_min", i),
            precip_mm=_col(daily, "precipitation_sum", i),
            precip_prob=_col(daily, "precipitation_probability_max", i),
            et0_mm=_col(daily, "et0_fao_evapotranspiration", i),
            weather_code=_col(daily, "weather_code", i),
        )
        for i, d in enumerate(daily.get("time", []))
    ]

    hourly = payload.get("hourly") or {}
    hours = [
        Hour(
            time=datetime.fromisoformat(t),
            temp_c=_col(hourly, "temperature_2m", i),
            rh_pct=_col(hourly, "relative_humidity_2m", i),
            precip_mm=_col(hourly, "precipitation", i) or 0.0,
            precip_prob=_col(hourly, "precipitation_probability", i),
            wind_kmh=_col(hourly, "wind_speed_10m", i),
            gust_kmh=_col(hourly, "wind_gusts_10m", i),
            soil_temp_c=_col(hourly, "soil_temperature_6cm", i),
            is_day=_flag(_col(hourly, "is_day", i)),
        )
        for i, t in enumerate(hourly.get("time", []))
    ]

    current = payload.get("current") or {}
    if current.get("time"):
        now = datetime.fromisoformat(current["time"])
    else:  # fall back to the first forecast day at noon
        first = next((d.day for d in days if d.day >= date.today()), date.today())
        now = datetime(first.year, first.month, first.day, 12)

    return Forecast(
        fetched_at=datetime.now(timezone.utc),
        now=now,
        current_temp_c=current.get("temperature_2m"),
        current_rh=current.get("relative_humidity_2m"),
        current_wind_kmh=current.get("wind_speed_10m"),
        days=days,
        hours=hours,
    )


def to_weather_out(f: Forecast, units: str) -> WeatherOut:
    coming = f.coming_days()
    out_days = [
        WeatherDay(
            day=d.day,
            temp_max=temp_out(d.tmax_c, units) or 0.0,
            temp_min=temp_out(d.tmin_c, units) or 0.0,
            precipitation=precip_out(d.precip_mm, units) or 0.0,
            precipitation_probability=d.precip_prob,
            et0=precip_out(d.et0_mm, units),
            weather_code=d.weather_code,
        )
        for d in coming
    ]
    frost = [d.day for d in coming[:7] if d.tmin_c is not None and d.tmin_c <= FREEZING_C]
    rain_3 = precip_out(sum(d.precip_mm or 0 for d in coming[:3]), units) or 0.0
    return WeatherOut(
        units=units,
        fetched_at=f.fetched_at,
        current_temp=temp_out(f.current_temp_c, units),
        current_humidity=f.current_rh,
        days=out_days,
        frost_alert_dates=frost,
        rain_next_3_days=rain_3,
        watering_advice=watering_advice(coming, units),
    )


def watering_advice(coming: list[Day], units: str) -> str:
    if not coming:
        return "No forecast available."
    rain_mm = sum(d.precip_mm or 0 for d in coming[:3])
    rain = precip_out(rain_mm, units) or 0.0
    unit = "in" if units == "imperial" else "mm"
    if rain >= SKIP_RAIN_THRESHOLD[units]:
        return f"{rain:.2f} {unit} of rain expected in the next 3 days: skip scheduled watering."
    if any((d.tmax_c or 0) >= 32 for d in coming[:3]):
        return "Hot days ahead: water deeply in the early morning and check containers daily."
    return "Little rain expected: keep to your watering schedule."


def should_skip_watering(forecast: WeatherOut | None) -> bool:
    if forecast is None:
        return False
    return forecast.rain_next_3_days >= SKIP_RAIN_THRESHOLD[forecast.units]


# ---------- fetching ----------
def _params(lat: float, lon: float, tz: str, past_days: int) -> dict:
    return {
        "latitude": lat,
        "longitude": lon,
        "timezone": tz or "auto",
        "forecast_days": 10,
        "past_days": past_days,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
        "hourly": ",".join(HOURLY_VARS),
        "daily": ",".join(DAILY_VARS),
    }


def get_raw_forecast(lat: float, lon: float, tz: str = "auto", past_days: int = 14) -> Forecast:
    settings = get_settings()
    key = (round(lat, 3), round(lon, 3), tz, past_days)
    cached = _cache.get(key)
    if cached and time.time() - cached[0] < settings.weather_cache_minutes * 60:
        return cached[1]
    try:
        resp = httpx.get(
            settings.open_meteo_url, params=_params(lat, lon, tz, past_days), timeout=15
        )
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        if cached:  # serve stale data rather than nothing
            return cached[1]
        raise WeatherUnavailable(str(exc)) from exc
    result = parse_forecast(resp.json())
    _cache[key] = (time.time(), result)
    return result


def get_forecast(lat: float, lon: float, tz: str = "auto", units: str = "imperial") -> WeatherOut:
    return to_weather_out(get_raw_forecast(lat, lon, tz), units)
