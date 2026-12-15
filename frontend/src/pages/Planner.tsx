import { useMemo, useState, type FormEvent } from "react";
import {
  api, type Bed, type Crop, type Planting, type PlantingStatus, type Profile, type SowFromInventory,
} from "../api";
import { fmtDate, label, todayIso, useApi } from "../hooks";

const STATUSES: PlantingStatus[] = [
  "planned", "started", "sown", "transplanted", "growing", "harvesting", "done", "failed",
];

export function Planner({ profile }: { profile: Profile | null }) {
  const thisYear = new Date().getFullYear();
  const [season, setSeason] = useState(thisYear);
  const crops = useApi<Crop[]>("/api/crops");
  const beds = useApi<Bed[]>("/api/beds");
  const plantings = useApi<Planting[]>(`/api/plantings?season=${season}`);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [cropId, setCropId] = useState("");
  const [bedId, setBedId] = useState("");
  const [qty, setQty] = useState("");
  const [bedFeet, setBedFeet] = useState("");
  const [rows, setRows] = useState("");
  const [plantOut, setPlantOut] = useState("");
  const [succession, setSuccession] = useState(false);
  const [count, setCount] = useState("4");
  const [intervalDays, setIntervalDays] = useState("14");

  const selectedCrop = crops.data?.find((c) => String(c.id) === cropId);

  async function add(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      if (succession) {
        if (!plantOut) throw new Error("Pick the first planting date for a succession.");
        await api.post("/api/plantings/succession", {
          crop_id: Number(cropId),
          bed_id: bedId ? Number(bedId) : null,
          first_plant_out: plantOut,
          count: Number(count),
          interval_days: Number(intervalDays),
          quantity: qty ? Number(qty) : null,
          bed_feet: bedFeet ? Number(bedFeet) : null,
          rows: rows ? Number(rows) : null,
        });
      } else {
        await api.post("/api/plantings", {
          crop_id: Number(cropId),
          bed_id: bedId ? Number(bedId) : null,
          season,
          quantity: qty ? Number(qty) : null,
          plant_out_date: plantOut || null,
          bed_feet: bedFeet ? Number(bedFeet) : null,
          rows: rows ? Number(rows) : null,
        });
      }
      setQty("");
      setPlantOut("");
      setBedFeet("");
      await plantings.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function update(p: Planting, changes: Partial<Planting>) {
    await api.patch(`/api/plantings/${p.id}`, changes);
    await plantings.reload();
  }

  async function sowFromInventory(p: Planting) {
    try {
      const r = await api.post<SowFromInventory>(`/api/seeds/sow-planting/${p.id}`, {});
      const tags = r.transactions.map((t) => t.asset_tag).join(", ");
      setNotice(
        `Issued ${r.seeds_issued.toLocaleString()} seeds from ${tags}` +
          (r.shortfall ? `. Short by ${r.shortfall.toLocaleString()}; check in more seed.` : "."),
      );
      await plantings.reload();
    } catch (err) {
      setNotice(`Couldn't sow from inventory: ${err instanceof Error ? err.message : String(err)}`);
    }
  }

  async function remove(p: Planting) {
    if (!confirm(`Remove ${p.crop.name} from the plan?`)) return;
    await api.del(`/api/plantings/${p.id}`);
    await plantings.reload();
  }

  return (
    <div className="stack">
      {!profile?.last_spring_frost && (
        <div className="banner">
          Set your last spring frost date in <a href="#settings">Settings</a> and planting dates
          will be worked out for you.
        </div>
      )}

      <section className="card">
        <h2>Plan a planting</h2>
        <form onSubmit={add} className="form">
          <label>
            Crop
            <select required value={cropId} onChange={(e) => setCropId(e.target.value)}>
              <option value="">Choose…</option>
              {crops.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}{c.variety ? ` (${c.variety})` : ""}
                </option>
              ))}
            </select>
          </label>
          <label>
            Bed
            <select value={bedId} onChange={(e) => setBedId(e.target.value)}>
              <option value="">Unassigned</option>
              {beds.data?.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </label>
          <label>Bed-feet (blank = whole bed)<input type="number" step="any" min="1" value={bedFeet} onChange={(e) => setBedFeet(e.target.value)} /></label>
          <label>
            Rows per bed
            <input
              type="number" min="1" max="12" value={rows} onChange={(e) => setRows(e.target.value)}
              placeholder={selectedCrop?.rows_per_bed ? `${selectedCrop.rows_per_bed} (crop default)` : ""}
            />
          </label>
          <label>Quantity (optional)<input type="number" min="1" value={qty} onChange={(e) => setQty(e.target.value)} /></label>
          <label>
            {succession ? "First plant-out / sow date" : "Plant-out / sow date (optional)"}
            <input type="date" value={plantOut} onChange={(e) => setPlantOut(e.target.value)} />
          </label>
          <label className="check">
            <input type="checkbox" checked={succession} onChange={(e) => setSuccession(e.target.checked)} />
            Succession planting
          </label>
          {succession && (
            <>
              <label>How many<input type="number" min="1" max="26" value={count} onChange={(e) => setCount(e.target.value)} /></label>
              <label>Every (days)<input type="number" min="1" value={intervalDays} onChange={(e) => setIntervalDays(e.target.value)} /></label>
            </>
          )}
          <div className="actions">
            <button type="submit" className="primary">Add to plan</button>
          </div>
        </form>
        {error && <p className="error">{error}</p>}
      </section>

      <section className="card">
        <div className="row">
          <h2 className="grow">Season {season}</h2>
          <button onClick={() => setSeason(season - 1)}>←</button>
          <button onClick={() => setSeason(thisYear)}>This year</button>
          <button onClick={() => setSeason(season + 1)}>→</button>
        </div>
        {notice && <div className="banner">{notice}</div>}
        <Timeline plantings={plantings.data ?? []} season={season} />
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Crop</th><th>Bed</th><th>Bed-ft</th><th>Plants</th><th>Start indoors</th>
                <th>Plant out / sow</th><th>Harvest</th><th>Status</th><th />
              </tr>
            </thead>
            <tbody>
              {plantings.data?.map((p) => (
                <tr key={p.id}>
                  <td>
                    <strong>{p.crop.name}</strong>
                    {p.quantity ? <span className="muted"> ×{p.quantity}</span> : null}
                    {p.notes ? <div className="muted small">{p.notes}</div> : null}
                  </td>
                  <td>{p.bed_name ?? <span className="muted">—</span>}</td>
                  <td>{p.bed_feet ?? "—"}</td>
                  <td className="nowrap">
                    {p.plants != null ? p.plants.toLocaleString() : "—"}
                    {p.seeds_or_cells != null && (
                      <div className="muted small">
                        {p.seeds_or_cells.toLocaleString()} {p.crop.sow_method === "transplant" ? "cells" : "seeds"}
                      </div>
                    )}
                  </td>
                  <td className="nowrap">{fmtDate(p.start_indoors_date)}</td>
                  <td className="nowrap">{fmtDate(p.plant_out_date)}</td>
                  <td className="nowrap">{fmtDate(p.expected_harvest_date)}</td>
                  <td>
                    <select value={p.status} onChange={(e) => update(p, { status: e.target.value as PlantingStatus })}>
                      {STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
                    </select>
                  </td>
                  <td className="nowrap">
                    {p.status === "planned" && p.seeds_or_cells != null && (
                      <button onClick={() => sowFromInventory(p)} title="Check seed out of inventory, oldest lot first">
                        Sow from inventory
                      </button>
                    )}{" "}
                    <button className="danger" onClick={() => remove(p)}>✕</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {plantings.data?.length === 0 && <p className="muted">Nothing planned for {season} yet.</p>}
        </div>
      </section>
    </div>
  );
}

/** Gantt-style view: indoor start → plant out → harvest, across the season. */
function Timeline({ plantings, season }: { plantings: Planting[]; season: number }) {
  const start = new Date(season, 0, 1).getTime();
  const end = new Date(season + 1, 0, 1).getTime();
  const pct = (iso: string | null) => {
    if (!iso) return null;
    const t = new Date(`${iso}T00:00:00`).getTime();
    return Math.min(100, Math.max(0, ((t - start) / (end - start)) * 100));
  };
  const months = useMemo(
    () => Array.from({ length: 12 }, (_, m) => new Date(season, m, 1).toLocaleString(undefined, { month: "short" })),
    [season],
  );
  const today = pct(todayIso());
  if (plantings.length === 0) return null;

  return (
    <div className="timeline">
      <div className="tl-months">{months.map((m) => <span key={m}>{m}</span>)}</div>
      {plantings.map((p) => {
        const a = pct(p.start_indoors_date);
        const b = pct(p.plant_out_date);
        const c = pct(p.expected_harvest_date);
        return (
          <div key={p.id} className="tl-row">
            <span className="tl-label">{p.crop.name}</span>
            <div className="tl-track">
              {a !== null && b !== null && <div className="tl-bar indoor" style={{ left: `${a}%`, width: `${b - a}%` }} />}
              {b !== null && c !== null && <div className="tl-bar outdoor" style={{ left: `${b}%`, width: `${c - b}%` }} />}
              {c !== null && <div className="tl-harvest" style={{ left: `${c}%` }} title="Harvest" />}
              {today !== null && today > 0 && today < 100 && <div className="tl-today" style={{ left: `${today}%` }} />}
            </div>
          </div>
        );
      })}
      <div className="legend-row small muted">
        <span className="legend"><i className="indoor" /> Indoors</span>
        <span className="legend"><i className="outdoor" /> In the ground</span>
        <span className="legend"><i className="harvest" /> Harvest</span>
      </div>
    </div>
  );
}
