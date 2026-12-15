import { useState } from "react";
import { api, type FieldConditions, type Weather as WeatherData } from "../api";
import { fmtShort, label, useApi } from "../hooks";

// WMO weather codes used by Open-Meteo, grouped into a few plain-language buckets.
function describe(code: number | null): string {
  if (code === null) return "";
  if (code === 0) return "☀️ Clear";
  if (code <= 3) return "⛅ Partly cloudy";
  if (code <= 48) return "🌫️ Fog";
  if (code <= 67) return "🌧️ Rain";
  if (code <= 77) return "🌨️ Snow";
  if (code <= 82) return "🌦️ Showers";
  if (code <= 86) return "🌨️ Snow showers";
  return "⛈️ Thunderstorms";
}

export function Weather() {
  const [tab, setTab] = useState<"field" | "forecast">("field");
  return (
    <div className="stack">
      <div className="tabs">
        <button className={tab === "field" ? "active" : ""} onClick={() => setTab("field")}>
          Field conditions
        </button>
        <button className={tab === "forecast" ? "active" : ""} onClick={() => setTab("forecast")}>
          10-day forecast
        </button>
      </div>
      {tab === "field" ? <Field /> : <Forecast />}
    </div>
  );
}

function SetupNeeded({ error }: { error: string }) {
  return (
    <div className="banner">
      {error}. <a href="#settings">Open Settings</a>
    </div>
  );
}

