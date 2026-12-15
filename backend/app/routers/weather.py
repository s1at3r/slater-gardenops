from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import GardenProfile
from app.schemas import FieldConditionsOut, WeatherOut
from app.seed import get_profile
from app.services import weather as weather_svc
from app.services.field_conditions import build_field_conditions, record_history

router = APIRouter(prefix="/api/weather", tags=["weather"])

BACKFILL_DAYS = 92  # the most recent-past data Open-Meteo's forecast API returns


def _located_profile(db: Session) -> GardenProfile:
    profile = get_profile(db)
    if profile.latitude is None or profile.longitude is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Set your garden's latitude and longitude in Settings first"
        )
    return profile


def _raw(profile: GardenProfile, past_days: int = 14) -> weather_svc.Forecast:
    try:
        return weather_svc.get_raw_forecast(
            profile.latitude, profile.longitude, profile.timezone, past_days
        )
    except weather_svc.WeatherUnavailable as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, f"Weather service unavailable: {exc}"
        ) from exc


@router.get("", response_model=WeatherOut)
def forecast(db: Session = Depends(get_db)):
    profile = _located_profile(db)
    raw = _raw(profile)
    record_history(db, raw)
    return weather_svc.to_weather_out(raw, profile.units)


@router.get("/field", response_model=FieldConditionsOut)
def field_conditions(db: Session = Depends(get_db)):
    """Soil temperature, sowing readiness, degree days, disease risk and spray windows."""
    profile = _located_profile(db)
    raw = _raw(profile)
    record_history(db, raw)
    return build_field_conditions(db, raw, profile)


@router.post("/backfill")
def backfill(db: Session = Depends(get_db)):
    """Load the last ~3 months of daily weather so degree days since planting are complete."""
    profile = _located_profile(db)
    written = record_history(db, _raw(profile, past_days=BACKFILL_DAYS))
    return {"days_stored": written}
