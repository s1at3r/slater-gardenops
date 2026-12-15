import { useState, type FormEvent } from "react";
import {
  api, type Bed, type CareEvent, type CareKind, type CareSchedule, type CareTask, type Planting,
} from "../api";
import { fmtDate, label, useApi } from "../hooks";

const KINDS: CareKind[] = ["water", "fertilize", "amend", "pest", "prune", "weed", "harvest", "note"];
const UNITS: Record<string, string[]> = {
  water: ["gal", "min", "in"],
  fertilize: ["oz", "lb", "tbsp", "cup", "gal"],
  amend: ["cu ft", "lb", "bag"],
  harvest: ["lb", "oz", "count"],
};

export function Care() {
  const [days, setDays] = useState(30);
  const events = useApi<CareEvent[]>(`/api/care/events?days=${days}`);
  const tasks = useApi<CareTask[]>("/api/care/tasks");
  const beds = useApi<Bed[]>("/api/beds");
  const plantings = useApi<Planting[]>("/api/plantings?active_only=true");
  const bedName = (id: number | null) => beds.data?.find((b) => b.id === id)?.name;
  const plantingName = (id: number | null) => {
    const p = plantings.data?.find((x) => x.id === id);
    return p ? `${p.crop.name}${p.bed_name ? ` (${p.bed_name})` : ""}` : undefined;
  };

  return (
    <div className="stack">
      <LogForm beds={beds.data ?? []} plantings={plantings.data ?? []} onSaved={() => { void events.reload(); void tasks.reload(); }} />

      <section className="card">
        <h2>Schedules</h2>
        <ScheduleForm beds={beds.data ?? []} onSaved={() => void tasks.reload()} />
        <ul className="list">
          {tasks.data?.map((t) => (
            <li key={t.schedule.id}>
              <span className={`pill ${t.schedule.kind}`}>{label(t.schedule.kind)}</span>
              <span className="grow">
                {t.target} · every {t.schedule.every_days} days
                {t.schedule.product ? ` · ${t.schedule.product}` : ""}
                <span className="muted small"> · next {fmtDate(t.due_on)}</span>
                {t.overdue_days > 0 && <em className="warn"> · {t.overdue_days}d overdue</em>}
                {t.skipped_for_rain && <em className="info"> · rain expected</em>}
              </span>
              <button
                className="danger"
                onClick={async () => {
                  if (!confirm("Delete this schedule?")) return;
                  await api.del(`/api/care/schedules/${t.schedule.id}`);
                  await tasks.reload();
                }}
              >
                ✕
              </button>
            </li>
          ))}
          {tasks.data?.length === 0 && <li className="muted">No schedules yet.</li>}
        </ul>
      </section>

      <section className="card">
        <div className="row">
          <h2 className="grow">Care log</h2>
          <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
            <option value={365}>Last year</option>
          </select>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>When</th><th>What</th><th>Where</th><th>Amount</th><th>Product</th><th>Notes</th><th /></tr>
            </thead>
            <tbody>
              {events.data?.map((e) => (
                <tr key={e.id}>
                  <td className="nowrap">{fmtDate(e.occurred_at)}</td>
                  <td><span className={`pill ${e.kind}`}>{label(e.kind)}</span></td>
                  <td>{plantingName(e.planting_id) ?? bedName(e.bed_id) ?? <span className="muted">Garden</span>}</td>
                  <td>{e.amount != null ? `${e.amount} ${e.unit ?? ""}` : ""}</td>
                  <td>{e.product}{e.npk ? <span className="muted"> ({e.npk})</span> : null}</td>
                  <td className="small">{e.notes}</td>
                  <td>
                    <button
                      className="danger"
                      onClick={async () => {
                        await api.del(`/api/care/events/${e.id}`);
                        await events.reload();
                      }}
                    >
                      ✕
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {events.data?.length === 0 && <p className="muted">Nothing logged in this period.</p>}
        </div>
      </section>
    </div>
  );
}

function LogForm({ beds, plantings, onSaved }: { beds: Bed[]; plantings: Planting[]; onSaved: () => void }) {
  const [kind, setKind] = useState<CareKind>("water");
  const [target, setTarget] = useState("");
  const [amount, setAmount] = useState("");
  const [unit, setUnit] = useState("gal");
  const [product, setProduct] = useState("");
  const [npk, setNpk] = useState("");
  const [notes, setNotes] = useState("");
  const [when, setWhen] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const [type, id] = target.split(":");
    try {
      await api.post("/api/care/events", {
        kind,
        bed_id: type === "bed" ? Number(id) : null,
        planting_id: type === "planting" ? Number(id) : null,
        amount: amount ? Number(amount) : null,
        unit: amount ? unit : null,
        product: product || null,
        npk: npk || null,
        notes: notes || null,
        occurred_at: when ? new Date(when).toISOString() : null,
      });
      setAmount(""); setProduct(""); setNpk(""); setNotes(""); setWhen(""); setError(null);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const units = UNITS[kind] ?? [];
  return (
    <section className="card">
      <h2>Log care</h2>
      <form onSubmit={submit} className="form">
        <label>
          What
          <select value={kind} onChange={(e) => { const k = e.target.value as CareKind; setKind(k); setUnit(UNITS[k]?.[0] ?? ""); }}>
            {KINDS.map((k) => <option key={k} value={k}>{label(k)}</option>)}
          </select>
        </label>
        <label>
          Where
          <select value={target} onChange={(e) => setTarget(e.target.value)}>
            <option value="">Whole garden</option>
            <optgroup label="Beds">
              {beds.map((b) => <option key={b.id} value={`bed:${b.id}`}>{b.name}</option>)}
            </optgroup>
            <optgroup label="Plantings">
              {plantings.map((p) => (
                <option key={p.id} value={`planting:${p.id}`}>
                  {p.crop.name}{p.bed_name ? ` (${p.bed_name})` : ""}
                </option>
              ))}
            </optgroup>
          </select>
        </label>
        {units.length > 0 && (
          <>
            <label>Amount<input type="number" step="any" min="0" value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
            <label>
              Unit
              <select value={unit} onChange={(e) => setUnit(e.target.value)}>
                {units.map((u) => <option key={u}>{u}</option>)}
              </select>
            </label>
          </>
        )}
        {(kind === "fertilize" || kind === "amend" || kind === "pest") && (
          <label>Product<input value={product} onChange={(e) => setProduct(e.target.value)} placeholder="Fish emulsion, compost, neem…" /></label>
        )}
        {kind === "fertilize" && (
          <label>N-P-K<input value={npk} onChange={(e) => setNpk(e.target.value)} placeholder="5-1-1" pattern="\d+(\.\d+)?-\d+(\.\d+)?-\d+(\.\d+)?" /></label>
        )}
        <label>When (blank = now)<input type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} /></label>
        <label className="wide">Notes<input value={notes} onChange={(e) => setNotes(e.target.value)} /></label>
        <div className="actions"><button type="submit" className="primary">Log it</button></div>
      </form>
      {error && <p className="error">{error}</p>}
    </section>
  );
}

function ScheduleForm({ beds, onSaved }: { beds: Bed[]; onSaved: () => void }) {
  const [kind, setKind] = useState<CareKind>("water");
  const [bedId, setBedId] = useState("");
  const [every, setEvery] = useState("3");
  const [product, setProduct] = useState("");
  const [skipRain, setSkipRain] = useState(true);

  async function submit(e: FormEvent) {
    e.preventDefault();
    await api.post<CareSchedule>("/api/care/schedules", {
      kind,
      bed_id: bedId ? Number(bedId) : null,
      every_days: Number(every),
      product: product || null,
      skip_if_rain: skipRain,
    });
    setProduct("");
    onSaved();
  }

  return (
    <form onSubmit={submit} className="form compact">
      <select value={kind} onChange={(e) => setKind(e.target.value as CareKind)}>
        {KINDS.filter((k) => k !== "note" && k !== "harvest").map((k) => <option key={k} value={k}>{label(k)}</option>)}
      </select>
      <select value={bedId} onChange={(e) => setBedId(e.target.value)}>
        <option value="">Whole garden</option>
        {beds.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
      </select>
      <label className="inline">every <input type="number" min="1" value={every} onChange={(e) => setEvery(e.target.value)} style={{ width: "4.5em" }} /> days</label>
      {kind === "fertilize" && <input value={product} onChange={(e) => setProduct(e.target.value)} placeholder="Product" />}
      {kind === "water" && (
        <label className="check"><input type="checkbox" checked={skipRain} onChange={(e) => setSkipRain(e.target.checked)} /> Skip when rain is forecast</label>
      )}
      <button type="submit">Add schedule</button>
    </form>
  );
}
