# 🌱 Slater GardenOps

**Self-hosted garden and market-farm management.** Plan crops around your frost dates and bed-feet,
keep a log of watering and feeding, see the field conditions that drive your decisions (soil
temperature, degree days, disease risk, spray windows), and watch your greenhouse sensors, all
from one app that runs on your own hardware. It scales from a few backyard beds to a market
garden with fields of 100-foot beds.

GardenOps started on a family homestead and is shared under the MIT license so anyone can run it,
adapt it, and help improve it.

## Features

| Area | What it does |
| --- | --- |
| **Fields & beds** | Organize growing space as field → block → bed, measured in bed-feet. Lay out a run of identical beds in one step (e.g. 12 beds of 100 ft × 30 in) and see how much space is in use. Raised beds, containers and greenhouse benches work too. |
| **Crop planner** | A crop library with seed-packet timings, rows per bed and spacing. Pick a crop and GardenOps works out when to start seeds indoors, plant out and expect a harvest from *your* last-frost date, plus how many plants fit in the bed-feet and how many seeds or plug cells to start. Supports succession planting and shows the season as a timeline. |
| **Seed inventory** | Seed lots managed like IT assets: auto-assigned tags (`SEED-00042`), storage location, vendor and lot number, packed-for year and viability, and a lifecycle state (active, expiring, expired, depleted, retired). Stock changes only through an append-only ledger (receive, sow, adjust, dispose, physical count, germination test), so every change is audited. Compares stock to what this season's planned plantings need, issues seed to a planting oldest-lot-first, and prints asset labels. See [docs/seed-inventory.md](docs/seed-inventory.md). |
| **Harvests** | Log harvests by planting or crop with grade, destination (market, CSA, wholesale…) and price. Season reports show yield and **revenue per bed-foot** by crop, cull rates, and revenue by destination. |
| **Water & feed** | Log watering, fertilizing (with N-P-K), amendments, pest control, pruning and harvests. Set recurring schedules ("water bed 2 every 3 days") and see what's due or overdue. |
| **Weather & field conditions** | From [Open-Meteo](https://open-meteo.com/) (free, no API key): a 10-day forecast, frost alerts and watering advice, plus **soil temperature** with a ready-to-sow list per crop, **growing degree days** for the season and since each planting, **disease risk** (late blight by the Hutton criteria, downy mildew and leaf-spot screening from wet hours), and **spray windows** (daylight, calm but not dead-calm wind, no rain for 4 hours). |
| **Greenhouse** | Temperature, humidity, soil moisture and light from ESP32, Raspberry Pi or any MQTT/HTTP device, with history charts and alerts for cold, heat and humidity. |
| **Dashboard** | Today's field conditions, tasks, what to sow or harvest in the next three weeks, and greenhouse status at a glance. |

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

- [ ] Plan backward from sales: weekly harvest targets → succession schedule and seed order
- [x] Harvest logs with grade and destination; revenue per bed-foot by crop
- [x] Seed inventory with asset tags, ledger, counts and germination tests
- [ ] CSA share counts and wholesale / restaurant orders
- [ ] Seed cost and labor cost per bed-foot (true profit per crop)
- [ ] QR codes on asset labels and a phone scanning view
- [ ] Food-safety (GAP) and organic-certification input records; labor hours
- [ ] Pluggable weather providers (NWS alerts, MyRadar, on-farm weather stations)
- [ ] Database migrations with Alembic (new columns are already added automatically on startup)
- [ ] User accounts and authentication (currently designed for a trusted home network)
- [ ] Crop rotation suggestions by plant family across seasons
- [ ] Visual bed layout / square-foot planner
- [ ] Season-over-season comparisons of yield and degree days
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
