import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.config import get_settings
from app.db import Base, SessionLocal, engine
from app.routers import (
    beds,
    care,
    crops,
    dashboard,
    fields,
    greenhouse,
    harvests,
    plantings,
    profile,
    seeds,
    weather,
)
from app.seed import seed_starter_data
from app.services.mqtt_ingest import MqttIngest
from app.services.schema_sync import sync_schema

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    # Create new tables, then add any new columns to tables from older versions.
    Base.metadata.create_all(engine)
    sync_schema(engine, Base.metadata)
    with SessionLocal() as db:
        if settings.seed_crops:
            seed_starter_data(db)
    mqtt = MqttIngest(settings)
    mqtt.start()
    yield
    mqtt.stop()


app = FastAPI(
    title="Slater GardenOps",
    version=__version__,
    description="Self-hosted garden management: beds, crop planning, care logs, weather "
    "and greenhouse sensors.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

ROUTERS = (
    profile, fields, beds, crops, plantings, seeds, harvests, care, weather, greenhouse, dashboard,
)
for r in ROUTERS:
    app.include_router(r.router)


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok", "version": __version__}
