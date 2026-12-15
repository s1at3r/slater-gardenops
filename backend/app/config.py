from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables prefixed with GARDENOPS_."""

    model_config = SettingsConfigDict(env_prefix="GARDENOPS_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./gardenops.db"
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:8080"]

    # MQTT ingest for greenhouse sensors. Leave mqtt_host empty to disable.
    mqtt_host: str = ""
    mqtt_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_topic: str = "gardenops/sensors/+"

    # Weather
    weather_cache_minutes: int = 30
    open_meteo_url: str = "https://api.open-meteo.com/v1/forecast"

    seed_crops: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
