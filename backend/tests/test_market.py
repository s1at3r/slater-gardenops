"""Fields, blocks, bed-feet and field-conditions endpoints."""

from datetime import date, datetime, timedelta

from sqlalchemy import create_engine, inspect, text

from app.db import Base
from app.services import weather as weather_svc
from app.services.schema_sync import sync_schema


def _crop(client, name):
    return next(c for c in client.get("/api/crops").json() if c["name"] == name)


def _field_with_beds(client, beds=4, length=100):
    field = client.post("/api/fields", json={"name": "North field", "area_acres": 0.5}).json()
    block = client.post(f"/api/fields/{field['id']}/blocks", json={"name": "A"}).json()
    created = client.post(
        f"/api/blocks/{block['id']}/beds/bulk",
        json={"count": beds, "length_ft": length, "width_ft": 2.5},
    ).json()
    return field, block, created


def test_bulk_beds_are_named_and_sorted_naturally(client):
    _, block, beds = _field_with_beds(client, beds=12)
    assert [b["name"] for b in beds][:3] == ["A-1", "A-2", "A-3"]
    listed = [b["name"] for b in client.get(f"/api/beds?block_id={block['id']}").json()]
    assert listed[8:11] == ["A-9", "A-10", "A-11"]
    assert beds[0]["field_name"] == "North field" and beds[0]["block_name"] == "A"


def test_field_bed_feet_totals_and_utilization(client):
    field, _, beds = _field_with_beds(client, beds=4, length=100)
    lettuce = _crop(client, "Lettuce")
    client.post(
        "/api/plantings",
        json={"crop_id": lettuce["id"], "bed_id": beds[0]["id"], "status": "growing"},
    )
    client.post(
        "/api/plantings",
        json={"crop_id": lettuce["id"], "bed_id": beds[1]["id"], "bed_feet": 50, "status": "sown"},
    )
    # Planned plantings don't occupy space yet.
    client.post("/api/plantings", json={"crop_id": lettuce["id"], "bed_id": beds[2]["id"]})

    [f] = client.get("/api/fields").json()
    assert f["id"] == field["id"]
    assert f["bed_count"] == 4 and f["bed_feet"] == 400
    assert f["bed_feet_in_use"] == 150


def test_planting_counts_from_bed_feet(client):
    _, _, beds = _field_with_beds(client, beds=1, length=100)
    lettuce = _crop(client, "Lettuce")  # 4 rows, 8" spacing, direct sown
    p = client.post(
        "/api/plantings", json={"crop_id": lettuce["id"], "bed_id": beds[0]["id"]}
    ).json()
    assert p["bed_feet"] == 100  # defaults to the whole bed
    assert p["plants"] == 600
    assert p["seeds_or_cells"] == 750  # at the default 80% germination


def test_field_and_block_delete_guards(client):
    field, block, _ = _field_with_beds(client, beds=1)
    assert client.delete(f"/api/fields/{field['id']}").status_code == 409
    assert client.delete(f"/api/blocks/{block['id']}").status_code == 409


def test_starter_crops_have_market_fields(client):
    lettuce = _crop(client, "Lettuce")
    assert lettuce["rows_per_bed"] == 4
    assert lettuce["min_soil_temp_c"] == 4.4
    assert lettuce["gdd_base_c"] == 4.4


def test_schema_sync_adds_missing_columns(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/old.db")
    with engine.begin() as conn:  # a 'crops' table as an older version created it
        conn.execute(text("CREATE TABLE crops (id INTEGER PRIMARY KEY, name VARCHAR(120))"))
        conn.execute(text("INSERT INTO crops (name) VALUES ('Okra')"))
    Base.metadata.create_all(engine)
    added = sync_schema(engine, Base.metadata)
    assert "crops.rows_per_bed" in added and "crops.frost_tolerant" in added
    cols = {c["name"] for c in inspect(engine).get_columns("crops")}
    assert {"min_soil_temp_c", "gdd_base_c", "germination_pct"} <= cols
    with engine.connect() as conn:  # scalar defaults are filled into existing rows
        assert conn.execute(text("SELECT frost_tolerant FROM crops")).scalar() in (0, False)
    assert sync_schema(engine, Base.metadata) == []  # idempotent


def _synthetic_forecast(today: date) -> weather_svc.Forecast:
    start = datetime(today.year, today.month, today.day) - timedelta(days=3)
    times, temp, rh, wind, soil, is_day = [], [], [], [], [], []
    for i in range(24 * 10):
        t = start + timedelta(hours=i)
        times.append(t.isoformat(timespec="minutes"))
        temp.append(16.0 if 6 <= t.hour < 20 else 12.0)
        rh.append(96.0 if t.hour < 8 else 70.0)  # 8 humid hours each night/morning
        wind.append(8.0)
        soil.append(14.0)
        is_day.append(1 if 6 <= t.hour < 20 else 0)
    days = [(start.date() + timedelta(days=i)).isoformat() for i in range(10)]
    payload = {
        "current": {"time": f"{today.isoformat()}T10:00", "temperature_2m": 15.0},
        "hourly": {
            "time": times, "temperature_2m": temp, "relative_humidity_2m": rh,
            "precipitation": [0.0] * len(times), "wind_speed_10m": wind,
            "wind_gusts_10m": wind, "soil_temperature_6cm": soil, "is_day": is_day,
        },
        "daily": {
            "time": days, "temperature_2m_max": [20.0] * 10, "temperature_2m_min": [12.0] * 10,
            "precipitation_sum": [0.0] * 10,
        },
    }
    return weather_svc.parse_forecast(payload)


def test_field_conditions(client, monkeypatch):
    today = date.today()
    fake = _synthetic_forecast(today)
    monkeypatch.setattr(weather_svc, "get_raw_forecast", lambda *a, **k: fake)
    client.put("/api/profile", json={"latitude": 36.1, "longitude": -86.8, "units": "imperial"})
    beans = _crop(client, "Bush Beans")  # base 10°C
    client.post(
        "/api/plantings",
        json={"crop_id": beans["id"], "plant_out_date": (today - timedelta(days=2)).isoformat(),
              "status": "sown"},
    )

    r = client.get("/api/weather/field")
    assert r.status_code == 200, r.text
    fc = r.json()
    assert fc["temp_unit"] == "°F"
    assert fc["soil_temp_now"] == 57.2  # 14°C
    ready = {s["crop"]: s["status"] for s in fc["sow_readiness"]}
    assert ready["Lettuce"] == "ready"  # needs 40°F
    assert ready["Bush Beans"] == "too_cold"  # needs 60°F
    # 3 days in the ground at (20+12)/2 - 10 = 6 °C-days each = 32.4 °F-days in total.
    [prog] = fc["plantings"]
    assert prog["gdd"] == 32.4 and prog["history_complete"] is True
    # Warm (min 12°C) with 8 humid hours every day: a Hutton period from day 2.
    levels = [
        r["level"] for d in fc["disease"] for r in d["risks"] if r["disease"] == "Late blight"
    ]
    assert "high" in levels
    assert fc["spray_windows"] and fc["spray_windows"][0]["hours"] >= 2
    assert fc["history_days"] == 3  # past days stored

    dash = client.get("/api/dashboard").json()
    assert dash["field"]["soil_temp_now"] == 57.2
    assert "Lettuce" in dash["field"]["sow_ready"]
