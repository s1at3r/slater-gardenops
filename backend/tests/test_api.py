from datetime import date, datetime, timedelta, timezone

from app.schemas import WeatherOut
from app.services import weather as weather_svc


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_starter_crops_seeded(client):
    names = {c["name"] for c in client.get("/api/crops").json()}
    assert {"Tomato", "Lettuce", "Garlic"} <= names


def test_bed_crud(client):
    r = client.post("/api/beds", json={"name": "Bed 1", "length_ft": 8, "width_ft": 4})
    assert r.status_code == 201
    bed = r.json()
    assert bed["area_sqft"] == 32
    r = client.put(f"/api/beds/{bed['id']}", json={"name": "North bed", "kind": "in_ground"})
    assert r.json()["name"] == "North bed"
    assert client.delete(f"/api/beds/{bed['id']}").status_code == 204
    assert client.get(f"/api/beds/{bed['id']}").status_code == 404


def test_planting_auto_schedules_from_frost(client, crop_id):
    client.put("/api/profile", json={"name": "Home", "last_spring_frost": "2027-04-20"})
    r = client.post("/api/plantings", json={"crop_id": crop_id, "season": 2027, "quantity": 6})
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["plant_out_date"] == "2027-05-04"
    assert p["start_indoors_date"] == "2027-03-02"
    assert p["expected_harvest_date"] == "2027-07-18"
    assert p["crop"]["name"] == "Tomato"


def test_bed_with_plantings_cannot_be_deleted(client, crop_id):
    bed = client.post("/api/beds", json={"name": "B"}).json()
    client.post("/api/plantings", json={"crop_id": crop_id, "bed_id": bed["id"], "season": 2027})
    assert client.delete(f"/api/beds/{bed['id']}").status_code == 409


def test_succession(client):
    lettuce = next(c for c in client.get("/api/crops").json() if c["name"] == "Lettuce")
    r = client.post(
        "/api/plantings/succession",
        json={
            "crop_id": lettuce["id"],
            "first_plant_out": "2027-04-01",
            "count": 4,
            "interval_days": 14,
        },
    )
    assert r.status_code == 201
    dates = [p["plant_out_date"] for p in r.json()]
    assert dates == ["2027-04-01", "2027-04-15", "2027-04-29", "2027-05-13"]


def test_care_schedule_becomes_due(client):
    bed = client.post("/api/beds", json={"name": "Herbs"}).json()
    client.post("/api/care/schedules", json={"kind": "water", "bed_id": bed["id"], "every_days": 3})

    tasks = client.get("/api/care/tasks?due_only=true").json()
    assert len(tasks) == 1 and tasks[0]["target"] == "Herbs"  # never done -> due today

    client.post("/api/care/events", json={"kind": "water", "bed_id": bed["id"], "amount": 2})
    assert client.get("/api/care/tasks?due_only=true").json() == []

    old = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
    client.post("/api/care/schedules", json={"kind": "fertilize", "every_days": 2})
    client.post("/api/care/events", json={"kind": "fertilize", "occurred_at": old, "npk": "5-1-1"})
    due = client.get("/api/care/tasks?due_only=true").json()
    assert [t["schedule"]["kind"] for t in due] == ["fertilize"]
    assert due[0]["overdue_days"] == 3


def test_bad_npk_rejected(client):
    r = client.post("/api/care/events", json={"kind": "fertilize", "npk": "lots"})
    assert r.status_code == 422


def test_greenhouse_reading_auto_registers_and_alerts(client):
    r = client.post("/api/greenhouse/readings", json={"sensor_key": "gh-1", "temperature_c": 2.0})
    assert r.status_code == 201
    status = client.get("/api/greenhouse/sensors").json()
    assert status[0]["sensor"]["key"] == "gh-1"
    assert status[0]["stale"] is False
    assert any("Too cold" in a for a in status[0]["alerts"])


def test_weather_requires_location(client):
    assert client.get("/api/weather").status_code == 409


def test_weather_parsing_converts_units_and_skips_watering():
    payload = {
        "current": {"time": "2027-04-01T09:00", "temperature_2m": 5.0, "relative_humidity_2m": 80},
        "daily": {
            "time": [(date(2027, 3, 31) + timedelta(days=i)).isoformat() for i in range(5)],
            "temperature_2m_max": [12, 13, 15, 16, 21],
            "temperature_2m_min": [1, -1, 3, 4, 7],
            "precipitation_sum": [0, 7.6, 10.2, 0, 0],
        },
    }
    f = weather_svc.parse_forecast(payload)
    assert f.today == date(2027, 4, 1)
    assert [d.day for d in f.past_days()] == [date(2027, 3, 31)]
    w = weather_svc.to_weather_out(f, "imperial")
    assert w.current_temp == 41.0
    assert w.days[0].day == date(2027, 4, 1)  # past day excluded from the forecast table
    assert w.frost_alert_dates == [date(2027, 4, 1)]
    assert w.rain_next_3_days == 0.7  # 17.8 mm
    assert weather_svc.should_skip_watering(w)
    assert "skip" in w.watering_advice
    assert weather_svc.to_weather_out(f, "metric").rain_next_3_days == 17.8


def test_tasks_flag_rain_skip(client, monkeypatch):
    rainy = WeatherOut(
        units="imperial",
        fetched_at=datetime.now(timezone.utc),
        current_temp=None,
        current_humidity=None,
        days=[],
        frost_alert_dates=[],
        rain_next_3_days=1.0,
        watering_advice="",
    )
    monkeypatch.setattr(weather_svc, "get_forecast", lambda *a, **k: rainy)
    client.put("/api/profile", json={"latitude": 36.1, "longitude": -86.8})
    client.post("/api/care/schedules", json={"kind": "water", "every_days": 2})
    tasks = client.get("/api/care/tasks").json()
    assert tasks[0]["skipped_for_rain"] is True


def test_dashboard(client, crop_id):
    client.put("/api/profile", json={"name": "Slater Homestead"})
    today = date.today()
    client.post(
        "/api/plantings",
        json={"crop_id": crop_id, "plant_out_date": (today + timedelta(days=5)).isoformat()},
    )
    d = client.get("/api/dashboard").json()
    assert d["garden_name"] == "Slater Homestead"
    assert d["active_plantings"] == 1
    assert any(u["action"] == "Plant out / sow" for u in d["upcoming"])
