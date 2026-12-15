"""Publishes fake greenhouse readings over MQTT so you can try GardenOps without hardware.

    pip install paho-mqtt
    python simulate.py --host localhost --sensors gh-bench-1 gh-bench-2 --interval 30
"""

import argparse
import json
import math
import random
import time
from datetime import datetime

import paho.mqtt.client as mqtt


def reading(t: float, offset: float) -> dict:
    # Daily temperature swing: coolest ~5am, warmest ~3pm.
    hour = datetime.now().hour + datetime.now().minute / 60
    temp = 18 + offset + 9 * math.sin((hour - 9) / 24 * 2 * math.pi) + random.uniform(-0.4, 0.4)
    humidity = max(30, min(98, 80 - (temp - 18) * 2.2 + random.uniform(-2, 2)))
    soil = 45 + 10 * math.sin(t / 3600) + random.uniform(-1, 1)
    light = max(0, 40000 * math.sin((hour - 6) / 14 * math.pi)) if 6 <= hour <= 20 else 0
    return {
        "temperature_c": round(temp, 2),
        "humidity_pct": round(humidity, 1),
        "soil_moisture_pct": round(soil, 1),
        "light_lux": round(light),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--sensors", nargs="+", default=["gh-bench-1"])
    ap.add_argument("--interval", type=float, default=30, help="seconds between readings")
    args = ap.parse_args()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="gardenops-simulator")
    while True:
        try:
            client.connect(args.host, args.port)
            break
        except OSError as exc:
            print(f"Waiting for broker at {args.host}:{args.port} ({exc})")
            time.sleep(3)
    client.loop_start()
    print(f"Publishing {args.sensors} every {args.interval}s to {args.host}:{args.port}")

    while True:
        for i, key in enumerate(args.sensors):
            payload = reading(time.time(), offset=i * 1.5)
            client.publish(f"gardenops/sensors/{key}", json.dumps(payload))
            print(key, payload)
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
