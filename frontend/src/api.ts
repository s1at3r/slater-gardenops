// Typed client for the GardenOps API. Shapes mirror backend/app/schemas.py.

export type BedKind = "raised" | "in_ground" | "container" | "greenhouse" | "orchard";
export type CareKind =
  | "water" | "fertilize" | "amend" | "pest" | "prune" | "weed" | "harvest" | "note";
export type PlantingStatus =
  | "planned" | "started" | "transplanted" | "sown" | "growing" | "harvesting" | "done" | "failed";

export interface Profile {
  id: number;
  name: string;
  latitude: number | null;
  longitude: number | null;
  timezone: string;
  usda_zone: string | null;
  last_spring_frost: string | null;
  first_fall_frost: string | null;
  units: "imperial" | "metric";
  greenhouse_min_temp_c: number;
  greenhouse_max_temp_c: number;
  greenhouse_max_humidity_pct: number;
}

export interface Block {
  id: number;
  field_id: number;
  name: string;
  notes: string | null;
  bed_count: number;
  bed_feet: number;
  bed_feet_in_use: number;
}

export interface FarmField {
  id: number;
  name: string;
  area_acres: number | null;
  notes: string | null;
  blocks: Block[];
  bed_count: number;
  bed_feet: number;
  bed_feet_in_use: number;
}

export interface Bed {
  id: number;
  name: string;
  block_id: number | null;
  block_name: string | null;
  field_id: number | null;
  field_name: string | null;
  kind: BedKind;
  length_ft: number | null;
  width_ft: number | null;
  location: string | null;
  soil_notes: string | null;
  irrigation: string | null;
  area_sqft: number | null;
}

export interface Crop {
  id: number;
  name: string;
  variety: string | null;
  family: string | null;
  sow_method: "direct" | "transplant";
  days_to_maturity: number;
  start_indoors_weeks_before_frost: number | null;
  plant_out_weeks_from_frost: number;
  spacing_in: number | null;
  water_in_per_week: number | null;
  frost_tolerant: boolean;
  notes: string | null;
  rows_per_bed: number | null;
  germination_pct: number | null;
  min_soil_temp_c: number | null;
  gdd_base_c: number | null;
  gdd_to_maturity: number | null;
  seed_life_years: number | null;
  min_stock_seeds: number | null;
}

export interface Planting {
  id: number;
  crop_id: number;
  bed_id: number | null;
  bed_name: string | null;
  season: number;
  quantity: number | null;
  status: PlantingStatus;
  start_indoors_date: string | null;
  plant_out_date: string | null;
  expected_harvest_date: string | null;
  notes: string | null;
  bed_feet: number | null;
  rows: number | null;
  plants: number | null;
  seeds_or_cells: number | null;
  crop: Crop;
}

export interface CareEvent {
  id: number;
  kind: CareKind;
  occurred_at: string;
  bed_id: number | null;
  planting_id: number | null;
  amount: number | null;
  unit: string | null;
  product: string | null;
  npk: string | null;
  notes: string | null;
}

export interface CareSchedule {
  id: number;
  kind: CareKind;
  bed_id: number | null;
  planting_id: number | null;
  every_days: number;
  product: string | null;
  skip_if_rain: boolean;
  active: boolean;
  notes: string | null;
}

export interface CareTask {
  schedule: CareSchedule;
  target: string;
  last_done: string | null;
  due_on: string;
  overdue_days: number;
  skipped_for_rain: boolean;
}

export interface WeatherDay {
  day: string;
  temp_max: number;
  temp_min: number;
  precipitation: number;
  precipitation_probability: number | null;
  et0: number | null;
  weather_code: number | null;
}

export interface Weather {
  units: "imperial" | "metric";
  fetched_at: string;
  current_temp: number | null;
  current_humidity: number | null;
  days: WeatherDay[];
  frost_alert_dates: string[];
  rain_next_3_days: number;
  watering_advice: string;
}

export interface Sensor {
  id: number;
  key: string;
  name: string;
  location: string | null;
  bed_id: number | null;
}

export interface Reading {
  id: number;
  sensor_id: number;
  recorded_at: string;
  temperature_c: number | null;
  humidity_pct: number | null;
  soil_moisture_pct: number | null;
  light_lux: number | null;
}

export interface SensorStatus {
  sensor: Sensor;
  latest: Reading | null;
  alerts: string[];
  stale: boolean;
}

export interface UpcomingItem {
  date: string;
  action: string;
  crop: string;
  bed: string | null;
  planting_id: number;
}

