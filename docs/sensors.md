# Connecting greenhouse sensors

GardenOps accepts readings two ways:

| Method | Endpoint | Best for |
| --- | --- | --- |
| MQTT | topic `gardenops/sensors/<sensor-key>` on the bundled Mosquitto broker (port 1883) | ESP32, ESPHome, Home Assistant, Node-RED |
| HTTP | `POST /api/greenhouse/readings` | Scripts, Raspberry Pi, anything with `curl` |

## Payload

All fields are optional; send what your sensor measures. Values are **metric**.

```json
{
  "temperature_c": 22.5,
  "humidity_pct": 64,
  "soil_moisture_pct": 41,
  "light_lux": 18000,
  "recorded_at": "2027-04-02T14:30:00Z"
}
```

Over HTTP, also include `"sensor_key": "gh-bench-1"`. `recorded_at` defaults to the time the
server receives the reading. A sensor key the app hasn't seen before is registered automatically;
give it a friendly name and location on the Greenhouse page.

Try it without hardware:

```bash
mosquitto_pub -h localhost -t gardenops/sensors/test-1 -m '{"temperature_c": 21, "humidity_pct": 60}'
curl -X POST localhost:8000/api/greenhouse/readings \
  -H 'Content-Type: application/json' \
  -d '{"sensor_key": "test-2", "temperature_c": 19.5}'
```

Or run the simulator: `docker compose --profile demo up`.

---

## ESP32 + BME280 (temperature, humidity) + capacitive soil probe

**Parts:** ESP32 dev board, BME280 breakout (I²C), capacitive soil moisture sensor v1.2, USB
power supply.

**Wiring:** BME280 `VIN→3V3`, `GND→GND`, `SDA→GPIO21`, `SCL→GPIO22`. Soil probe `VCC→3V3`,
`GND→GND`, `AOUT→GPIO34`.

**Arduino libraries:** *PubSubClient* (Nick O'Leary), *Adafruit BME280*, *ArduinoJson*.

```cpp
#include <WiFi.h>
#include <PubSubClient.h>
#include <Adafruit_BME280.h>
#include <ArduinoJson.h>

const char* WIFI_SSID = "your-wifi";
const char* WIFI_PASS = "your-password";
const char* MQTT_HOST = "192.168.1.50";   // the machine running GardenOps
const char* SENSOR_KEY = "gh-bench-1";
const int SOIL_PIN = 34;
// Calibrate: read the raw value in dry air and in a glass of water.
const int SOIL_DRY = 3000, SOIL_WET = 1300;
const unsigned long INTERVAL_MS = 60UL * 1000;

WiFiClient net;
PubSubClient mqtt(net);
Adafruit_BME280 bme;

void connect() {
  while (WiFi.status() != WL_CONNECTED) { delay(500); }
  while (!mqtt.connected()) {
    if (!mqtt.connect(SENSOR_KEY)) delay(2000);
  }
}

void setup() {
  Serial.begin(115200);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  mqtt.setServer(MQTT_HOST, 1883);
  if (!bme.begin(0x76)) Serial.println("BME280 not found, check wiring / address 0x77");
}

void loop() {
  connect();
  mqtt.loop();

  int raw = analogRead(SOIL_PIN);
  float soil = constrain(map(raw, SOIL_DRY, SOIL_WET, 0, 100), 0, 100);

  JsonDocument doc;
  doc["temperature_c"] = bme.readTemperature();
  doc["humidity_pct"] = bme.readHumidity();
  doc["soil_moisture_pct"] = soil;
  char payload[160];
  serializeJson(doc, payload);

  String topic = String("gardenops/sensors/") + SENSOR_KEY;
  mqtt.publish(topic.c_str(), payload);
  Serial.println(payload);
  delay(INTERVAL_MS);
}
```

### ESPHome alternative

If you already use ESPHome / Home Assistant, publish with ESPHome's `mqtt:` component and an
`on_value` automation that sends the JSON above to `gardenops/sensors/<key>`.

---

## Raspberry Pi + BME280

```bash
pip install requests RPi.bme280 smbus2
```

```python
import time, requests, smbus2, bme280

API = "http://192.168.1.50:8000/api/greenhouse/readings"
bus = smbus2.SMBus(1)
cal = bme280.load_calibration_params(bus, 0x76)

while True:
    d = bme280.sample(bus, 0x76, cal)
    try:
        requests.post(API, json={
            "sensor_key": "pi-greenhouse",
            "temperature_c": round(d.temperature, 2),
            "humidity_pct": round(d.humidity, 1),
        }, timeout=5)
    except requests.RequestException as e:
        print("send failed:", e)
    time.sleep(60)
```

Run it at boot with a systemd service or `@reboot` cron entry.

## Securing the broker

The bundled Mosquitto config allows anonymous clients, which is fine on a home LAN. To require a
password, create one with `mosquitto_passwd`, mount it, set `allow_anonymous false` in
`deploy/mosquitto/mosquitto.conf`, and set `GARDENOPS_MQTT_USERNAME` / `GARDENOPS_MQTT_PASSWORD`
for the API.
