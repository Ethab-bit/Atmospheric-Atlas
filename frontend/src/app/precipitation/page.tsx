"use client";

import { useEffect, useMemo, useState } from "react";
import useSWR from "swr";
import type { EChartsOption } from "echarts";
import { axisStyle, baseOption, EChart } from "@/components/echart";
import { ProvenanceLine } from "@/components/provenance";
import { ErrorNote, Loading, NoRegion, PageTitle } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { fetcher, qs, type Provenance } from "@/lib/api";
import { useQueryParam } from "@/lib/hooks";
import { useAtlas } from "@/lib/store";
import { fmt, unitLabel } from "@/lib/utils";

interface StFeature { properties: { id: string; name: string; elevation_m: number | null; first_year: number; last_year: number; elements: string[] } }
interface StationData {
  station: { id: string; name: string; elevation_m: number | null };
  series: Record<string, { units: string; data: { date: string; value: number; missing_days: number | null }[]; annual_complete_years: { year: number; value: number }[] | null }>;
  provenance: Provenance;
}

export default function Precipitation() {
  const { region, units, range } = useAtlas();
  const qp = useQueryParam("station");
  const [minYears, setMinYears] = useState(30);
  const [filter, setFilter] = useState("");
  const [station, setStation] = useState<string | null>(null);
  useEffect(() => { if (qp) setStation(qp); }, [qp]); // eslint-disable-line react-hooks/set-state-in-effect
  const { data: fc, isLoading: sl } = useSWR<{ features: StFeature[]; count: number }>(
    region ? `/api/stations?${qs({ region_id: region.id, network: "ghcnd", min_years: minYears, active_since: 2020 })}` : null, fetcher);
  const { data: sd, error, isLoading } = useSWR<StationData>(station ? `/api/stations/${station}/monthly?${qs({ units })}` : null, fetcher);
  const rows = useMemo(() => (fc?.features ?? []).filter((f) => f.properties.name.toLowerCase().includes(filter.toLowerCase()))
    .sort((a, b) => (b.properties.last_year - b.properties.first_year) - (a.properties.last_year - a.properties.first_year)), [fc, filter]);

  const inWindow = (d: string) => d >= range.start && d <= range.end;
  const snow = sd?.series.SNOW, prcp = sd?.series.PRCP;
  const monthlyOpt: EChartsOption | null = prcp ? {
    ...baseOption(),
    legend: { ...(baseOption().legend as object) },
    xAxis: { type: "category", data: prcp.data.filter((d) => inWindow(d.date)).map((d) => d.date), ...axisStyle },
    yAxis: { type: "value", name: unitLabel(prcp.units), ...axisStyle },
    series: [
      { type: "bar", name: "Precipitation (liquid equiv.)", data: prcp.data.filter((d) => inWindow(d.date)).map((d) => ({ value: d.value, itemStyle: { color: d.missing_days ? "#33415c" : "#5b8def" } })) },
      ...(snow ? [{ type: "line" as const, name: "Snowfall", showSymbol: false, color: "#c9d6ea",
        data: prcp.data.filter((d) => inWindow(d.date)).map((d) => snow.data.find((s) => s.date === d.date)?.value ?? null) }] : []),
    ],
    dataZoom: [{ type: "inside" }],
  } : null;
  const annualSnow: EChartsOption | null = snow?.annual_complete_years?.length ? {
    ...baseOption(),
    xAxis: { type: "category", data: snow.annual_complete_years.map((r) => r.year), ...axisStyle },
    yAxis: { type: "value", name: unitLabel(snow.units), ...axisStyle },
    series: [{ type: "bar", name: "Calendar-year snowfall", color: "#c9d6ea", data: snow.annual_complete_years.map((r) => Number(r.value.toFixed(1))) }],
  } : null;

  return (
    <div className="space-y-4">
      <PageTitle title="Precipitation" subtitle="Point observations from GHCN-Daily stations (NOAA Global Summary of the Month). Area-average precipitation is under Historical Analysis." />
      {!region ? <NoRegion /> : (
        <div className="grid gap-4 xl:grid-cols-[380px_1fr]">
          <Card>
            <CardHeader title={`Stations in ${region.name}`} subtitle={fc ? `${fc.count} with ≥${minYears}-yr record, active since 2020` : undefined} />
            <CardBody className="space-y-2">
              <div className="flex gap-2">
                <Input placeholder="Filter by name" value={filter} onChange={(e) => setFilter(e.target.value)} />
                <select value={minYears} onChange={(e) => setMinYears(Number(e.target.value))} className="h-8 rounded-md border border-border-strong bg-bg px-2 text-xs">
                  {[0, 10, 30, 50, 80].map((n) => <option key={n} value={n}>≥{n} yr</option>)}
                </select>
              </div>
              {sl && <Loading label="Querying stations…" />}
              <div className="max-h-[560px] overflow-y-auto">
                {rows.map((f) => (
                  <button key={f.properties.id} onClick={() => setStation(f.properties.id)}
                    className={`flex w-full items-center justify-between rounded px-2 py-1.5 text-left text-xs hover:bg-panel-2 ${station === f.properties.id ? "bg-accent-soft" : ""}`}>
                    <span><span className="block">{f.properties.name}</span><span className="text-[10px] text-muted">{f.properties.id} · {f.properties.elevation_m ? `${Math.round(f.properties.elevation_m)} m` : "elev. n/a"}</span></span>
                    <span className="text-right text-[10px] text-muted">{f.properties.first_year}–{f.properties.last_year}<br />{f.properties.elements.includes("SNOW") ? "PRCP+SNOW" : "PRCP"}</span>
                  </button>
                ))}
              </div>
            </CardBody>
          </Card>
          <div className="space-y-4">
            {!station && <div className="rounded-lg border border-dashed border-border-strong p-6 text-xs text-muted">Choose a station to load its monthly record.</div>}
            {isLoading && <Loading label="Retrieving station record from NCEI…" />}
            {error && <ErrorNote error={error} />}
            {sd && monthlyOpt && (
              <Card>
                <CardHeader title={`${sd.station.name} (${sd.station.id})`} subtitle={`Monthly totals in the selected window, ${range.start} to ${range.end}. Grey bars: month has missing days (not a complete total).`}
                  right={<Badge tone="ok">observed · point</Badge>} />
                <CardBody><EChart option={monthlyOpt} height={280} /><ProvenanceLine p={sd.provenance} units={unitLabel(prcp!.units)} /></CardBody>
              </Card>
            )}
            {sd && annualSnow && (
              <Card>
                <CardHeader title="Annual snowfall (complete calendar years only)" subtitle={`Mean ${fmt(snow!.annual_complete_years!.reduce((a, r) => a + r.value, 0) / snow!.annual_complete_years!.length)} ${unitLabel(snow!.units)} over ${snow!.annual_complete_years!.length} complete years. Water-year totals are planned.`} />
                <CardBody><EChart option={annualSnow} height={220} /><ProvenanceLine p={sd.provenance} /></CardBody>
              </Card>
            )}
            {sd && !snow && <div className="text-xs text-muted">This station does not report snowfall.</div>}
          </div>
        </div>
      )}
    </div>
  );
}