export interface SprayWindow {
  start: string;
  end: string;
  hours: number;
  max_wind: number | null;
}

export interface DiseaseRisk {
  disease: string;
  level: "watch" | "elevated" | "high";
  reason: string;
  crops: string;
}

export interface FieldConditions {
  units: "imperial" | "metric";
  temp_unit: string;
  wind_unit: string;
  soil_temp_now: number | null;
  soil: { day: string; temp: number | null; observed: boolean }[];
  sow_readiness: {
    crop_id: number;
    crop: string;
    min_soil_temp: number;
    status: "ready" | "soon" | "too_cold" | "unknown";
  }[];
  gdd_base: number;
  gdd_season_total: number;
  gdd_season_start: string;
  gdd_daily: { day: string; gdd: number; observed: boolean }[];
  plantings: {
    planting_id: number;
    crop: string;
    bed: string | null;
    planted: string;
    gdd: number;
    gdd_target: number | null;
    percent: number | null;
    history_complete: boolean;
  }[];
  disease: { day: string; wet_hours: number; risks: DiseaseRisk[] }[];
  spray_windows: SprayWindow[];
  history_days: number;
}

export interface FieldSummary {
  soil_temp_now: number | null;
  temp_unit: string;
  next_spray_window: SprayWindow | null;
  disease_alerts: string[];
  sow_ready: string[];
}

export type SeedUnit = "seeds" | "g" | "oz" | "lb";
export type LotState = "active" | "low" | "expiring" | "expired" | "depleted" | "retired";

export interface SeedTxn {
  id: number;
  lot_id: number;
  kind: "receive" | "sow" | "adjust" | "count" | "germ_test" | "dispose";
  quantity: number;
  occurred_at: string;
  planting_id: number | null;
  note: string | null;
  asset_tag: string | null;
}

export interface SeedLot {
  id: number;
  asset_tag: string;
  crop_id: number;
  crop_name: string;
  variety: string | null;
  vendor: string | null;
  vendor_sku: string | null;
  lot_number: string | null;
  packed_for_year: number | null;
  received_on: string | null;
  unit: SeedUnit;
  seeds_per_gram: number | null;
  cost: number | null;
  organic: boolean;
  treated: boolean;
  saved_seed: boolean;
  storage_location: string | null;
  germination_pct: number | null;
  germ_tested_on: string | null;
  retired: boolean;
  notes: string | null;
  on_hand: number;
  seeds_on_hand: number | null;
  state: LotState;
  expires_year: number | null;
}

export interface SeedLotDetail extends SeedLot {
  transactions: SeedTxn[];
}

export interface SeedSummaryRow {
  crop_id: number;
  crop: string;
  lots: number;
  seeds_on_hand: number | null;
  seeds_needed: number;
  shortfall: number;
  min_stock_seeds: number | null;
  status: "ok" | "reorder" | "short" | "no_stock" | "unknown";
  oldest_usable_tag: string | null;
}

export interface SowFromInventory {
  planting_id: number;
  seeds_needed: number;
  seeds_issued: number;
  transactions: SeedTxn[];
  shortfall: number;
}

export interface Harvest {
  id: number;
  crop_id: number;
  crop_name: string;
  planting_id: number | null;
  bed_id: number | null;
  bed_name: string | null;
  harvested_on: string;
  quantity: number;
  unit: string;
  grade: "a" | "b" | "seconds" | "cull";
  destination: string | null;
  price_per_unit: number | null;
  revenue: number | null;
  notes: string | null;
}

export interface HarvestSummary {
  season: number;
  revenue: number;
  harvests: number;
  by_crop: {
    crop_id: number;
    crop: string;
    totals: Record<string, number>;
    revenue: number;
    bed_feet: number;
    revenue_per_bed_foot: number | null;
    yield_per_bed_foot: Record<string, number>;
    harvests: number;
    cull_pct: number | null;
  }[];
  by_destination: Record<string, number>;
}

export interface Dashboard {
  garden_name: string;
  bed_count: number;
  active_plantings: number;
  upcoming: UpcomingItem[];
  tasks_due: CareTask[];
  greenhouse: SensorStatus[];
  days_to_last_frost: number | null;
  field: FieldSummary | null;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export const api = {
  get: <T,>(path: string) => request<T>("GET", path),
  post: <T,>(path: string, body: unknown) => request<T>("POST", path, body),
  put: <T,>(path: string, body: unknown) => request<T>("PUT", path, body),
  patch: <T,>(path: string, body: unknown) => request<T>("PATCH", path, body),
  del: (path: string) => request<void>("DELETE", path),
};
