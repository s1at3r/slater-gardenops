import { useState, type FormEvent } from "react";
import { api, type Crop, type Harvest, type HarvestSummary, type Planting } from "../api";
import { fmtDate, label, todayIso, useApi } from "../hooks";

const UNITS = ["lb", "oz", "kg", "bunch", "each", "head", "pint", "quart", "bag", "case"];
const GRADES: Harvest["grade"][] = ["a", "b", "seconds", "cull"];
const DESTINATIONS = ["market", "csa", "wholesale", "restaurant", "farm stand", "home", "donation", "compost"];
const money = (n: number | null | undefined) => (n == null ? "—" : `$${n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);
const totals = (t: Record<string, number>) =>
  Object.entries(t).map(([u, q]) => `${Number(q.toFixed(2)).toLocaleString()} ${u}`).join(", ");

export function Harvests() {
  const thisYear = new Date().getFullYear();
  const [season, setSeason] = useState(thisYear);
  const harvests = useApi<Harvest[]>(`/api/harvests?season=${season}`);
  const summary = useApi<HarvestSummary>(`/api/harvests/summary?season=${season}`);
  const refresh = () => {
    void harvests.reload();
    void summary.reload();
  };
  const s = summary.data;

  return (
    <div className="stack">
      <LogForm onSaved={refresh} />

      <div className="row">
        <h2 className="grow" style={{ margin: 0 }}>Season {season}</h2>
        <button onClick={() => setSeason(season - 1)}>←</button>
        <button onClick={() => setSeason(thisYear)}>This year</button>
        <button onClick={() => setSeason(season + 1)}>→</button>
      </div>

      {s && (
        <>
          <div className="stats">
            <div className="stat"><div className="big">{money(s.revenue)}</div><div className="muted">Revenue</div></div>
            <div className="stat"><div className="big">{s.harvests}</div><div className="muted">Harvests logged</div></div>
            <div className="stat"><div className="big">{s.by_crop.length}</div><div className="muted">Crops harvested</div></div>
          </div>

          <section className="card">
            <h2>By crop</h2>
            {s.by_crop.length === 0 ? (
              <p className="muted">No harvests logged for {season}.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>Crop</th><th>Harvested</th><th>Revenue</th><th>Bed-ft planted</th><th>$ / bed-ft</th><th>Yield / bed-ft</th><th>Culls</th></tr>
                  </thead>
                  <tbody>
                    {s.by_crop.map((c) => (
                      <tr key={c.crop_id}>
                        <td><strong>{c.crop}</strong><div className="muted small">{c.harvests} harvests</div></td>
                        <td>{totals(c.totals)}</td>
                        <td>{money(c.revenue)}</td>
                        <td>{c.bed_feet || "—"}</td>
                        <td><strong>{money(c.revenue_per_bed_foot)}</strong></td>
                        <td>{Object.keys(c.yield_per_bed_foot).length ? totals(c.yield_per_bed_foot) : "—"}</td>
                        <td>{c.cull_pct != null ? `${c.cull_pct}%` : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <p className="muted small">
              Revenue per bed-foot compares crops fairly no matter how much space each got. It uses
              the bed-feet of this season’s plantings, so set bed-feet in the Crop planner.
            </p>
          </section>

          {Object.keys(s.by_destination).length > 0 && (
            <section className="card">
              <h2>Revenue by destination</h2>
              <div className="dest-grid">
                {Object.entries(s.by_destination)
                  .sort((a, b) => b[1] - a[1])
                  .map(([d, v]) => (
                    <div key={d} className="stat"><div className="big">{money(v)}</div><div className="muted">{label(d)}</div></div>
                  ))}
              </div>
            </section>
          )}
        </>
      )}

      <section className="card">
        <h2>Harvest log</h2>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Date</th><th>Crop</th><th>Bed</th><th>Amount</th><th>Grade</th><th>Where</th><th>Revenue</th><th /></tr></thead>
            <tbody>
              {harvests.data?.map((h) => (
                <tr key={h.id}>
                  <td className="nowrap">{fmtDate(h.harvested_on)}</td>
                  <td><strong>{h.crop_name}</strong>{h.notes ? <div className="muted small">{h.notes}</div> : null}</td>
                  <td>{h.bed_name ?? "—"}</td>
                  <td className="nowrap">{h.quantity} {h.unit}</td>
                  <td><span className={`badge grade-${h.grade}`}>{h.grade === "a" || h.grade === "b" ? h.grade.toUpperCase() : label(h.grade)}</span></td>
                  <td>{h.destination ? label(h.destination) : "—"}</td>
                  <td>{money(h.revenue)}</td>
                  <td>
                    <button
                      className="danger"
                      onClick={async () => {
                        if (!confirm("Delete this harvest record?")) return;
                        await api.del(`/api/harvests/${h.id}`);
                        refresh();
                      }}
                    >
                      ✕
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {harvests.data?.length === 0 && <p className="muted">Nothing logged yet.</p>}
        </div>
      </section>
    </div>
  );
}

function LogForm({ onSaved }: { onSaved: () => void }) {
  const plantings = useApi<Planting[]>("/api/plantings?active_only=true");
  const crops = useApi<Crop[]>("/api/crops");
  const [target, setTarget] = useState("");
  const [f, setF] = useState({
    quantity: "", unit: "lb", grade: "a" as Harvest["grade"], destination: "market",
    price: "", date: todayIso(), notes: "",
  });
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    const [kind, id] = target.split(":");
    try {
      await api.post("/api/harvests", {
        planting_id: kind === "planting" ? Number(id) : null,
        crop_id: kind === "crop" ? Number(id) : null,
        quantity: Number(f.quantity),
        unit: f.unit,
        grade: f.grade,
        destination: f.destination || null,
        price_per_unit: f.price ? Number(f.price) : null,
        harvested_on: f.date || null,
        notes: f.notes || null,
      });
      setF({ ...f, quantity: "", notes: "" });
      setError(null);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <section className="card">
      <h2>Log a harvest</h2>
      <form onSubmit={submit} className="form">
        <label>
          From
          <select required value={target} onChange={(e) => setTarget(e.target.value)}>
            <option value="">Choose…</option>
            <optgroup label="Plantings in the ground">
              {plantings.data?.map((p) => (
                <option key={p.id} value={`planting:${p.id}`}>{p.crop.name}{p.bed_name ? ` · ${p.bed_name}` : ""} (#{p.id})</option>
              ))}
            </optgroup>
            <optgroup label="Crop (no planting)">
              {crops.data?.map((c) => <option key={c.id} value={`crop:${c.id}`}>{c.name}{c.variety ? ` (${c.variety})` : ""}</option>)}
            </optgroup>
          </select>
        </label>
        <label>Amount<input required type="number" step="any" min="0" value={f.quantity} onChange={set("quantity")} /></label>
        <label>
          Unit
          <select value={f.unit} onChange={set("unit")}>{UNITS.map((u) => <option key={u}>{u}</option>)}</select>
        </label>
        <label>
          Grade
          <select value={f.grade} onChange={set("grade")}>
            {GRADES.map((g) => <option key={g} value={g}>{g === "a" || g === "b" ? `Grade ${g.toUpperCase()}` : label(g)}</option>)}
          </select>
        </label>
        <label>
          Destination
          <select value={f.destination} onChange={set("destination")}>
            <option value="">—</option>
            {DESTINATIONS.map((d) => <option key={d} value={d}>{label(d)}</option>)}
          </select>
        </label>
        <label>Price per unit ($)<input type="number" step="0.01" min="0" value={f.price} onChange={set("price")} /></label>
        <label>Date<input type="date" value={f.date} onChange={set("date")} /></label>
        <label className="wide">Notes<input value={f.notes} onChange={set("notes")} /></label>
        <div className="actions"><button type="submit" className="primary">Log harvest</button></div>
      </form>
      {error && <p className="error">{error}</p>}
    </section>
  );
}
