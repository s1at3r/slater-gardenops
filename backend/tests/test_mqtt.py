from app.services.mqtt_ingest import handle_message


def test_mqtt_message_is_stored(client):
    payload = b'{"temperature_c": 21.5, "humidity_pct": 55}'
    assert handle_message("gardenops/sensors/bench-2", payload)
    sensors = client.get("/api/greenhouse/sensors").json()
    assert sensors[0]["sensor"]["key"] == "bench-2"
    assert sensors[0]["latest"]["temperature_c"] == 21.5


def test_bad_mqtt_messages_are_ignored(client):
    assert not handle_message("gardenops/sensors/x", b"not json")
    assert not handle_message("gardenops/sensors/x", b"[1,2]")
    assert not handle_message("gardenops/sensors/x", b'{"humidity_pct": 250}')
