import { useEffect, useState, type FormEvent } from "react";
import { api, type Crop, type Profile } from "../api";
import { useApi } from "../hooks";

export function Settings({ profile, onSaved }: { profile: Profile | null; onSaved: () => void }) {
  const [form, setForm] = useState<Profile | null>(profile);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => setForm(profile), [profile]);

  if (!form) return <p className="muted">Loading…</p>;

  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => setForm({ ...form, [k]: v });
  const num = (v: string) => (v === "" ? null : Number(v));

  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      await api.put("/api/profile", form);
      setSaved(true);
      setError(null);
      onSaved();
      setTimeout(() => setSaved(false), 2000);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  function fillMyLocation() {
    navigator.geolocation?.getCurrentPosition(
      (pos) =>
        setForm((f) =>
          f && {
            ...f,
            latitude: Number(pos.coords.latitude.toFixed(4)),
            longitude: Number(pos.coords.longitude.toFixed(4)),
          },
        ),
      () => setError("Couldn't get your location. Enter it by hand."),
    );
  }

  return (
    <div className="stack">
      <section className="card">
        <h2>Garden</h2>
        <form onSubmit={submit} className="form">
          <label>Garden name<input value={form.name} onChange={(e) => set("name", e.target.value)} /></label>
          <label>Latitude<input type="number" step="any" value={form.latitude ?? ""} onChange={(e) => set("latitude", num(e.target.value))} /></label>
          <label>Longitude<input type="number" step="any" value={form.longitude ?? ""} onChange={(e) => set("longitude", num(e.target.value))} /></label>
          <div className="actions"><button type="button" onClick={fillMyLocation}>📍 Use my location</button></div>
          <label>USDA zone<input value={form.usda_zone ?? ""} onChange={(e) => set("usda_zone", e.target.value || null)} placeholder="7a" /></label>
          <label>Last spring frost<input type="date" value={form.last_spring_frost ?? ""} onChange={(e) => set("last_spring_frost", e.target.value || null)} /></label>
          <label>First fall frost<input type="date" value={form.first_fall_frost ?? ""} onChange={(e) => set("first_fall_frost", e.target.value || null)} /></label>
          <label>
            Units
            <select value={form.units} onChange={(e) => set("units", e.target.value as Profile["units"])}>
              <option value="imperial">Imperial (°F, inches)</option>
              <option value="metric">Metric (°C, mm)</option>
            </select>
          </label>
          <h3 className="wide">Greenhouse alerts</h3>
          <label>Min temp (°C)<input type="number" step="0.5" value={form.greenhouse_min_temp_c} onChange={(e) => set("greenhouse_min_temp_c", Number(e.target.value))} /></label>
          <label>Max temp (°C)<input type="number" step="0.5" value={form.greenhouse_max_temp_c} onChange={(e) => set("greenhouse_max_temp_c", Number(e.target.value))} /></label>
          <label>Max humidity (%)<input type="number" step="1" value={form.greenhouse_max_humidity_pct} onChange={(e) => set("greenhouse_max_humidity_pct", Number(e.target.value))} /></label>
          <div className="actions">
            <button type="submit" className="primary">Save</button>
            {saved && <span className="ok">Saved ✓</span>}
          </div>
        </form>
        {error && <p className="error">{error}</p>}
        <p className="muted small">
          Not sure of your frost dates? Your local cooperative extension office publishes them, and
          the year you enter doesn't matter: only the month and day are used.
        </p>
      </section>
      <CropLibrary />
    </div>
  );
}

