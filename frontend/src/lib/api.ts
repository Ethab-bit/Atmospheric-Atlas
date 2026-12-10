export type UnitSystem = "metric" | "imperial";

export interface Provenance {
  source_id: string;
  source_name: string;
  data_type: string;
  url: string;
  dataset_version: string;
  retrieved_at: string;
  original_units: string;
  output_units: string;
  spatial_resolution: string;
  temporal_resolution: string;
  processing: string[];
  limitations: string[];
  citation: string;
}

export interface RegionRef {
  id: number;
  kind: "state" | "county" | "huc8" | "huc10" | "custom";
  code: string;
  name: string;
  state?: string | null;
  area_km2?: number | null;
}

export interface Distribution {
  n: number; mean?: number; std?: number | null; cv?: number | null; min?: number; max?: number;
  p10?: number; p25?: number; p50?: number; p75?: number; p90?: number;
}

export interface Trend { slope_per_decade: number; p_value: number; r_squared: number; n_years: number; method: string }

export interface AnnualBlock {
  units: string;
  distribution: Distribution;
  trend: Trend | null;
  by_year: { year: number; value: number; complete: boolean; n_months: number }[];
  provenance: Provenance;
}

export interface Coverage { expected_months: number; available_months: number; n_missing: number; fraction: number; missing_months: string[] }

export interface Summary {
  region: RegionRef;
  period: { start: string; end: string };
  unit_system: UnitSystem;
  annual_precipitation: AnnualBlock;
  annual_temperature: AnnualBlock;
  monthly_precipitation_climatology: { units: string; months: (Distribution & { month: number })[]; provenance: Provenance };
  seasonal_precipitation: { units: string; method: string; seasons: Record<string, { mean_total: number | null; share: number | null; n_seasons: number }>; provenance: Provenance };
  drought: {
    n_months: number; fraction_moderate_or_worse: number; fraction_severe_or_worse: number;
    classes: Record<string, number>; severe_episodes: { start: string; months: number }[]; method: string; provenance: Provenance;
  };
  coverage: Record<string, Coverage>;
}

export interface MonthlySeries {
  variable: string; label: string; units: string; start: string; end: string;
  data: { date: string; value: number }[]; coverage: Coverage; provenance: Provenance;
}

export interface Normals {
  region: RegionRef; period: string; unit_system: UnitSystem;
  annual_ppt: { value: number | null; n_cells: number; units: string; min: number | null; max: number | null };
  annual_tmean: { value: number | null; n_cells: number; units: string; min: number | null; max: number | null };
  monthly: { ppt: { month: number; value: number | null }[]; tmean: { month: number; value: number | null }[] };
  units: { ppt: string; tmean: string };
  provenance: Provenance;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { ...init, headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) } });
  if (!r.ok) {
    let msg = r.statusText;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j);
    } catch {}
    throw new ApiError(r.status, msg);
  }
  if (r.status === 204) return undefined as T;
  return r.json();
}

export const fetcher = <T,>(p: string) => api<T>(p);

export function qs(params: Record<string, string | number | undefined | null>) {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") u.set(k, String(v));
  return u.toString();
}

// ---- Phase 2: water resources ----
export interface WaterUnits { length: string; flow: string; volume: string }

export interface StationFeature {
  type: "Feature"; geometry: { type: "Point"; coordinates: [number, number] };
  properties: { id: string; network: string; name: string; state: string; elevation_m: number | null; first_year: number | null;
    last_year: number | null; huc12?: string; county?: string; drainage_area_mi2?: number | null };
}
export interface StationCollection { type: "FeatureCollection"; features: StationFeature[]; count: number }

export interface SnowSite {
  site: { id: string; name: string; state: string; lat: number; lon: number; elevation_m: number; huc12?: string };
  unit_system: UnitSystem; units: WaterUnits;
  latest: { date: string; swe: number | null; median: number | null; pct_median: number | null } | null;
  apr1_median: number | null;
  peak_distribution: Distribution;
  apr1_trend: Trend | null;
  by_year: { water_year: number; peak: number | null; peak_date: string | null; apr1: number | null; apr1_pct_median: number | null;
    meltout_date: string | null; coverage: number; complete: boolean }[];
  curves: Record<string, { day: number; date: string; swe: number | null }[]>;
  median_curve: { day: number; swe: number | null }[];
  water_year_precip: { water_year: number; total: number | null }[];
  provenance: Provenance;
}

export interface SnowRegion {
  region: { id: number; name: string }; date?: string; n_sites: number; note?: string; units?: WaterUnits;
  basin_index?: { percent_of_median: number | null; n_sites: number };
  sites: { id: string; name: string; elevation_m: number | null; swe?: number | null; median?: number | null; pct_median?: number | null; note?: string; error?: string }[];
  method?: string; provenance?: Provenance | null;
}

export interface FlowSite {
  site: { id: string; name: string; state: string; lat: number; lon: number; drainage_area_mi2: number | null; first_year: number | null; last_year: number | null };
  unit_system: UnitSystem; units: WaterUnits; n_provisional_days: number;
  annual: { water_year: number; volume: number; mean_flow: number; peak_flow: number; peak_date: string; coverage: number; complete: boolean }[];
  volume_distribution: Distribution; volume_trend: Trend | null;
  monthly_climatology: { month: number; n: number; mean: number | null; p10: number | null; p50: number | null; p90: number | null }[];
  hydrographs: Record<string, { date: string; q: number | null }[]>;
  median_by_day: { day: number; q: number | null }[];
  provenance: Provenance;
}

export interface TCMember { kind: "snotel" | "usgs" | "region"; id: string; label?: string }
export interface TargetControl {
  metric: string; metric_label: string; months: number[]; unit_system: UnitSystem; units: string; n_years: number; years: number[];
  target_mean: number; control_mean: number; pearson_r: number; r_squared: number; p_value: number; slope: number; intercept: number;
  residual_sd: number; residual_sd_pct_of_target_mean: number; ratio_mean: number; ratio_cv: number;
  detectable_change_fraction: Record<string, number>; alpha: number; power: number; method: string;
  series: { year: number; target: number; control: number; ratio: number | null; residual: number }[];
  member_years: { target: Record<string, number>; control: Record<string, number> };
  scope_note: string; provenance: Provenance[];
}
