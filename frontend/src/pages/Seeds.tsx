import { useState, type FormEvent } from "react";
import {
  api, type Crop, type LotState, type Planting, type SeedLot, type SeedLotDetail,
  type SeedSummaryRow, type SeedTxn, type SeedUnit,
} from "../api";
import { fmtDate, label, useApi } from "../hooks";

type Tab = "plan" | "register" | "log" | "labels";

const STATE_LABEL: Record<LotState, string> = {
  active: "Active", low: "Low", expiring: "Expiring", expired: "Expired",
  depleted: "Depleted", retired: "Retired",
};
const SUMMARY_LABEL: Record<SeedSummaryRow["status"], string> = {
  ok: "OK", reorder: "Reorder", short: "Short", no_stock: "No stock", unknown: "Unknown",
};
const TXN_LABEL: Record<SeedTxn["kind"], string> = {
  receive: "Received", sow: "Sown", adjust: "Adjusted", count: "Counted",
  germ_test: "Germ test", dispose: "Disposed",
};

const qty = (n: number | null | undefined, unit = "") =>
  n == null ? "—" : `${Number(n.toFixed(2)).toLocaleString()}${unit ? ` ${unit}` : ""}`;

export function Seeds() {
  const [tab, setTab] = useState<Tab>("plan");
  const [selected, setSelected] = useState<number | null>(null);
  const [showRetired, setShowRetired] = useState(false);
  const [receiving, setReceiving] = useState(false);
  const [scan, setScan] = useState("");
  const [scanError, setScanError] = useState<string | null>(null);

  const lots = useApi<SeedLot[]>(`/api/seeds/lots?include_retired=${showRetired}`);
  const summary = useApi<SeedSummaryRow[]>("/api/seeds/summary");
  const log = useApi<SeedTxn[]>(tab === "log" ? "/api/seeds/transactions?limit=200" : null);
  const crops = useApi<Crop[]>("/api/crops");

  const refresh = () => {
    void lots.reload();
    void summary.reload();
    if (tab === "log") void log.reload();
  };

  async function lookup(e: FormEvent) {
    e.preventDefault();
    try {
      const lot = await api.get<SeedLotDetail>(`/api/seeds/lots/by-tag/${encodeURIComponent(scan)}`);
      setSelected(lot.id);
      setScan("");
      setScanError(null);
    } catch (err) {
      setScanError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <div className="stack">
      <div className="row no-print">
        <form onSubmit={lookup} className="form compact grow" style={{ marginBottom: 0 }}>
          <input
            value={scan} onChange={(e) => setScan(e.target.value)}
            placeholder="Scan or type an asset tag (SEED-00012)" aria-label="Asset tag"
            style={{ minWidth: "18em" }}
          />
          <button type="submit">Find</button>
          {scanError && <span className="error small">{scanError}</span>}
        </form>
        <button className="primary" onClick={() => setReceiving(!receiving)}>
          {receiving ? "Close" : "+ Check in seed"}
        </button>
      </div>

      {receiving && (
        <ReceiveForm
          crops={crops.data ?? []}
          onDone={(lot) => {
            setReceiving(false);
            setSelected(lot.id);
            refresh();
          }}
        />
      )}

      {selected !== null && (
        <LotDetail
          lotId={selected}
          onClose={() => setSelected(null)}
          onChanged={refresh}
        />
      )}

      <div className="tabs no-print">
        {(["plan", "register", "log", "labels"] as Tab[]).map((t) => (
          <button key={t} className={tab === t ? "active" : ""} onClick={() => setTab(t)}>
            {{ plan: "Stock vs plan", register: "Asset register", log: "Audit log", labels: "Labels" }[t]}
          </button>
        ))}
      </div>

      {tab === "plan" && <PlanView rows={summary.data ?? []} />}
      {tab === "register" && (
        <section className="card">
          <div className="row">
            <h2 className="grow">Asset register</h2>
            <label className="check small">
              <input type="checkbox" checked={showRetired} onChange={(e) => setShowRetired(e.target.checked)} />
              Show retired
            </label>
          </div>
          <LotTable lots={lots.data ?? []} onSelect={setSelected} />
        </section>
      )}
      {tab === "log" && <AuditLog txns={log.data ?? []} onSelect={setSelected} />}
      {tab === "labels" && <Labels lots={(lots.data ?? []).filter((l) => !l.retired)} />}
    </div>
  );
}

// ---------- Stock vs plan ----------
function PlanView({ rows }: { rows: SeedSummaryRow[] }) {
  if (rows.length === 0)
    return (
      <section className="card">
        <p className="muted">No seed in inventory and nothing planned yet. Check in your first lot above.</p>
      </section>
    );
  return (
    <section className="card">
      <h2>Stock vs this season’s plan</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Crop</th><th>Status</th><th>Usable lots</th><th>Seeds on hand</th><th>Needed for planned sowings</th><th>Short by</th><th>Use first</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.crop_id}>
                <td><strong>{r.crop}</strong></td>
                <td><span className={`badge ${r.status}`}>{SUMMARY_LABEL[r.status]}</span></td>
                <td>{r.lots}</td>
                <td>{r.seeds_on_hand != null ? r.seeds_on_hand.toLocaleString() : "—"}</td>
                <td>{r.seeds_needed ? r.seeds_needed.toLocaleString() : "—"}</td>
                <td className={r.shortfall ? "warn" : ""}>{r.shortfall ? r.shortfall.toLocaleString() : "—"}</td>
                <td className="mono">{r.oldest_usable_tag ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        Needs come from planned plantings with bed-feet set. “Reorder” means stock left after
        planned sowings is below the crop’s minimum (Settings → Crop library). “Unknown” lots are
        weighed in grams or ounces without a seeds-per-gram figure.
      </p>
    </section>
  );
}

// ---------- Register ----------
function LotTable({ lots, onSelect }: { lots: SeedLot[]; onSelect: (id: number) => void }) {
  if (lots.length === 0) return <p className="muted">No seed lots yet.</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr><th>Tag</th><th>Crop</th><th>Vendor / lot</th><th>Packed for</th><th>Location</th><th>On hand</th><th>Germ.</th><th>State</th></tr>
        </thead>
        <tbody>
          {lots.map((l) => (
            <tr key={l.id} className="clickable" onClick={() => onSelect(l.id)}>
              <td className="mono">{l.asset_tag}</td>
              <td>
                <strong>{l.crop_name}</strong>
                {l.variety ? <span className="muted"> · {l.variety}</span> : null}
                {l.organic && <span className="tag">organic</span>}
                {l.saved_seed && <span className="tag">saved</span>}
              </td>
              <td>{[l.vendor, l.lot_number].filter(Boolean).join(" · ") || "—"}</td>
              <td>{l.packed_for_year ?? "—"}{l.expires_year ? <div className="muted small">good to {l.expires_year}</div> : null}</td>
              <td>{l.storage_location ?? "—"}</td>
              <td className="nowrap">
                {qty(l.on_hand, l.unit)}
                {l.unit !== "seeds" && l.seeds_on_hand != null && (
                  <div className="muted small">≈ {l.seeds_on_hand.toLocaleString()} seeds</div>
                )}
              </td>
              <td>{l.germination_pct != null ? `${l.germination_pct}%` : "—"}</td>
              <td><span className={`badge ${l.state}`}>{STATE_LABEL[l.state]}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AuditLog({ txns, onSelect }: { txns: SeedTxn[]; onSelect: (id: number) => void }) {
  return (
    <section className="card">
      <h2>Audit log</h2>
      <p className="muted small">
        Every change to stock, newest first. Entries are never edited; corrections are logged as
        adjustments or counts.
      </p>
      <div className="table-wrap">
        <table>
          <thead><tr><th>When</th><th>Tag</th><th>Event</th><th>Change</th><th>Note</th></tr></thead>
          <tbody>
            {txns.map((t) => (
              <tr key={t.id} className="clickable" onClick={() => onSelect(t.lot_id)}>
                <td className="nowrap">{fmtDate(t.occurred_at)}</td>
                <td className="mono">{t.asset_tag}</td>
                <td>{TXN_LABEL[t.kind]}</td>
                <td className={t.quantity < 0 ? "warn" : "ok"}>{t.quantity > 0 ? "+" : ""}{qty(t.quantity)}</td>
                <td className="small">{t.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

// ---------- Labels ----------
function Labels({ lots }: { lots: SeedLot[] }) {
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const chosen = lots.filter((l) => picked.has(l.id));
  const toggle = (id: number) => {
    const next = new Set(picked);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setPicked(next);
  };
  return (
    <section className="card">
      <div className="row no-print">
        <h2 className="grow">Asset labels</h2>
        <button onClick={() => setPicked(new Set(lots.map((l) => l.id)))}>Select all</button>
        <button onClick={() => setPicked(new Set())}>Clear</button>
        <button className="primary" disabled={chosen.length === 0} onClick={() => window.print()}>
          Print {chosen.length || ""} label{chosen.length === 1 ? "" : "s"}
        </button>
      </div>
      <div className="label-picker no-print">
        {lots.map((l) => (
          <label key={l.id} className="check small">
            <input type="checkbox" checked={picked.has(l.id)} onChange={() => toggle(l.id)} />
            <span className="mono">{l.asset_tag}</span> {l.crop_name}
          </label>
        ))}
      </div>
      <p className="muted small no-print">
        Labels print 3 across on letter paper (about 2⅝ × 1 in, like Avery 5160). Stick them on
        packets or storage bins, then type or scan the tag above to pull up the lot.
      </p>
      <div className="label-sheet print-only-area">
        {chosen.map((l) => (
          <div key={l.id} className="asset-label">
            <div className="asset-tag">{l.asset_tag}</div>
            <div className="asset-crop">{l.crop_name}{l.variety ? ` · ${l.variety}` : ""}</div>
            <div className="asset-meta">
              {[l.vendor, l.lot_number && `Lot ${l.lot_number}`, l.packed_for_year && `Packed ${l.packed_for_year}`]
                .filter(Boolean).join(" · ")}
            </div>
            <div className="asset-meta">
              {[l.storage_location, l.expires_year && `Good to ${l.expires_year}`].filter(Boolean).join(" · ")}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

// ---------- Check in ----------
function ReceiveForm({ crops, onDone }: { crops: Crop[]; onDone: (lot: SeedLotDetail) => void }) {
  const [f, setF] = useState({
    crop_id: "", quantity_received: "", unit: "seeds" as SeedUnit, seeds_per_gram: "",
    vendor: "", vendor_sku: "", lot_number: "", packed_for_year: String(new Date().getFullYear()),
    received_on: "", cost: "", storage_location: "", germination_pct: "", asset_tag: "",
    variety: "", notes: "", organic: false, treated: false, saved_seed: false,
  });
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const flag = (k: "organic" | "treated" | "saved_seed") => (e: { target: { checked: boolean } }) =>
    setF({ ...f, [k]: e.target.checked });
  const num = (v: string) => (v === "" ? null : Number(v));
  const str = (v: string) => (v.trim() === "" ? null : v.trim());

  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      const lot = await api.post<SeedLotDetail>("/api/seeds/lots", {
        crop_id: Number(f.crop_id),
        quantity_received: Number(f.quantity_received),
        unit: f.unit,
        seeds_per_gram: num(f.seeds_per_gram),
        vendor: str(f.vendor), vendor_sku: str(f.vendor_sku), lot_number: str(f.lot_number),
        packed_for_year: num(f.packed_for_year), received_on: str(f.received_on),
        cost: num(f.cost), storage_location: str(f.storage_location),
        germination_pct: num(f.germination_pct), asset_tag: str(f.asset_tag),
        variety: str(f.variety), notes: str(f.notes),
        organic: f.organic, treated: f.treated, saved_seed: f.saved_seed,
      });
      onDone(lot);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <section className="card">
      <h2>Check in seed</h2>
      <form onSubmit={submit} className="form">
        <label>
          Crop
          <select required value={f.crop_id} onChange={set("crop_id")}>
            <option value="">Choose…</option>
            {crops.map((c) => <option key={c.id} value={c.id}>{c.name}{c.variety ? ` (${c.variety})` : ""}</option>)}
          </select>
        </label>
        <label>Variety (if not in crop name)<input value={f.variety} onChange={set("variety")} /></label>
        <label>Quantity<input required type="number" step="any" min="0" value={f.quantity_received} onChange={set("quantity_received")} /></label>
        <label>
          Unit
          <select value={f.unit} onChange={set("unit")}>
            <option value="seeds">seeds</option><option value="g">grams</option>
            <option value="oz">ounces</option><option value="lb">pounds</option>
          </select>
        </label>
        {f.unit !== "seeds" && (
          <label>Seeds per gram<input type="number" step="any" min="0" value={f.seeds_per_gram} onChange={set("seeds_per_gram")} placeholder="From the catalog" /></label>
        )}
        <label>Vendor<input value={f.vendor} onChange={set("vendor")} placeholder="Johnny's, Baker Creek…" /></label>
        <label>Vendor SKU<input value={f.vendor_sku} onChange={set("vendor_sku")} /></label>
        <label>Lot number<input value={f.lot_number} onChange={set("lot_number")} /></label>
        <label>Packed for year<input type="number" min="1900" max="2200" value={f.packed_for_year} onChange={set("packed_for_year")} /></label>
        <label>Received on<input type="date" value={f.received_on} onChange={set("received_on")} /></label>
        <label>Cost ($)<input type="number" step="0.01" min="0" value={f.cost} onChange={set("cost")} /></label>
        <label>Storage location<input value={f.storage_location} onChange={set("storage_location")} placeholder="Fridge bin 2" /></label>
        <label>Germination % (packet)<input type="number" min="0" max="100" value={f.germination_pct} onChange={set("germination_pct")} /></label>
        <label>Asset tag (blank = auto)<input value={f.asset_tag} onChange={set("asset_tag")} placeholder="SEED-00001" /></label>
        <label className="check"><input type="checkbox" checked={f.organic} onChange={flag("organic")} /> Organic</label>
        <label className="check"><input type="checkbox" checked={f.treated} onChange={flag("treated")} /> Treated</label>
        <label className="check"><input type="checkbox" checked={f.saved_seed} onChange={flag("saved_seed")} /> Saved seed</label>
        <label className="wide">Notes<input value={f.notes} onChange={set("notes")} /></label>
        <div className="actions"><button type="submit" className="primary">Check in</button></div>
      </form>
      {error && <p className="error">{error}</p>}
    </section>
  );
}

// ---------- Lot detail ----------
type Action = "sow" | "adjust" | "dispose" | "count" | "germ" | null;

function LotDetail({ lotId, onClose, onChanged }: { lotId: number; onClose: () => void; onChanged: () => void }) {
  const lot = useApi<SeedLotDetail>(`/api/seeds/lots/${lotId}`);
  const plantings = useApi<Planting[]>("/api/plantings?active_only=true");
  const [action, setAction] = useState<Action>(null);
  const [amount, setAmount] = useState("");
  const [second, setSecond] = useState("");
  const [plantingId, setPlantingId] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (!lot.data) return lot.error ? <p className="error">{lot.error}</p> : null;
  const l = lot.data;
  const url = `/api/seeds/lots/${l.id}`;

  async function run(fn: () => Promise<unknown>) {
    try {
      await fn();
      setAction(null); setAmount(""); setSecond(""); setNote(""); setPlantingId(""); setError(null);
      await lot.reload();
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    const n = (v: string) => Number(v);
    if (action === "count") return run(() => api.post(`${url}/count`, { counted: n(amount), note: note || null }));
    if (action === "germ") return run(() => api.post(`${url}/germ-test`, { sown: n(amount), sprouted: n(second), note: note || null }));
    return run(() =>
      api.post(`${url}/transactions`, {
        kind: action, quantity: n(amount), note: note || null,
        planting_id: action === "sow" && plantingId ? Number(plantingId) : null,
      }),
    );
  }

  const cropPlantings = (plantings.data ?? []).filter((p) => p.crop_id === l.crop_id);

  return (
    <section className="card lot-detail">
      <div className="row">
        <h2 className="grow"><span className="mono">{l.asset_tag}</span> · {l.crop_name}</h2>
        <span className={`badge ${l.state}`}>{STATE_LABEL[l.state]}</span>
        <button onClick={onClose}>Close</button>
      </div>

      <div className="detail-grid">
        <div><span className="muted small">On hand</span><strong>{qty(l.on_hand, l.unit)}</strong>
          {l.unit !== "seeds" && <span className="muted small">{l.seeds_on_hand != null ? `≈ ${l.seeds_on_hand.toLocaleString()} seeds` : "set seeds/gram to convert"}</span>}
        </div>
        <div><span className="muted small">Location</span><strong>{l.storage_location ?? "—"}</strong></div>
        <div><span className="muted small">Vendor</span><strong>{l.vendor ?? "—"}</strong>
          <span className="muted small">{[l.vendor_sku, l.lot_number && `lot ${l.lot_number}`].filter(Boolean).join(" · ")}</span></div>
        <div><span className="muted small">Packed for / good to</span><strong>{l.packed_for_year ?? "—"} / {l.expires_year ?? "—"}</strong></div>
        <div><span className="muted small">Germination</span><strong>{l.germination_pct != null ? `${l.germination_pct}%` : "—"}</strong>
          <span className="muted small">{l.germ_tested_on ? `tested ${fmtDate(l.germ_tested_on)}` : "packet value"}</span></div>
        <div><span className="muted small">Cost</span><strong>{l.cost != null ? `$${l.cost.toFixed(2)}` : "—"}</strong></div>
      </div>

      {!l.retired && (
        <div className="actions wrap">
          <button onClick={() => setAction("sow")}>Use / sow</button>
          <button onClick={() => setAction("count")}>Physical count</button>
          <button onClick={() => setAction("germ")}>Germination test</button>
          <button onClick={() => setAction("adjust")}>Adjust</button>
          <button onClick={() => setAction("dispose")}>Dispose</button>
          <button
            className="danger"
            onClick={() => confirm(`Retire ${l.asset_tag}? Remaining stock is written off; history is kept.`) && run(() => api.post(`${url}/retire`, {}))}
          >
            Retire
          </button>
        </div>
      )}

      {action && (
        <form onSubmit={submit} className="form compact action-form">
          {action === "count" && <label className="inline">Counted <input required type="number" step="any" min="0" value={amount} onChange={(e) => setAmount(e.target.value)} style={{ width: "7em" }} /> {l.unit}</label>}
          {action === "germ" && (
            <>
              <label className="inline">Sown <input required type="number" min="1" value={amount} onChange={(e) => setAmount(e.target.value)} style={{ width: "5em" }} /></label>
              <label className="inline">Sprouted <input required type="number" min="0" value={second} onChange={(e) => setSecond(e.target.value)} style={{ width: "5em" }} /></label>
            </>
          )}
          {(action === "sow" || action === "dispose" || action === "adjust") && (
            <label className="inline">
              {action === "adjust" ? "Change (+/−)" : "Quantity"}{" "}
              <input required type="number" step="any" value={amount} onChange={(e) => setAmount(e.target.value)} style={{ width: "7em" }} /> {l.unit}
            </label>
          )}
          {action === "sow" && (
            <select value={plantingId} onChange={(e) => setPlantingId(e.target.value)}>
              <option value="">No planting</option>
              {cropPlantings.map((p) => <option key={p.id} value={p.id}>#{p.id} {p.bed_name ?? "unassigned"} · {label(p.status)}</option>)}
            </select>
          )}
          <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note (optional)" />
          <button type="submit" className="primary">Record</button>
          <button type="button" onClick={() => setAction(null)}>Cancel</button>
        </form>
      )}
      {error && <p className="error">{error}</p>}

      <h3>Ledger</h3>
      <div className="table-wrap">
        <table>
          <thead><tr><th>When</th><th>Event</th><th>Change</th><th>Note</th></tr></thead>
          <tbody>
            {l.transactions.map((t) => (
              <tr key={t.id}>
                <td className="nowrap">{fmtDate(t.occurred_at)}</td>
                <td>{TXN_LABEL[t.kind]}</td>
                <td className={t.quantity < 0 ? "warn" : "ok"}>{t.quantity > 0 ? "+" : ""}{qty(t.quantity, l.unit)}</td>
                <td className="small">{t.note}{t.planting_id ? ` (planting #${t.planting_id})` : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