function CropLibrary() {
  const crops = useApi<Crop[]>("/api/crops");
  const [editing, setEditing] = useState<Crop | null>(null);
  const [error, setError] = useState<string | null>(null);

  const blank: Crop = {
    id: 0, name: "", variety: null, family: null, sow_method: "direct", days_to_maturity: 60,
    start_indoors_weeks_before_frost: null, plant_out_weeks_from_frost: 0, spacing_in: null,
    water_in_per_week: 1, frost_tolerant: false, notes: null,
    rows_per_bed: null, germination_pct: null, min_soil_temp_c: null, gdd_base_c: null,
    gdd_to_maturity: null, seed_life_years: null, min_stock_seeds: null,
  };
  const optNum = (v: string) => (v === "" ? null : Number(v));

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!editing) return;
    const { id, ...body } = editing;
    try {
      if (id) await api.put(`/api/crops/${id}`, body);
      else await api.post("/api/crops", body);
      setEditing(null);
      setError(null);
      await crops.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const set = <K extends keyof Crop>(k: K, v: Crop[K]) => editing && setEditing({ ...editing, [k]: v });

  return (
    <section className="card">
      <div className="row">
        <h2 className="grow">Crop library</h2>
        <button onClick={() => setEditing(blank)}>+ Add crop</button>
      </div>
      {editing && (
        <form onSubmit={save} className="form">
          <label>Name<input required value={editing.name} onChange={(e) => set("name", e.target.value)} /></label>
          <label>Variety<input value={editing.variety ?? ""} onChange={(e) => set("variety", e.target.value || null)} /></label>
          <label>Family<input value={editing.family ?? ""} onChange={(e) => set("family", e.target.value || null)} placeholder="Solanaceae" /></label>
          <label>
            Sow method
            <select value={editing.sow_method} onChange={(e) => set("sow_method", e.target.value as Crop["sow_method"])}>
              <option value="direct">Direct sow</option>
              <option value="transplant">Start indoors, transplant</option>
            </select>
          </label>
          <label>Days to maturity<input type="number" min="1" value={editing.days_to_maturity} onChange={(e) => set("days_to_maturity", Number(e.target.value))} /></label>
          {editing.sow_method === "transplant" && (
            <label>Start indoors (weeks before frost)<input type="number" min="0" value={editing.start_indoors_weeks_before_frost ?? ""} onChange={(e) => set("start_indoors_weeks_before_frost", e.target.value === "" ? null : Number(e.target.value))} /></label>
          )}
          <label>Plant out (weeks from frost, − = before)<input type="number" value={editing.plant_out_weeks_from_frost} onChange={(e) => set("plant_out_weeks_from_frost", Number(e.target.value))} /></label>
          <label>Spacing (in)<input type="number" step="any" value={editing.spacing_in ?? ""} onChange={(e) => set("spacing_in", e.target.value === "" ? null : Number(e.target.value))} /></label>
          <label>Water (in/week)<input type="number" step="0.1" value={editing.water_in_per_week ?? ""} onChange={(e) => set("water_in_per_week", e.target.value === "" ? null : Number(e.target.value))} /></label>
          <label className="check"><input type="checkbox" checked={editing.frost_tolerant} onChange={(e) => set("frost_tolerant", e.target.checked)} /> Frost tolerant</label>
          <h3 className="wide">Market garden</h3>
          <label>Rows per bed<input type="number" min="1" max="12" value={editing.rows_per_bed ?? ""} onChange={(e) => set("rows_per_bed", optNum(e.target.value))} /></label>
          <label>Germination (%)<input type="number" min="1" max="100" value={editing.germination_pct ?? ""} onChange={(e) => set("germination_pct", optNum(e.target.value))} placeholder="80" /></label>
          <label>Min soil temp (°C)<input type="number" step="0.5" value={editing.min_soil_temp_c ?? ""} onChange={(e) => set("min_soil_temp_c", optNum(e.target.value))} /></label>
          <label>Degree-day base (°C)<input type="number" step="0.1" value={editing.gdd_base_c ?? ""} onChange={(e) => set("gdd_base_c", optNum(e.target.value))} placeholder="10" /></label>
          <label>Seed life (years)<input type="number" min="0" max="50" value={editing.seed_life_years ?? ""} onChange={(e) => set("seed_life_years", optNum(e.target.value))} /></label>
          <label>Keep at least (seeds)<input type="number" min="0" value={editing.min_stock_seeds ?? ""} onChange={(e) => set("min_stock_seeds", optNum(e.target.value))} placeholder="Reorder point" /></label>
          <label>Degree days to harvest (°C-days)<input type="number" min="1" value={editing.gdd_to_maturity ?? ""} onChange={(e) => set("gdd_to_maturity", optNum(e.target.value))} placeholder="From seed catalog" /></label>
          <div className="actions">
            <button type="submit" className="primary">Save crop</button>
            <button type="button" onClick={() => setEditing(null)}>Cancel</button>
          </div>
        </form>
      )}
      {error && <p className="error">{error}</p>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Crop</th><th>Method</th><th>Days</th><th>Indoors</th><th>Plant out</th><th>Spacing</th><th>Rows</th><th>Min soil</th><th /></tr>
          </thead>
          <tbody>
            {crops.data?.map((c) => (
              <tr key={c.id}>
                <td><strong>{c.name}</strong>{c.variety ? <span className="muted"> · {c.variety}</span> : null}</td>
                <td>{c.sow_method === "transplant" ? "Transplant" : "Direct"}</td>
                <td>{c.days_to_maturity}</td>
                <td>{c.start_indoors_weeks_before_frost != null ? `${c.start_indoors_weeks_before_frost} wk before` : "—"}</td>
                <td>{c.plant_out_weeks_from_frost === 0 ? "At frost" : `${Math.abs(c.plant_out_weeks_from_frost)} wk ${c.plant_out_weeks_from_frost < 0 ? "before" : "after"}`}</td>
                <td>{c.spacing_in ? `${c.spacing_in}"` : "—"}</td>
                <td>{c.rows_per_bed ?? "—"}</td>
                <td>{c.min_soil_temp_c != null ? `${c.min_soil_temp_c}°C` : "—"}</td>
                <td><button onClick={() => setEditing(c)}>Edit</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
