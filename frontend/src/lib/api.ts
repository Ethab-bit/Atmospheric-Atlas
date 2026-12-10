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
  kind: "state" | "county" | "custom";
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
