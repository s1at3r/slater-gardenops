from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import WeatherOut
from app.seed import get_profile
from app.services import weather as weather_svc

router = APIRouter(prefix="/api/weather", tags=["weather"])


@router.get("", response_model=WeatherOut)
def forecast(db: Session = Depends(get_db)):
    profile = get_profile(db)
    if profile.latitude is None or profile.longitude is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Set your garden's latitude and longitude in Settings first"
        )
    try:
        return weather_svc.get_forecast(
            profile.latitude, profile.longitude, profile.timezone, profile.units
        )
    except weather_svc.WeatherUnavailable as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, f"Weather service unavailable: {exc}"
        ) from exc
