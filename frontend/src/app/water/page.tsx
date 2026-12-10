"use client";

import { useEffect, useMemo, useState } from "react";
import useSWR from "swr";
import { Metric } from "@/components/metric";
import { ProvenanceLine } from "@/components/provenance";
import { ErrorNote, Loading, NoRegion, PageTitle } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { Apr1PctBars, FlowClimatology, Hydrograph, SweCurves, VolumeBars } from "@/components/water-charts";
import { fetcher, qs, type FlowSite, type SnowRegion, type SnowSite, type StationCollection } from "@/lib/api";
import { useQueryParam } from "@/lib/hooks";
import { useAtlas } from "@/lib/store";
import { cn, fmt } from "@/lib/utils";

type Tab = "snow" | "flow";

export default function Water() {
  const { region, units, hydrated } = useAtlas();
  const qTab = useQueryParam("tab");
  const qSite = useQueryParam("site");
  const [tab, setTab] = useState<Tab>("snow");
  useEffect(() => { if (qTab === "flow" || qTab === "snow") setTab(qTab); }, [qTab]); // eslint-disable-line react-hooks/set-state-in-effect

  return (
    <div className="space-y-4">
      <PageTitle title="Water Resources"
        subtitle="Observed snowpack (USDA NRCS SNOTEL) and streamflow (USGS) for the selected state, county or watershed. Values are station observations; nothing is interpolated between sites."
        right={<div className="flex rounded-md border border-border p-0.5 text-xs">
          {(["snow", "flow"] as Tab[]).map((t) => (
            <button key={t} onClick={() => setTab(t)} className={cn("rounded px-3 py-1", tab === t ? "bg-accent/15 text-fg" : "text-muted hover:text-fg")}>
              {t === "snow" ? "Snowpack" : "Streamflow"}
            </button>
          ))}
        </div>} />
      {!hydrated ? <Loading label="Loading…" /> : !region ? <NoRegion /> : tab === "snow"
        ? <Snowpack regionId={region.id} units={units} initialSite={qSite} />
        : <Streamflow regionId={region.id} units={units} initialSite={qSite} />}
    </div>
  );
}

function useSites(regionId: number, network: "snotel" | "usgs") {
  return useSWR<StationCollection>(`/api/stations?${qs({ region_id: regionId, network })}`, fetcher, { revalidateOnFocus: false });
}

