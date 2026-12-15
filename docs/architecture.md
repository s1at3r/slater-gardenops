# Architecture

```mermaid
flowchart LR
    subgraph Garden
      S1[ESP32 / Pi sensors]
    end
    S1 -- MQTT JSON --> MQ[(Mosquitto)]
    S1 -. HTTP POST .-> API
    MQ -- subscribe gardenops/sensors/+ --> API[FastAPI backend]
    API <--> DB[(PostgreSQL / SQLite)]
    API -- forecast --> OM[Open-Meteo]
    WEB[React UI via nginx] -- /api --> API
    U[You, in a browser] --> WEB
```

## Backend (`backend/app`)

| Module | Responsibility |
| --- | --- |
| `models.py` | SQLAlchemy models: profile, fields, blocks, beds, crops, plantings, care events and schedules, sensors, readings, weather history |
| `schemas.py` | Pydantic request/response shapes (the API contract) |
| `routers/` | One FastAPI router per area; thin, delegating to services |
| `services/planner.py` | Pure date math for indoor start, plant-out and harvest from frost dates |
| `services/layout.py` | Bed-feet math: plants per planting, seeds or plug cells to start |
| `services/weather.py` | Open-Meteo client (hourly + daily, always metric) with a 30-minute cache, frost detection and watering advice |
| `services/agro.py` | Pure agronomy: degree days, wet hours and disease-risk rules, spray windows, soil readiness |
| `services/field_conditions.py` | Builds the field-conditions report and stores past days in `weather_history` |
| `services/schema_sync.py` | Adds new columns to existing databases on startup (additive only) |
| `services/greenhouse.py` | Reading ingest shared by HTTP and MQTT, alert rules, staleness |
| `services/mqtt_ingest.py` | Background paho-mqtt client started in the app lifespan |
| `seed.py` | Starter crop library and the single garden profile row |

Design choices:

- **Single-tenant, self-hosted.** One garden profile per install. Auth is on the roadmap.
- **Pure functions for garden logic** (`planner`, weather parsing, alerts) so they're easy to test
  and reuse.
- **Metric storage, local display.** Sensor values are stored in °C/%, converted in the UI.
- **SQLite for development, Postgres in containers.** Same code path via SQLAlchemy.
- **Additive schema upgrades.** New tables come from `create_all`, new columns from
  `schema_sync` at startup, so upgrading keeps existing data. Renames or type changes will need
  Alembic.
- **Agronomy rules are screening tools.** Disease indicators use published criteria where they
  exist (Hutton for late blight) and clearly labelled heuristics elsewhere.

## Frontend (`frontend/src`)

React + TypeScript, no UI framework or router dependency. Each page in `pages/` fetches from the
API with the small `useApi` hook. `api.ts` mirrors the backend schemas as TypeScript types.
