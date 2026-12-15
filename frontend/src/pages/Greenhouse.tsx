import { useState, type FormEvent } from "react";
import { api, type Profile, type Reading, type SensorStatus } from "../api";
import { LineChart } from "../components/LineChart";
import { cToDisplay, fmtDate, useApi } from "../hooks";

export function Greenhouse({ profile }: { profile: Profile | null }) {
  const sensors = useApi<SensorStatus[]>("/api/greenhouse/sensors");
  const [selected, setSelected] = useState<number | null>(null);
  const [hours, setHours] = useState(24);
  const units = profile?.units ?? "imperial";
  const current = selected ?? sensors.data?.[0]?.sensor.id ?? null;
  const history = useApi<Reading[]>(current ? `/api/greenhouse/sensors/${current}/readings?hours=${hours}` : null);

  const toUnit = (c: number) => (units === "imperial" ? (c * 9) / 5 + 32 : c);
  const pts = (pick: (r: Reading) => number | null, conv: (v: number) => number = (v) => v) =>
    (history.data ?? [])
      .filter((r) => pick(r) !== null)
      .map((r) => ({ x: new Date(r.recorded_at).getTime(), y: conv(pick(r) as number) }));

  return (
    <div className="stack">
      <section className="grid">
        {sensors.data?.map((s) => (
          <button
            key={s.sensor.id}
            className={`card sensor selectable ${s.alerts.length ? "alert" : ""} ${current === s.sensor.id ? "selected" : ""}`}
            onClick={() => setSelected(s.sensor.id)}
          >
            <div className="sensor-name">{s.sensor.name}</div>
            <div className="muted small">{s.sensor.location ?? s.sensor.key}</div>
            <div className="big">{cToDisplay(s.latest?.temperature_c, units)}</div>
            <div className="muted">
              {s.latest?.humidity_pct != null && `${s.latest.humidity_pct.toFixed(0)}% RH`}
              {s.latest?.soil_moisture_pct != null && ` · soil ${s.latest.soil_moisture_pct.toFixed(0)}%`}
            </div>
            {s.alerts.map((a) => <div key={a} className="warn small">{a}</div>)}
            <div className="muted small">
              {s.stale ? "⚠️ No data in 30+ min" : `Updated ${fmtDate(s.latest?.recorded_at)}`}
            </div>
          </button>
        ))}
      </section>

      {current && (
        <section className="card">
          <div className="row">
            <h2 className="grow">History</h2>
            <select value={hours} onChange={(e) => setHours(Number(e.target.value))}>
              <option value={6}>6 hours</option>
              <option value={24}>24 hours</option>
              <option value={168}>7 days</option>
              <option value={720}>30 days</option>
            </select>
          </div>
          <LineChart
            yLabel="Temperature"
            series={[{ label: `Temperature (${units === "imperial" ? "°F" : "°C"})`, color: "#c2410c", points: pts((r) => r.temperature_c, toUnit) }]}
          />
          <LineChart
            yLabel="Moisture"
            series={[
              { label: "Humidity %", color: "#2563eb", points: pts((r) => r.humidity_pct) },
              { label: "Soil moisture %", color: "#65a30d", points: pts((r) => r.soil_moisture_pct) },
            ]}
          />
        </section>
      )}

      <AddSensor onSaved={() => void sensors.reload()} />

      <section className="card">
        <h2>Connecting a device</h2>
        <p>
          Publish JSON readings over MQTT to <code>gardenops/sensors/&lt;sensor-key&gt;</code>, or
          POST them to <code>/api/greenhouse/readings</code>. New keys show up automatically.
        </p>
        <pre>{`mosquitto_pub -h <your-server> -t gardenops/sensors/gh-bench-1 \\
  -m '{"temperature_c": 22.5, "humidity_pct": 64, "soil_moisture_pct": 41}'`}</pre>
        <p className="muted small">
          An ESP32 + SHT31 or BME280 sketch and a Raspberry Pi script are in the repo's{" "}
          <code>docs/sensors.md</code>.
        </p>
      </section>
    </div>
  );
}

function AddSensor({ onSaved }: { onSaved: () => void }) {
  const [key, setKey] = useState("");
  const [name, setName] = useState("");
  const [location, setLocation] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      await api.post("/api/greenhouse/sensors", { key, name, location: location || null });
      setKey(""); setName(""); setLocation(""); setError(null);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <section className="card">
      <h2>Add a sensor</h2>
      <form onSubmit={submit} className="form">
        <label>Key (used in the MQTT topic)<input required pattern="[A-Za-z0-9_\-.]+" value={key} onChange={(e) => setKey(e.target.value)} placeholder="gh-bench-1" /></label>
        <label>Name<input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Greenhouse bench" /></label>
        <label>Location<input value={location} onChange={(e) => setLocation(e.target.value)} /></label>
        <div className="actions"><button type="submit" className="primary">Add sensor</button></div>
      </form>
      {error && <p className="error">{error}</p>}
    </section>
  );
}