// ---------- Field conditions ----------
function Field() {
  const { data, error, loading, reload } = useApi<FieldConditions>("/api/weather/field");
  const [backfilling, setBackfilling] = useState(false);
  if (loading && !data) return <p className="muted">Loading field conditions…</p>;
  if (error) return <SetupNeeded error={error} />;
  if (!data) return null;

  const t = data.temp_unit;
  const today = data.soil.find((s) => !s.observed);
  const riskDays = data.disease.filter((d) => d.risks.some((r) => r.level !== "watch"));
  const time = (iso: string) =>
    new Date(iso).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });

  async function backfill() {
    setBackfilling(true);
    try {
      await api.post("/api/weather/backfill", {});
      await reload();
    } finally {
      setBackfilling(false);
    }
  }

  return (
    <>
      <div className="stats">
        <div className="stat">
          <div className="big">{data.soil_temp_now != null ? `${data.soil_temp_now.toFixed(0)}${t}` : "—"}</div>
          <div className="muted">Soil now (2½ in)</div>
        </div>
        <div className="stat">
          <div className="big">{data.gdd_season_total.toLocaleString()}</div>
          <div className="muted">
            Degree days since {fmtShort(data.gdd_season_start)} (base {data.gdd_base}{t})
          </div>
        </div>
        <div className="stat">
          <div className="big">{data.spray_windows.length}</div>
          <div className="muted">Spray windows, next 3 days</div>
        </div>
        <div className="stat">
          <div className={`big ${riskDays.length ? "warn" : ""}`}>{riskDays.length}</div>
          <div className="muted">Days with disease risk</div>
        </div>
      </div>

      <section className="card">
        <h2>Soil temperature</h2>
        <div className="soil-strip">
          {data.soil.map((s) => (
            <div key={s.day} className={`soil-day ${s.observed ? "past" : ""} ${s === today ? "today" : ""}`}>
              <span className="small muted">{fmtShort(s.day).split(",")[0]}</span>
              <strong>{s.temp != null ? `${s.temp.toFixed(0)}°` : "—"}</strong>
            </div>
          ))}
        </div>
        <h3>Ready to sow or plant out?</h3>
        <div className="sow-grid">
          {data.sow_readiness.map((r) => (
            <span key={r.crop_id} className={`sow ${r.status}`} title={`Needs ${r.min_soil_temp.toFixed(0)}${t} soil`}>
              {r.crop} <span className="small">{label(r.status)} · {r.min_soil_temp.toFixed(0)}{t}</span>
            </span>
          ))}
        </div>
        <p className="muted small">
          “Ready” means the last 3 days and the next 3 are all at or above the crop’s minimum soil
          temperature. Set each crop’s minimum in Settings → Crop library.
        </p>
      </section>

      <section className="card">
        <h2>Spray windows</h2>
        {data.spray_windows.length === 0 ? (
          <p className="muted">No good windows in the next 3 days.</p>
        ) : (
          <ul className="list">
            {data.spray_windows.map((w) => (
              <li key={w.start}>
                <span className="pill water">{fmtShort(w.start)}</span>
                <span className="grow">
                  {time(w.start)} to {time(w.end)} · {w.hours} h
                </span>
                <span className="muted small">wind up to {w.max_wind ?? "—"} {data.wind_unit}</span>
              </li>
            ))}
          </ul>
        )}
        <p className="muted small">
          Daylight, wind 2 to 10 mph, gusts under 15 mph, 40 to 85°F, and no rain for 4 hours after.
          Always follow the product label.
        </p>
      </section>

      <section className="card">
        <h2>Disease risk</h2>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Day</th><th>Wet hours</th><th>Risk</th></tr></thead>
            <tbody>
              {data.disease.map((d) => (
                <tr key={d.day}>
                  <td className="nowrap">{fmtShort(d.day)}</td>
                  <td>{d.wet_hours}</td>
                  <td>
                    {d.risks.length === 0 && <span className="muted">Low</span>}
                    {d.risks.map((r) => (
                      <div key={r.disease}>
                        <span className={`risk ${r.level}`}>{r.disease}: {r.level}</span>{" "}
                        <span className="muted small">{r.reason} · {r.crops}</span>
                      </div>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted small">
          Wet hours are hours at 90%+ humidity or with rain. Late blight uses the Hutton criteria;
          the others are simple screening rules. Scout your crops and check with your local
          extension service before treating.
        </p>
      </section>

      <section className="card">
        <div className="row">
          <h2 className="grow">Degree days since planting</h2>
          <button onClick={backfill} disabled={backfilling}>
            {backfilling ? "Loading…" : "Load 3 months of history"}
          </button>
        </div>
        {data.plantings.length === 0 ? (
          <p className="muted">No plantings in the ground yet.</p>
        ) : (
          <table>
            <thead><tr><th>Crop</th><th>Bed</th><th>Planted</th><th>Degree days</th><th>Progress</th></tr></thead>
            <tbody>
              {data.plantings.map((p) => (
                <tr key={p.planting_id}>
                  <td><strong>{p.crop}</strong></td>
                  <td>{p.bed ?? "—"}</td>
                  <td className="nowrap">{fmtShort(p.planted)}</td>
                  <td>
                    {p.gdd.toLocaleString()}
                    {!p.history_complete && <span className="warn small" title="Weather history is missing for some days since planting"> *</span>}
                  </td>
                  <td>
                    {p.percent != null ? (
                      <span className="usage-bar wide"><i style={{ width: `${Math.min(p.percent, 100)}%` }} /></span>
                    ) : (
                      <span className="muted small">Set a degree-day target on the crop</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="muted small">
          Weather history stored: {data.history_days} days. * marks plantings with days missing from
          the history; load history to fill them in.
        </p>
      </section>
    </>
  );
}

// ---------- 10-day forecast ----------
function Forecast() {
  const { data, error, loading } = useApi<WeatherData>("/api/weather");
  if (loading && !data) return <p className="muted">Loading forecast…</p>;
  if (error) return <SetupNeeded error={error} />;
  if (!data) return null;

  const t = data.units === "imperial" ? "°F" : "°C";
  const p = data.units === "imperial" ? "in" : "mm";
  const frost = new Set(data.frost_alert_dates);

  return (
    <>
      <div className="stats">
        <div className="stat">
          <div className="big">{data.current_temp != null ? `${data.current_temp.toFixed(0)}${t}` : "—"}</div>
          <div className="muted">Now{data.current_humidity != null ? ` · ${data.current_humidity}% RH` : ""}</div>
        </div>
        <div className="stat">
          <div className="big">{data.rain_next_3_days.toFixed(2)} {p}</div>
          <div className="muted">Rain, next 3 days</div>
        </div>
        <div className="stat">
          <div className="big">{data.frost_alert_dates.length}</div>
          <div className="muted">Frost nights this week</div>
        </div>
      </div>

      {data.frost_alert_dates.length > 0 && (
        <div className="banner warn-bg">
          ❄️ Frost expected {data.frost_alert_dates.map(fmtShort).join(", ")}. Cover tender plants
          and close up the greenhouse.
        </div>
      )}
      <div className="banner">💧 {data.watering_advice}</div>

      <section className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Day</th><th>Sky</th><th>High</th><th>Low</th><th>Rain</th><th>Chance</th><th>ET₀</th></tr>
            </thead>
            <tbody>
              {data.days.map((d) => (
                <tr key={d.day} className={frost.has(d.day) ? "frost" : ""}>
                  <td className="nowrap">{fmtShort(d.day)}</td>
                  <td>{describe(d.weather_code)}</td>
                  <td>{d.temp_max.toFixed(0)}{t}</td>
                  <td>{d.temp_min.toFixed(0)}{t}{frost.has(d.day) ? " ❄️" : ""}</td>
                  <td>{d.precipitation.toFixed(2)} {p}</td>
                  <td>{d.precipitation_probability != null ? `${d.precipitation_probability}%` : "—"}</td>
                  <td>{d.et0 != null ? `${d.et0.toFixed(2)} ${p}` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted small">
          ET₀ is reference evapotranspiration, roughly how much water a well-watered lawn loses each day.
          Forecast data from <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a>.
        </p>
      </section>
    </>
  );
}
