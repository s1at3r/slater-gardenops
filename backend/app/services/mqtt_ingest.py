"""Background MQTT listener for greenhouse sensors.

Devices publish JSON to ``gardenops/sensors/<sensor_key>``, for example::

    {"temperature_c": 22.4, "humidity_pct": 61, "soil_moisture_pct": 38}

Any ESP32, Raspberry Pi or Home Assistant automation that can publish MQTT will work.
"""

import json
import logging

from pydantic import ValidationError

from app.config import Settings
from app.db import SessionLocal
from app.schemas import ReadingIn
from app.services.greenhouse import ingest_reading

log = logging.getLogger(__name__)


def handle_message(topic: str, payload: bytes) -> bool:
    """Store one MQTT message. Returns True if it was stored."""
    sensor_key = topic.rstrip("/").rsplit("/", 1)[-1]
    try:
        data = json.loads(payload.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("payload must be a JSON object")
        reading = ReadingIn(sensor_key=data.pop("sensor_key", sensor_key), **data)
    except (ValueError, ValidationError) as exc:
        log.warning("Ignoring bad sensor message on %s: %s", topic, exc)
        return False

    with SessionLocal() as db:
        ingest_reading(db, reading)
    return True


class MqttIngest:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = None

    def start(self) -> None:
        if not self.settings.mqtt_host:
            log.info("MQTT disabled (GARDENOPS_MQTT_HOST not set)")
            return
        import paho.mqtt.client as mqtt  # imported lazily so tests don't need a broker

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="gardenops-api")
        if self.settings.mqtt_username:
            client.username_pw_set(self.settings.mqtt_username, self.settings.mqtt_password)

        def on_connect(c, _userdata, _flags, reason_code, _props):
            topic = self.settings.mqtt_topic
            log.info("MQTT connected (%s); subscribing to %s", reason_code, topic)
            c.subscribe(self.settings.mqtt_topic)

        def on_message(_c, _userdata, msg):
            try:
                handle_message(msg.topic, msg.payload)
            except Exception:  # never let one bad message kill the loop
                log.exception("Failed to store MQTT message")

        client.on_connect = on_connect
        client.on_message = on_message
        client.reconnect_delay_set(min_delay=1, max_delay=60)
        client.connect_async(self.settings.mqtt_host, self.settings.mqtt_port)
        client.loop_start()
        self.client = client

    def stop(self) -> None:
        if self.client is not None:
            self.client.loop_stop()
            self.client.disconnect()