function Snowpack({ regionId, units, initialSite }: { regionId: number; units: string; initialSite: string | null }) {
  const { data: sites, error: se, isLoading: sl } = useSites(regionId, "snotel");
  const list = useMemo(() => (sites?.features ?? []).map((f) => f.properties).sort((a, b) => (b.elevation_m ?? 0) - (a.elevation_m ?? 0)), [sites]);
  const [site, setSite] = useState<string | null>(null);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- pick a default once the site list arrives
    setSite((cur) => (cur && (cur === initialSite || list.some((s) => s.id === cur)) ? cur : initialSite ?? list[0]?.id ?? null));
  }, [list, initialSite]);
  const small = list.length > 0 && list.length <= 40;
  const { data: basin, error: be } = useSWR<SnowRegion>(small ? `/api/water/snow/region/${regionId}?${qs({ units })}` : null, fetcher, { revalidateOnFocus: false });
  const { data: d, error, isLoading } = useSWR<SnowSite>(site ? `/api/water/snow/${site}?${qs({ units })}` : null, fetcher, { revalidateOnFocus: false });

  if (sl) return <Loading label="Finding SNOTEL sites in region…" />;
  if (se) return <ErrorNote error={se} />;
  if (!list.length && !initialSite) return <Card><CardBody className="text-xs text-muted">No active SNOTEL sites fall inside this region. SNOTEL sites are mostly in mid-to-high elevation mountain terrain; try a mountain county or watershed.</CardBody></Card>;
  const latestYear = d ? Object.keys(d.curves).sort().at(-1) : undefined;

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader title={`Basin snowpack · ${list.length} SNOTEL site${list.length === 1 ? "" : "s"}`}
          subtitle={small ? basin?.method : "Basin index is computed for regions with 40 sites or fewer. Select a county or HUC8 watershed for an index."}
          right={basin?.basin_index?.percent_of_median != null && <div className="text-right">
            <div className="tabular text-xl font-semibold">{fmt(basin.basin_index.percent_of_median, 0)}%</div>
            <div className="text-[10px] text-muted">of median · {basin.basin_index.n_sites} sites · {basin.date}</div></div>} />
        <CardBody className="p-0">
          {be && <div className="p-3"><ErrorNote error={be} /></div>}
          <div className="max-h-64 overflow-auto">
            <table className="w-full text-xs">
              <thead className="sticky top-0 bg-panel text-left text-[10px] uppercase tracking-wider text-muted">
                <tr><th className="px-4 py-1.5">Site</th><th>Elev ({units === "imperial" ? "ft" : "m"})</th><th>Record from</th>
                  {small && <><th className="text-right">SWE ({units === "imperial" ? "in" : "mm"})</th><th className="text-right">Median</th><th className="pr-4 text-right">% median</th></>}</tr>
              </thead>
              <tbody>
                {list.map((s) => { const b = basin?.sites.find((x) => x.id === s.id); return (
                  <tr key={s.id} onClick={() => setSite(s.id)} className={cn("cursor-pointer border-t border-border hover:bg-white/[0.03]", site === s.id && "bg-accent/10")}>
                    <td className="px-4 py-1.5">{s.name} <span className="text-muted">{s.id}</span></td>
                    <td className="tabular">{s.elevation_m == null ? "—" : fmt(units === "imperial" ? s.elevation_m * 3.28084 : s.elevation_m, 0)}</td>
                    <td className="tabular">{s.first_year ?? "—"}</td>
                    {small && <><td className="tabular text-right">{fmt(b?.swe)}</td><td className="tabular text-right">{fmt(b?.median)}</td>
                      <td className="tabular pr-4 text-right">{b?.pct_median == null ? <span className="text-muted">{b?.note ?? b?.error ?? "—"}</span> : `${fmt(b.pct_median, 0)}%`}</td></>}
                  </tr>); })}
              </tbody>
            </table>
          </div>
          {basin?.provenance && <div className="px-4 pb-3"><ProvenanceLine p={basin.provenance} /></div>}
        </CardBody>
      </Card>

      {isLoading && <Loading label="Retrieving SNOTEL daily record from NRCS AWDB…" />}
      {error && <ErrorNote error={error} />}
      {d && (
        <>
          <div className="flex items-center gap-2 text-xs text-muted">
            <span className="font-medium text-fg">{d.site.name}</span> {d.site.id} · {fmt(units === "imperial" ? d.site.elevation_m * 3.28084 : d.site.elevation_m, 0)} {units === "imperial" ? "ft" : "m"}
            <Badge tone="ok">observed</Badge>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric label={`Current SWE · ${d.latest?.date ?? "—"}`} value={fmt(d.latest?.swe)} units={d.units.length}
              sub={d.latest?.pct_median != null ? `${fmt(d.latest.pct_median, 0)}% of NRCS daily median` : "No NRCS median for this date"} p={d.provenance} />
            <Metric label="April 1 median SWE" value={fmt(d.apr1_median)} units={d.units.length} sub="NRCS-published median (normals period)" p={d.provenance} />
            <Metric label="Median annual peak SWE" value={fmt(d.peak_distribution.p50)} units={d.units.length}
              sub={`range ${fmt(d.peak_distribution.min)}–${fmt(d.peak_distribution.max)} · n=${d.peak_distribution.n} complete years · CV ${fmt(d.peak_distribution.cv, 2)}`} p={d.provenance} />
            <Metric label="April 1 SWE trend" value={d.apr1_trend ? `${d.apr1_trend.slope_per_decade >= 0 ? "+" : ""}${fmt(d.apr1_trend.slope_per_decade, 2)}` : "—"} units={d.apr1_trend ? `${d.units.length}/decade` : undefined}
              sub={d.apr1_trend ? `p=${fmt(d.apr1_trend.p_value, 2)} · n=${d.apr1_trend.n_years} · OLS, no autocorrelation correction` : "Fewer than 10 complete years"} p={d.provenance} />
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            <Card><CardHeader title="Water-year SWE accumulation" subtitle={`WY ${latestYear} and previous year against the NRCS daily median. Gaps are missing observations.`} />
              <CardBody><SweCurves d={d} /><ProvenanceLine p={d.provenance} units={d.units.length} /></CardBody></Card>
            <Card><CardHeader title="April 1 SWE, % of median" subtitle="April 1 is the conventional index date for spring runoff forecasting. Grey bars: incomplete water years." />
              <CardBody><Apr1PctBars d={d} /><ProvenanceLine p={d.provenance} /></CardBody></Card>
          </div>
        </>
      )}
    </div>
  );
}

