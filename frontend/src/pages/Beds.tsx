import { useState, type FormEvent } from "react";
import { api, type Bed, type BedKind, type Planting } from "../api";
import { label, useApi } from "../hooks";

const KINDS: BedKind[] = ["raised", "in_ground", "container", "greenhouse", "orchard"];
const EMPTY = { name: "", kind: "raised" as string, length_ft: "", width_ft: "", location: "", irrigation: "", soil_notes: "" };

export function Beds() {
  const beds = useApi<Bed[]>("/api/beds");
  const plantings = useApi<Planting[]>("/api/plantings?active_only=true");
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    const body = {
      name: form.name,
      kind: form.kind,
      length_ft: form.length_ft ? Number(form.length_ft) : null,
      width_ft: form.width_ft ? Number(form.width_ft) : null,
      location: form.location || null,
      irrigation: form.irrigation || null,
      soil_notes: form.soil_notes || null,
    };
    try {
      if (editing) await api.put(`/api/beds/${editing}`, body);
      else await api.post("/api/beds", body);
      setForm(EMPTY);
      setEditing(null);
      setError(null);
      await beds.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  function edit(b: Bed) {
    setEditing(b.id);
    setForm({
      name: b.name,
      kind: b.kind,
      length_ft: b.length_ft?.toString() ?? "",
      width_ft: b.width_ft?.toString() ?? "",
      location: b.location ?? "",
      irrigation: b.irrigation ?? "",
      soil_notes: b.soil_notes ?? "",
    });
  }

  async function remove(b: Bed) {
    if (!confirm(`Delete ${b.name}?`)) return;
    try {
      await api.del(`/api/beds/${b.id}`);
      await beds.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const set = (k: keyof typeof EMPTY) => (e: { target: { value: string } }) =>
    setForm({ ...form, [k]: e.target.value });

  return (
    <div className="stack">
      <section className="card">
        <h2>{editing ? "Edit bed" : "Add a bed"}</h2>
        <form onSubmit={save} className="form">
          <label>Name<input required value={form.name} onChange={set("name")} placeholder="Raised bed 1" /></label>
          <label>
            Type
            <select value={form.kind} onChange={set("kind")}>
              {KINDS.map((k) => <option key={k} value={k}>{label(k)}</option>)}
            </select>
          </label>
          <label>Length (ft)<input type="number" step="0.5" min="0" value={form.length_ft} onChange={set("length_ft")} /></label>
          <label>Width (ft)<input type="number" step="0.5" min="0" value={form.width_ft} onChange={set("width_ft")} /></label>
          <label>Location<input value={form.location} onChange={set("location")} placeholder="South fence" /></label>
          <label>Irrigation<input value={form.irrigation} onChange={set("irrigation")} placeholder="Drip, soaker, hand…" /></label>
          <label className="wide">Soil notes<textarea value={form.soil_notes} onChange={set("soil_notes")} rows={2} /></label>
          <div className="actions">
            <button type="submit" className="primary">{editing ? "Save" : "Add bed"}</button>
            {editing && <button type="button" onClick={() => { setEditing(null); setForm(EMPTY); }}>Cancel</button>}
          </div>
        </form>
        {error && <p className="error">{error}</p>}
      </section>

      <section className="grid">
        {beds.data?.map((b) => {
          const here = plantings.data?.filter((p) => p.bed_id === b.id) ?? [];
          return (
            <article key={b.id} className="card">
              <h3>{b.name}</h3>
              <p className="muted">
                {label(b.kind)}
                {b.area_sqft ? ` · ${b.length_ft}×${b.width_ft} ft (${b.area_sqft} sq ft)` : ""}
                {b.location ? ` · ${b.location}` : ""}
              </p>
              {b.irrigation && <p className="small">Irrigation: {b.irrigation}</p>}
              {b.soil_notes && <p className="small">{b.soil_notes}</p>}
              <p className="small">
                {here.length
                  ? `Growing: ${here.map((p) => p.crop.name).join(", ")}`
                  : "Nothing planted"}
              </p>
              <div className="actions">
                <button onClick={() => edit(b)}>Edit</button>
                <button className="danger" onClick={() => remove(b)}>Delete</button>
              </div>
            </article>
          );
        })}
        {beds.data?.length === 0 && <p className="muted">No beds yet. Add your first one above.</p>}
      </section>
    </div>
  );
}
