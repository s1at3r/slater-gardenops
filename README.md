# 🌱 Slater GardenOps

**Self-hosted garden management for home growers and homesteads.** Plan your crops around your
frost dates, keep a log of watering and feeding, see the weather that matters to your garden, and
watch your greenhouse sensors, all from one app that runs on your own hardware.

GardenOps started on a family homestead and is shared under the MIT license so anyone can run it,
adapt it, and help improve it.

## Features

| Area | What it does |
| --- | --- |
| **Beds** | Track raised beds, in-ground plots, containers and greenhouse benches with size, irrigation and soil notes. |
| **Crop planner** | A crop library with seed-packet timings. Pick a crop and GardenOps works out when to start seeds indoors, plant out and expect a harvest from *your* last-frost date. Supports succession planting and shows the season as a timeline. |
| **Water & feed** | Log watering, fertilizing (with N-P-K), amendments, pest control, pruning and harvests. Set recurring schedules ("water bed 2 every 3 days") and see what's due or overdue. |
| **Weather** | 10-day forecast from [Open-Meteo](https://open-meteo.com/) (free, no API key), frost alerts, and watering advice. Watering tasks are flagged as skippable when rain is coming. |
| **Greenhouse** | Temperature, humidity, soil moisture and light from ESP32, Raspberry Pi or any MQTT/HTTP device, with history charts and alerts for cold, heat and humidity. |
| **Dashboard** | Today's tasks, what to sow or harvest in the next three weeks, and greenhouse status at a glance. |

## Quick start

You need Docker with Compose. On a Mac, [Rancher Desktop](https://rancherdesktop.io/) works well
(choose the **dockerd (moby)** container engine in its preferences).

```bash
git clone https://github.com/s1at3r/slater-gardenops.git
cd slater-gardenops
docker compose up --build
```

Open **http://localhost:8080**, go to **Settings**, and enter your location and frost dates.

Want to see the greenhouse page working without hardware? Start the sensor simulator too:

```bash
docker compose --profile demo up --build
```

The API and its interactive docs are at http://localhost:8000/docs.

### Run on Kubernetes (Rancher Desktop, k3s, or any cluster)

See [docs/kubernetes.md](docs/kubernetes.md). In short:

```bash
docker build -t slater-gardenops-api:dev backend
docker build -t slater-gardenops-web:dev frontend
kubectl apply -k deploy/k8s
# open http://gardenops.localhost
```

## Connecting sensors

Devices publish JSON to the MQTT topic `gardenops/sensors/<sensor-key>`:

```json
{"temperature_c": 22.5, "humidity_pct": 64, "soil_moisture_pct": 41, "light_lux": 18000}
```

Every field is optional. A new sensor key appears in the app automatically. Devices that can't
speak MQTT can `POST` the same JSON (plus `"sensor_key"`) to `/api/greenhouse/readings`.

[docs/sensors.md](docs/sensors.md) has a wiring guide and code for an ESP32 with a BME280 and
for a Raspberry Pi.

## Development

```bash
# Backend (Python 3.11+)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload        # http://localhost:8000
pytest

# Frontend (Node 20+), in another terminal
cd frontend
npm install
npm run dev                          # http://localhost:5173, proxies /api to :8000
```

With no configuration the backend uses a local SQLite file, so you don't need Postgres for
development. Settings are environment variables prefixed with `GARDENOPS_`; see
[`backend/app/config.py`](backend/app/config.py).

### Project layout

```
backend/          FastAPI app, SQLAlchemy models, services (planner, weather, MQTT), tests
frontend/         React + TypeScript UI built with Vite, served by nginx in production
deploy/k8s/       Kustomize manifests for Kubernetes
deploy/mosquitto/ MQTT broker config
tools/            Sensor simulator
docs/             Guides for sensors, Kubernetes and the architecture
```

## Roadmap

Ideas we'd love help with. Open an issue to discuss before starting on a big one.

- [ ] Database migrations with Alembic
- [ ] User accounts and authentication (currently designed for a trusted home network)
- [ ] Crop rotation suggestions by plant family across seasons
- [ ] Visual bed layout / square-foot planner
- [ ] Harvest yield reports and season-over-season comparisons
- [ ] Notifications (email, ntfy, Home Assistant) for frost, overdue tasks and greenhouse alerts
- [ ] Irrigation control: open a valve or relay when a watering task is due
- [ ] Seed inventory with germination tracking
- [ ] Mobile-friendly quick-log PWA
- [ ] Helm chart and published container images

## Contributing

Contributions of every size are welcome: bug reports, crop timing data for your region,
documentation, sensor recipes and code. Start with [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

GardenOps has no login yet and is meant for a trusted home network. Don't expose it to the
internet without putting authentication in front of it. To report a vulnerability, see
[SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). Weather data from [Open-Meteo](https://open-meteo.com/) under CC BY 4.0.
