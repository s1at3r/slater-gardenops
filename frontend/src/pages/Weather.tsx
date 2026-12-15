import { type Weather as WeatherData } from "../api";
import { fmtShort, useApi } from "../hooks";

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
  const { data, error, loading } = useApi<WeatherData>("/api/weather");
  if (loading && !data) return <p className="muted">Loading forecast…</p>;
  if (error)
    return (
      <div className="banner">
        {error}. <a href="#settings">Open Settings</a>
      </div>
    );
  if (!data) return null;

  const t = data.units === "imperial" ? "°F" : "°C";
  const p = data.units === "imperial" ? "in" : "mm";
  const frost = new Set(data.frost_alert_dates);

  return (
    <div className="stack">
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
        <h2>10-day forecast</h2>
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
    </div>
  );
}
