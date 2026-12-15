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
| `models.py` | SQLAlchemy models: profile, beds, crops, plantings, care events and schedules, sensors, readings |
| `schemas.py` | Pydantic request/response shapes (the API contract) |
| `routers/` | One FastAPI router per area; thin, delegating to services |
| `services/planner.py` | Pure date math for indoor start, plant-out and harvest from frost dates |
| `services/weather.py` | Open-Meteo client with a 30-minute cache, frost detection and watering advice |
| `services/greenhouse.py` | Reading ingest shared by HTTP and MQTT, alert rules, staleness |
| `services/mqtt_ingest.py` | Background paho-mqtt client started in the app lifespan |
| `seed.py` | Starter crop library and the single garden profile row |

Design choices:

- **Single-tenant, self-hosted.** One garden profile per install. Auth is on the roadmap.
- **Pure functions for garden logic** (`planner`, weather parsing, alerts) so they're easy to test
  and reuse.
- **Metric storage, local display.** Sensor values are stored in °C/%, converted in the UI.
- **SQLite for development, Postgres in containers.** Same code path via SQLAlchemy.

## Frontend (`frontend/src`)

React + TypeScript, no UI framework or router dependency. Each page in `pages/` fetches from the
API with the small `useApi` hook. `api.ts` mirrors the backend schemas as TypeScript types.
