import { api, type Dashboard as DashboardData, type Profile } from "../api";
import { cToDisplay, fmtDate, fmtShort, label, useApi } from "../hooks";

export function Dashboard({ profile }: { profile: Profile | null }) {
  const { data, error, loading, reload } = useApi<DashboardData>("/api/dashboard");
  const units = profile?.units ?? "imperial";

  if (loading && !data) return <p className="muted">Loading…</p>;
  if (error) return <p className="error">{error}</p>;
  if (!data) return null;

  async function markDone(kind: string, bedId: number | null, plantingId: number | null) {
    await api.post("/api/care/events", { kind, bed_id: bedId, planting_id: plantingId });
    await reload();
  }

  const needsSetup = !profile?.latitude || !profile?.last_spring_frost;

  return (
    <div className="stack">
      {needsSetup && (
        <div className="banner">
          Add your location and frost dates in <a href="#settings">Settings</a> to turn on weather
          and automatic planting dates.
        </div>
      )}

      <div className="stats">
        <Stat value={data.bed_count} label="Beds" />
        <Stat value={data.active_plantings} label="Active plantings" />
        <Stat value={data.tasks_due.length} label="Tasks due" />
        <Stat
          value={data.days_to_last_frost ?? "—"}
          label="Days to last spring frost"
        />
      </div>

      {data.field && (
        <section className="card">
          <div className="row">
            <h2 className="grow">In the field today</h2>
            <a href="#weather" className="small">Field conditions →</a>
          </div>
          <div className="field-today">
            <div>
              <div className="muted small">Soil</div>
              <strong>
                {data.field.soil_temp_now != null
                  ? `${data.field.soil_temp_now.toFixed(0)}${data.field.temp_unit}`
                  : "—"}
              </strong>
            </div>
            <div>
              <div className="muted small">Next spray window</div>
              <strong>
                {data.field.next_spray_window
                  ? `${fmtShort(data.field.next_spray_window.start)}, ${new Date(
                      data.field.next_spray_window.start,
                    ).toLocaleTimeString(undefined, { hour: "numeric" })} (${data.field.next_spray_window.hours} h)`
                  : "None in 3 days"}
              </strong>
            </div>
            <div>
              <div className="muted small">Disease risk (3 days)</div>
              <strong className={data.field.disease_alerts.length ? "warn" : ""}>
                {data.field.disease_alerts.length ? data.field.disease_alerts.join(", ") : "Low"}
              </strong>
            </div>
            <div>
              <div className="muted small">Soil warm enough for</div>
              <strong>
                {data.field.sow_ready.length
                  ? data.field.sow_ready.slice(0, 6).join(", ") +
                    (data.field.sow_ready.length > 6 ? ` +${data.field.sow_ready.length - 6}` : "")
                  : "Nothing yet"}
              </strong>
            </div>
          </div>
        </section>
      )}

      <section className="card">
        <h2>Due today</h2>
        {data.tasks_due.length === 0 ? (
          <p className="muted">Nothing due. Nice work.</p>
        ) : (
          <ul className="list">
            {data.tasks_due.map((t) => (
              <li key={t.schedule.id}>
                <span className={`pill ${t.schedule.kind}`}>{label(t.schedule.kind)}</span>
                <span className="grow">
                  {t.target}
                  {t.schedule.product ? ` · ${t.schedule.product}` : ""}
                  {t.overdue_days > 0 && <em className="warn"> · {t.overdue_days}d overdue</em>}
                  {t.skipped_for_rain && <em className="info"> · rain expected, can skip</em>}
                </span>
                <button
                  onClick={() =>
                    markDone(t.schedule.kind, t.schedule.bed_id, t.schedule.planting_id)
                  }
                >
                  Done
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card">
        <h2>Coming up (next 3 weeks)</h2>
        {data.upcoming.length === 0 ? (
          <p className="muted">
            No sowing, planting or harvests in the next 3 weeks. Plan some in{" "}
            <a href="#planner">Crop planner</a>.
          </p>
        ) : (
          <table>
            <tbody>
              {data.upcoming.map((u) => (
                <tr key={`${u.planting_id}-${u.action}`}>
                  <td className="nowrap">{fmtShort(u.date)}</td>
                  <td>{u.action}</td>
                  <td>
                    <strong>{u.crop}</strong>
                    {u.bed ? <span className="muted"> · {u.bed}</span> : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="card">
        <h2>Greenhouse</h2>
        {data.greenhouse.length === 0 ? (
          <p className="muted">
            No sensors yet. See <a href="#greenhouse">Greenhouse</a> to connect one.
          </p>
        ) : (
          <div className="grid">
            {data.greenhouse.map((s) => (
              <div key={s.sensor.id} className={`sensor ${s.alerts.length ? "alert" : ""}`}>
                <div className="sensor-name">{s.sensor.name}</div>
                <div className="big">{cToDisplay(s.latest?.temperature_c, units)}</div>
                <div className="muted">
                  {s.latest?.humidity_pct != null ? `${s.latest.humidity_pct.toFixed(0)}% RH` : ""}
                  {s.stale ? " · no recent data" : ""}
                </div>
                {s.alerts.map((a) => (
                  <div key={a} className="warn small">{a}</div>
                ))}
                {s.latest && <div className="muted small">{fmtDate(s.latest.recorded_at)}</div>}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function Stat({ value, label }: { value: number | string; label: string }) {
  return (
    <div className="stat">
      <div className="big">{value}</div>
      <div className="muted">{label}</div>
    </div>
  );
}
