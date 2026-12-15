"""Weather from Open-Meteo (free, no API key): https://open-meteo.com/"""

import time
from datetime import date, datetime, timezone

import httpx

from app.config import get_settings
from app.schemas import WeatherDay, WeatherOut

FREEZING = {"imperial": 32.0, "metric": 0.0}
# Rain (in the garden's units) over the next 3 days that makes a scheduled watering skippable.
SKIP_RAIN_THRESHOLD = {"imperial": 0.5, "metric": 12.0}

_cache: dict[tuple, tuple[float, WeatherOut]] = {}


class WeatherUnavailable(Exception):
    pass


def _params(lat: float, lon: float, tz: str, units: str) -> dict:
    params = {
        "latitude": lat,
        "longitude": lon,
        "timezone": tz or "auto",
        "forecast_days": 10,
        "current": "temperature_2m,relative_humidity_2m",
        "daily": ",".join(
            [
                "temperature_2m_max",
                "temperature_2m_min",
                "precipitation_sum",
                "precipitation_probability_max",
                "et0_fao_evapotranspiration",
                "weather_code",
            ]
        ),
    }
    if units == "imperial":
        params |= {"temperature_unit": "fahrenheit", "precipitation_unit": "inch"}
    return params


def parse_forecast(payload: dict, units: str) -> WeatherOut:
    daily = payload.get("daily") or {}
    daily_units = payload.get("daily_units") or {}
    # Evapotranspiration may come back in mm even when precipitation is in inches.
    et0_factor = (
        1 / 25.4
        if units == "imperial" and daily_units.get("et0_fao_evapotranspiration", "mm") == "mm"
        else 1.0
    )
    days: list[WeatherDay] = []
    for i, d in enumerate(daily.get("time", [])):

        def col(name: str, i: int = i):
            values = daily.get(name) or []
            return values[i] if i < len(values) else None

        days.append(
            WeatherDay(
                day=date.fromisoformat(d),
                temp_max=col("temperature_2m_max") or 0.0,
                temp_min=col("temperature_2m_min") or 0.0,
                precipitation=col("precipitation_sum") or 0.0,
                precipitation_probability=col("precipitation_probability_max"),
                et0=(
                    round(col("et0_fao_evapotranspiration") * et0_factor, 3)
                    if col("et0_fao_evapotranspiration") is not None
                    else None
                ),
                weather_code=col("weather_code"),
            )
        )

    freezing = FREEZING[units]
    frost_dates = [d.day for d in days[:7] if d.temp_min <= freezing]
    rain_3 = round(sum(d.precipitation for d in days[:3]), 2)
    current = payload.get("current") or {}

    return WeatherOut(
        units=units,
        fetched_at=datetime.now(timezone.utc),
        current_temp=current.get("temperature_2m"),
        current_humidity=current.get("relative_humidity_2m"),
        days=days,
        frost_alert_dates=frost_dates,
        rain_next_3_days=rain_3,
        watering_advice=watering_advice(days, units),
    )


def watering_advice(days: list[WeatherDay], units: str) -> str:
    if not days:
        return "No forecast available."
    rain_3 = sum(d.precipitation for d in days[:3])
    unit = "in" if units == "imperial" else "mm"
    hot = 90.0 if units == "imperial" else 32.0
    if rain_3 >= SKIP_RAIN_THRESHOLD[units]:
        return f"{rain_3:.2f} {unit} of rain expected in the next 3 days: skip scheduled watering."
    if any(d.temp_max >= hot for d in days[:3]):
        return "Hot days ahead: water deeply in the early morning and check containers daily."
    return "Little rain expected: keep to your watering schedule."


def should_skip_watering(forecast: WeatherOut | None) -> bool:
    if forecast is None:
        return False
    return forecast.rain_next_3_days >= SKIP_RAIN_THRESHOLD[forecast.units]


def get_forecast(lat: float, lon: float, tz: str = "auto", units: str = "imperial") -> WeatherOut:
    settings = get_settings()
    key = (round(lat, 3), round(lon, 3), tz, units)
    cached = _cache.get(key)
    if cached and time.time() - cached[0] < settings.weather_cache_minutes * 60:
        return cached[1]
    try:
        resp = httpx.get(settings.open_meteo_url, params=_params(lat, lon, tz, units), timeout=10)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        if cached:  # serve stale data rather than nothing
            return cached[1]
        raise WeatherUnavailable(str(exc)) from exc
    result = parse_forecast(resp.json(), units)
    _cache[key] = (time.time(), result)
    return result
