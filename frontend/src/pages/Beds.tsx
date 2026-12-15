import { useState, type FormEvent } from "react";
import { api, type Bed, type BedKind, type Block, type FarmField, type Planting } from "../api";
import { label, useApi } from "../hooks";

const KINDS: BedKind[] = ["in_ground", "raised", "container", "greenhouse", "orchard"];
const EMPTY_BED = {
  name: "", kind: "raised" as string, block_id: "", length_ft: "", width_ft: "",
  location: "", irrigation: "", soil_notes: "",
};

export function Beds() {
  const fields = useApi<FarmField[]>("/api/fields");
  const beds = useApi<Bed[]>("/api/beds");
  const plantings = useApi<Planting[]>("/api/plantings?active_only=true");
  const [editing, setEditing] = useState<Bed | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reloadAll = async () => {
    await Promise.all([fields.reload(), beds.reload()]);
  };
  const run = async (fn: () => Promise<unknown>) => {
    try {
      await fn();
      setError(null);
      await reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const cropsIn = (bedId: number) =>
    (plantings.data ?? []).filter((p) => p.bed_id === bedId).map((p) => p.crop.name);
  const unassigned = (beds.data ?? []).filter((b) => b.block_id === null);
  const allBlocks = (fields.data ?? []).flatMap((f) => f.blocks.map((b) => ({ ...b, fieldName: f.name })));

  return (
    <div className="stack">
      {error && <p className="error">{error}</p>}

      <AddField onAdd={(body) => run(() => api.post("/api/fields", body))} />

      {fields.data?.map((f) => (
        <section key={f.id} className="card">
          <div className="row">
            <h2 className="grow">
              {f.name}
              {f.area_acres ? <span className="muted small"> · {f.area_acres} ac</span> : null}
            </h2>
            <Usage used={f.bed_feet_in_use} total={f.bed_feet} beds={f.bed_count} />
            <button
              className="danger"
              onClick={() => confirm(`Delete field ${f.name}?`) && run(() => api.del(`/api/fields/${f.id}`))}
            >
              ✕
            </button>
          </div>

          {f.blocks.map((block) => (
            <BlockView
              key={block.id}
              block={block}
              beds={(beds.data ?? []).filter((b) => b.block_id === block.id)}
              cropsIn={cropsIn}
              onEditBed={setEditing}
              onBulk={(body) => run(() => api.post(`/api/blocks/${block.id}/beds/bulk`, body))}
              onDelete={() =>
                confirm(`Delete block ${block.name}?`) && run(() => api.del(`/api/blocks/${block.id}`))
              }
            />
          ))}

          <AddBlock onAdd={(name) => run(() => api.post(`/api/fields/${f.id}/blocks`, { name }))} />
        </section>
      ))}

      <section className="card">
        <h2>{editing ? `Edit ${editing.name}` : "Add a single bed"}</h2>
        <BedForm
          key={editing?.id ?? "new"}
          bed={editing}
          blocks={allBlocks}
          onSave={(body) =>
            run(async () => {
              if (editing) await api.put(`/api/beds/${editing.id}`, body);
              else await api.post("/api/beds", body);
              setEditing(null);
            })
          }
          onCancel={() => setEditing(null)}
          onDelete={
            editing
              ? () =>
                  confirm(`Delete ${editing.name}?`) &&
                  run(async () => {
                    await api.del(`/api/beds/${editing.id}`);
                    setEditing(null);
                  })
              : undefined
          }
        />
      </section>

      {unassigned.length > 0 && (
        <section className="card">
          <h2>Beds not in a field</h2>
          <div className="bed-grid">
            {unassigned.map((b) => (
              <BedChip key={b.id} bed={b} crops={cropsIn(b.id)} onClick={() => setEditing(b)} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function Usage({ used, total, beds }: { used: number; total: number; beds: number }) {
  const pct = total ? Math.round((used / total) * 100) : 0;
  return (
    <div className="usage small muted" title={`${used} of ${total} bed-feet planted`}>
      {beds} beds · {total.toLocaleString()} bed-ft
      {total > 0 && (
        <>
          <span className="usage-bar"><i style={{ width: `${pct}%` }} /></span>
          {pct}% in use
        </>
      )}
    </div>
  );
}

function BlockView(props: {
  block: Block;
  beds: Bed[];
  cropsIn: (bedId: number) => string[];
  onEditBed: (b: Bed) => void;
  onBulk: (body: unknown) => void;
  onDelete: () => void;
}) {
  const { block, beds } = props;
  const [adding, setAdding] = useState(false);
  const [count, setCount] = useState("10");
  const [length, setLength] = useState("100");
  const [width, setWidth] = useState("2.5");
  const [irrigation, setIrrigation] = useState("");

  function submit(e: FormEvent) {
    e.preventDefault();
    props.onBulk({
      count: Number(count),
      length_ft: length ? Number(length) : null,
      width_ft: width ? Number(width) : null,
      irrigation: irrigation || null,
      start_number: beds.length + 1,
    });
    setAdding(false);
  }

  return (
    <div className="block">
      <div className="row">
        <h3 className="grow">Block {block.name}</h3>
        <Usage used={block.bed_feet_in_use} total={block.bed_feet} beds={block.bed_count} />
        <button onClick={() => setAdding(!adding)}>+ Beds</button>
        <button className="danger" onClick={props.onDelete}>✕</button>
      </div>
      {adding && (
        <form onSubmit={submit} className="form compact">
          <label className="inline">Add <input type="number" min="1" max="200" value={count} onChange={(e) => setCount(e.target.value)} style={{ width: "4.5em" }} /> beds</label>
          <label className="inline"><input type="number" step="any" min="1" value={length} onChange={(e) => setLength(e.target.value)} style={{ width: "5em" }} /> ft long</label>
          <label className="inline"><input type="number" step="any" min="0.5" value={width} onChange={(e) => setWidth(e.target.value)} style={{ width: "4.5em" }} /> ft wide</label>
          <input value={irrigation} onChange={(e) => setIrrigation(e.target.value)} placeholder="Irrigation (drip, overhead…)" />
          <button type="submit" className="primary">Create</button>
        </form>
      )}
      <div className="bed-grid">
        {beds.map((b) => (
          <BedChip key={b.id} bed={b} crops={props.cropsIn(b.id)} onClick={() => props.onEditBed(b)} />
        ))}
        {beds.length === 0 && <p className="muted small">No beds yet. Use “+ Beds” to lay out a run of them.</p>}
      </div>
    </div>
  );
}

function BedChip({ bed, crops, onClick }: { bed: Bed; crops: string[]; onClick: () => void }) {
  return (
    <button className={`bed-chip ${crops.length ? "planted" : ""}`} onClick={onClick} title="Edit bed">
      <strong>{bed.name}</strong>
      <span className="muted small">{bed.length_ft ? `${bed.length_ft} ft` : label(bed.kind)}</span>
      <span className="small">{crops.length ? crops.join(", ") : "Open"}</span>
    </button>
  );
}

function AddField({ onAdd }: { onAdd: (body: unknown) => void }) {
  const [name, setName] = useState("");
  const [acres, setAcres] = useState("");
  return (
    <section className="card">
      <h2>Add a field</h2>
      <form
        className="form compact"
        onSubmit={(e) => {
          e.preventDefault();
          onAdd({ name, area_acres: acres ? Number(acres) : null });
          setName("");
          setAcres("");
        }}
      >
        <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="North field, Home garden…" />
        <label className="inline"><input type="number" step="any" min="0" value={acres} onChange={(e) => setAcres(e.target.value)} style={{ width: "5em" }} /> acres</label>
        <button type="submit" className="primary">Add field</button>
      </form>
      <p className="muted small">
        Organize beds as field → block → bed. A block is a set of beds you manage together, like
        one crop family or irrigation zone.
      </p>
    </section>
  );
}

function AddBlock({ onAdd }: { onAdd: (name: string) => void }) {
  const [name, setName] = useState("");
  return (
    <form
      className="form compact"
      onSubmit={(e) => {
        e.preventDefault();
        onAdd(name);
        setName("");
      }}
    >
      <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="New block name (A, B, Zone 1…)" />
      <button type="submit">Add block</button>
    </form>
  );
}

function BedForm(props: {
  bed: Bed | null;
  blocks: (Block & { fieldName: string })[];
  onSave: (body: unknown) => void;
  onCancel: () => void;
  onDelete?: () => void;
}) {
  const b = props.bed;
  const [form, setForm] = useState(
    b
      ? {
          name: b.name, kind: b.kind as string, block_id: b.block_id?.toString() ?? "",
          length_ft: b.length_ft?.toString() ?? "", width_ft: b.width_ft?.toString() ?? "",
          location: b.location ?? "", irrigation: b.irrigation ?? "", soil_notes: b.soil_notes ?? "",
        }
      : EMPTY_BED,
  );
  const set = (k: keyof typeof EMPTY_BED) => (e: { target: { value: string } }) =>
    setForm({ ...form, [k]: e.target.value });

  function submit(e: FormEvent) {
    e.preventDefault();
    props.onSave({
      name: form.name,
      kind: form.kind,
      block_id: form.block_id ? Number(form.block_id) : null,
      length_ft: form.length_ft ? Number(form.length_ft) : null,
      width_ft: form.width_ft ? Number(form.width_ft) : null,
      location: form.location || null,
      irrigation: form.irrigation || null,
      soil_notes: form.soil_notes || null,
    });
  }

  return (
    <form onSubmit={submit} className="form">
      <label>Name<input required value={form.name} onChange={set("name")} placeholder="Bed 1" /></label>
      <label>
        Block
        <select value={form.block_id} onChange={set("block_id")}>
          <option value="">None</option>
          {props.blocks.map((bl) => (
            <option key={bl.id} value={bl.id}>{bl.fieldName} / {bl.name}</option>
          ))}
        </select>
      </label>
      <label>
        Type
        <select value={form.kind} onChange={set("kind")}>
          {KINDS.map((k) => <option key={k} value={k}>{label(k)}</option>)}
        </select>
      </label>
      <label>Length (ft)<input type="number" step="0.5" min="0" value={form.length_ft} onChange={set("length_ft")} /></label>
      <label>Width (ft)<input type="number" step="0.5" min="0" value={form.width_ft} onChange={set("width_ft")} /></label>
      <label>Location<input value={form.location} onChange={set("location")} /></label>
      <label>Irrigation<input value={form.irrigation} onChange={set("irrigation")} placeholder="Drip, soaker, hand…" /></label>
      <label className="wide">Soil notes<textarea value={form.soil_notes} onChange={set("soil_notes")} rows={2} /></label>
      <div className="actions">
        <button type="submit" className="primary">{b ? "Save" : "Add bed"}</button>
        {b && <button type="button" onClick={props.onCancel}>Cancel</button>}
        {props.onDelete && <button type="button" className="danger" onClick={props.onDelete}>Delete bed</button>}
      </div>
    </form>
  );
}
