"use client";

import Link from "next/link";
import useSWR from "swr";
import { AtlasMap } from "@/components/atlas-map";
import { MonthlyClimatology, SeasonalBars } from "@/components/charts";
import { Metric } from "@/components/metric";
import { ProvenanceLine } from "@/components/provenance";
import { ErrorNote, Loading, NoRegion } from "@/components/states";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { fetcher } from "@/lib/api";
import { supportsSeries, useNormals, useSummary } from "@/lib/hooks";
import { useAtlas } from "@/lib/store";
import { fmt, pct, unitLabel } from "@/lib/utils";

interface ProjectRow { id: number; name: string; description: string; regions: { name: string }[]; n_items: number; updated_at: string }

export default function Overview() {
  const { region, recent, setRegion } = useAtlas();
  const { data: s, error, isLoading } = useSummary();
  const { data: n } = useNormals();
  const { data: projects } = useSWR<ProjectRow[]>("/api/projects", fetcher);
  const period = s ? `${s.period.start} to ${s.period.end}` : undefined;
  const ap = s?.annual_precipitation, at = s?.annual_temperature;

  return (
    <div className="space-y-4">
      <div className="grid gap-4 xl:grid-cols-[1.35fr_1fr]">
        <AtlasMap height={430} compact />
        <div className="grid grid-cols-2 content-start gap-3">
          {!region && <div className="col-span-2"><NoRegion /></div>}
          {region && !supportsSeries(region) && (
            <div className="col-span-2 rounded-md border border-border p-3 text-xs text-muted">
              Custom polygon selected. Time series (nClimDiv) exist only for states and counties; this region shows PRISM 1991–2020 normals below.
            </div>
          )}
          {isLoading && <div className="col-span-2"><Loading /></div>}
          {error && <div className="col-span-2"><ErrorNote error={error} /></div>}
          {ap && at && (
            <>
              <Metric label="Annual precipitation (mean)" value={fmt(ap.distribution.mean, 1)} units={unitLabel(ap.units)} p={ap.provenance} period={period}
                sub={<>P10–P90 {fmt(ap.distribution.p10)}–{fmt(ap.distribution.p90)} · CV {pct(ap.distribution.cv)} · {ap.distribution.n} complete yrs</>} />
              <Metric label="Average temperature" value={fmt(at.distribution.mean, 1)} units={unitLabel(at.units)} p={at.provenance} period={period}
                sub={at.trend ? <>Trend {at.trend.slope_per_decade > 0 ? "+" : ""}{fmt(at.trend.slope_per_decade, 2)} {unitLabel(at.units)}/decade (p={fmt(at.trend.p_value, 2)})</> : "Trend needs ≥10 complete years"} />
              <Metric label="Severe drought frequency" value={pct(s!.drought.fraction_severe_or_worse)} units="of months"
                sub={<>PDSI ≤ −3 · moderate or worse {pct(s!.drought.fraction_moderate_or_worse)}</>} p={s!.drought.provenance} period={period} />
              <Metric label="Annual snowfall" value="Station only" sub={<>No areal snowfall product is integrated. See <Link href="/precipitation" className="text-accent">station observations</Link>.</>} />
            </>
          )}
          {n && (
            <Card className="col-span-2 p-3.5">
              <div className="text-[10px] font-semibold uppercase tracking-[0.08em] text-muted">1991–2020 normals (area average)</div>
              <div className="mt-1.5 flex flex-wrap gap-6 text-sm">
                <span><span className="tabular text-xl font-semibold">{fmt(n.annual_ppt.value)}</span> <span className="text-xs text-muted">{unitLabel(n.units.ppt)} precipitation</span></span>
                <span><span className="tabular text-xl font-semibold">{fmt(n.annual_tmean.value)}</span> <span className="text-xs text-muted">{unitLabel(n.units.tmean)} mean temp.</span></span>
              </div>
              <div className="mt-0.5 text-[11px] text-muted">Range across {n.annual_ppt.n_cells.toLocaleString()} grid cells: {fmt(n.annual_ppt.min)}–{fmt(n.annual_ppt.max)} {unitLabel(n.units.ppt)}. Terrain drives most of this spread.</div>
              <ProvenanceLine p={n.provenance} period="1991–2020" />
            </Card>
          )}
        </div>
      </div>

      {s && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader title="Monthly precipitation" subtitle="Mean (bars) and interquartile range of monthly totals; dashed line shows the PRISM 1991–2020 normal" />
            <CardBody>
              <MonthlyClimatology months={s.monthly_precipitation_climatology.months} units={s.monthly_precipitation_climatology.units}
                normals={n?.monthly.ppt.map((m) => m.value)} />
              <ProvenanceLine p={s.monthly_precipitation_climatology.provenance} period={period} units={unitLabel(s.monthly_precipitation_climatology.units)} />
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Seasonal distribution" subtitle="Mean seasonal totals; labels show share of annual" />
            <CardBody>
              <SeasonalBars s={s.seasonal_precipitation} />
              <ProvenanceLine p={s.seasonal_precipitation.provenance} period={period} />
            </CardBody>
          </Card>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader title="Data availability" subtitle="Months available in the selected window" />
          <CardBody className="space-y-2 text-xs">
            {s ? Object.entries(s.coverage).map(([k, c]) => (
              <div key={k}>
                <div className="flex justify-between"><span className="uppercase text-muted">{k}</span><span className="tabular">{c.available_months}/{c.expected_months}</span></div>
                <div className="mt-1 h-1.5 rounded bg-panel-2"><div className="h-1.5 rounded bg-ok" style={{ width: `${c.fraction * 100}%` }} /></div>
              </div>
            )) : <span className="text-muted">Climate series cover states and counties (nClimDiv). Watersheds: see Water Resources.</span>}
            <div className="pt-2 text-[11px] text-muted">Snowpack and streamflow: <a href="/water" className="text-accent hover:underline">Water Resources →</a> (USDA SNOTEL, USGS)</div>
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Recently viewed regions" />
          <CardBody className="space-y-1 text-xs">
            {recent.length === 0 && <span className="text-muted">None yet.</span>}
            {recent.map((r) => (
              <button key={r.id} onClick={() => setRegion(r)} className="flex w-full justify-between rounded px-2 py-1 text-left hover:bg-panel-2">
                <span>{r.name}</span><span className="text-[10px] uppercase text-muted">{r.kind}</span>
              </button>
            ))}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Saved research projects" right={<Link href="/projects" className="text-[11px] text-accent">Manage →</Link>} />
          <CardBody className="space-y-1.5 text-xs">
            {!projects?.length && <span className="text-muted">No projects yet. <Link href="/projects" className="text-accent">Create one</Link>.</span>}
            {projects?.slice(0, 6).map((p) => (
              <Link key={p.id} href={`/projects?id=${p.id}`} className="block rounded px-2 py-1 hover:bg-panel-2">
                <div>{p.name}</div>
                <div className="text-[10px] text-muted">{p.regions.map((r) => r.name).join(", ") || "No regions"} · {p.n_items} items</div>
              </Link>
            ))}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