function Streamflow({ regionId, units, initialSite }: { regionId: number; units: string; initialSite: string | null }) {
  const { data: sites, error: se, isLoading: sl } = useSites(regionId, "usgs");
  const list = useMemo(() => (sites?.features ?? []).map((f) => f.properties)
    .sort((a, b) => (b.drainage_area_mi2 ?? -1) - (a.drainage_area_mi2 ?? -1)), [sites]);
  const [site, setSite] = useState<string | null>(null);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- pick a default once the gauge list arrives
    setSite((cur) => (cur && (cur === initialSite || list.some((s) => s.id === cur)) ? cur : initialSite ?? list[0]?.id ?? null));
  }, [list, initialSite]);
  const { data: d, error, isLoading } = useSWR<FlowSite>(site ? `/api/water/flow/${site}?${qs({ units })}` : null, fetcher, { revalidateOnFocus: false });

  if (sl) return <Loading label="Finding USGS gauges in region…" />;
  if (se) return <ErrorNote error={se} />;
  if (!list.length && !initialSite) return <Card><CardBody className="text-xs text-muted">No active USGS discharge gauges fall inside this region.</CardBody></Card>;
  const complete = d?.annual.filter((r) => r.complete) ?? [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
        <span>{list.length} active discharge gauges, largest drainage first</span>
        <Select value={site ?? ""} onChange={(e) => setSite(e.target.value)} className="w-[28rem]">
          {list.map((s) => <option key={s.id} value={s.id}>{s.name} · {s.drainage_area_mi2 == null ? "area n/a" : `${fmt(units === "imperial" ? s.drainage_area_mi2 : s.drainage_area_mi2 * 2.58999, 0)} ${units === "imperial" ? "mi²" : "km²"}`}</option>)}
        </Select>
      </div>
      {isLoading && <Loading label="Retrieving USGS daily discharge (can take ~10 s for long records)…" />}
      {error && <ErrorNote error={error} />}
      {d && (
        <>
          <div className="rounded-md border border-warn/30 bg-warn/5 p-3 text-[11px] text-warn">
            Gauged flow reflects upstream reservoirs, diversions and return flows. It is not natural (unimpaired) runoff, and year-to-year changes
            cannot be attributed to precipitation alone. {d.n_provisional_days > 0 && `${d.n_provisional_days} recent days are USGS-provisional and subject to revision.`}
          </div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric label="Median water-year runoff" value={fmt(d.volume_distribution.p50, 0)} units={d.units.volume}
              sub={`n=${d.volume_distribution.n} complete years · CV ${fmt(d.volume_distribution.cv, 2)}`} p={d.provenance} />
            <Metric label="Driest / wettest year" value={`${fmt(d.volume_distribution.min, 0)} / ${fmt(d.volume_distribution.max, 0)}`} units={d.units.volume}
              sub={complete.length ? `${complete.reduce((a, b) => (b.volume < a.volume ? b : a)).water_year} / ${complete.reduce((a, b) => (b.volume > a.volume ? b : a)).water_year}` : undefined} p={d.provenance} />
            <Metric label="Runoff trend" value={d.volume_trend ? `${d.volume_trend.slope_per_decade >= 0 ? "+" : ""}${fmt(d.volume_trend.slope_per_decade, 0)}` : "—"} units={d.volume_trend ? `${d.units.volume}/decade` : undefined}
              sub={d.volume_trend ? `p=${fmt(d.volume_trend.p_value, 2)} · n=${d.volume_trend.n_years} · includes management changes` : "Fewer than 10 complete years"} p={d.provenance} />
            <Metric label="Drainage area" value={d.site.drainage_area_mi2 == null ? "—" : fmt(units === "imperial" ? d.site.drainage_area_mi2 : d.site.drainage_area_mi2 * 2.58999, 0)}
              units={units === "imperial" ? "mi²" : "km²"} sub={`${d.site.id} · record ${d.annual[0]?.water_year ?? "—"}–${d.annual.at(-1)?.water_year ?? "—"}`} p={d.provenance} />
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            <Card><CardHeader title="Daily hydrograph (log scale)" subtitle="Current and previous water year against the daily median of complete years." />
              <CardBody><Hydrograph d={d} /><ProvenanceLine p={d.provenance} units={d.units.flow} /></CardBody></Card>
            <Card><CardHeader title="Water-year runoff volume" subtitle="Sum of daily mean discharge, Oct–Sep. Grey: incomplete years (missing days not filled), excluded from statistics." />
              <CardBody><VolumeBars d={d} /><ProvenanceLine p={d.provenance} units={d.units.volume} /></CardBody></Card>
          </div>
          <Card><CardHeader title="Monthly flow climatology" subtitle="Median and 10th–90th percentile of monthly mean discharge; months need at least 25 days of record." />
            <CardBody><FlowClimatology d={d} /><ProvenanceLine p={d.provenance} units={d.units.flow} /></CardBody></Card>
        </>
      )}
    </div>
  );
}
