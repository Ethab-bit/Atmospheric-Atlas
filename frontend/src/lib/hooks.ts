"use client";

import useSWR from "swr";
import { fetcher, qs, type MonthlySeries, type Normals, type RegionRef, type Summary } from "./api";
import { useAtlas } from "./store";

const supportsSeries = (r: RegionRef | null) => !!r && (r.kind === "state" || r.kind === "county");

export function useSummary(regionOverride?: RegionRef | null) {
  const atlas = useAtlas();
  const region = regionOverride === undefined ? atlas.region : regionOverride;
  const { range, units } = atlas;
  const key = atlas.hydrated && supportsSeries(region) ? `/api/climate/${region!.id}/summary?${qs({ start: range.start, end: range.end, units })}` : null;
  return useSWR<Summary>(key, fetcher, { revalidateOnFocus: false });
}

export function useNormals(regionOverride?: RegionRef | null) {
  const atlas = useAtlas();
  const region = regionOverride === undefined ? atlas.region : regionOverride;
  const { units } = atlas;
  return useSWR<Normals>(region ? `/api/climate/${region.id}/normals?${qs({ units })}` : null, fetcher, { revalidateOnFocus: false });
}

export function useMonthly(variables: string, regionOverride?: RegionRef | null) {
  const atlas = useAtlas();
  const region = regionOverride === undefined ? atlas.region : regionOverride;
  const { range, units } = atlas;
  const key = atlas.hydrated && supportsSeries(region) ? `/api/climate/${region!.id}/monthly?${qs({ variables, start: range.start, end: range.end, units })}` : null;
  return useSWR<{ series: MonthlySeries[] }>(key, fetcher, { revalidateOnFocus: false });
}

export { supportsSeries };

import { useEffect, useState } from "react";

/** Read a query-string parameter on the client without requiring a Suspense boundary. */
export function useQueryParam(name: string): string | null {
  const [v, setV] = useState<string | null>(null);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- read URL once after mount
    setV(new URLSearchParams(window.location.search).get(name));
  }, [name]);
  return v;
}
