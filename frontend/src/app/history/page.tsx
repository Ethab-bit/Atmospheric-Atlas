"use client";

import { Download } from "lucide-react";
import { AnnualBars, MonthlyClimatology, MonthlyLine, PdsiChart, SeasonalBars, TempLine } from "@/components/charts";
import { ProvenanceLine } from "@/components/provenance";
import { SaveToProject } from "@/components/save-to-project";
import { ErrorNote, Loading, NoRegion, PageTitle } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { qs, type Distribution } from "@/lib/api";
import { supportsSeries, useMonthly, useSummary } from "@/lib/hooks";
import { useAtlas } from "@/lib/store";
import { fmt, pct, unitLabel } from "@/lib/utils";

export default function History() {
  const { region, range, units } = useAtlas();
  const { data: s, error, isLoading } = useSummary();
  const { data: m } = useMonthly("pcp,tavg,pdsi");
  if (!region) return <><PageTitle title="Historical Analysis" /><NoRegion /></>;
  if (!supportsSeries(region)) return <><PageTitle title="Historical Analysis" /><ErrorNote error={new Error("Monthly time series are available for states and counties only (nClimDiv). Custom polygons need gridded monthly data (PRISM/nClimGrid monthly), which is planned")} /></>;
  const period = s ? `${s.period.start} to ${s.period.end}` : "";
  const csv = `/api/climate/${region.id}/export.csv?${qs({ variables: "pcp,tavg,tmax,tmin,pdsi", start: range.start, end: range.end, units })}`;
  const pcp = m?.series.find((x) => x.variable === "pcp"), tavg = m?.series.find((x) => x.variable === "tavg"), pdsi = m?.series.find((x) => x.variable === "pdsi");
  return (
    <div className="space-y-4">
      <PageTitle title={`Historical Analysis: ${region.name}`} subtitle={`NOAA nClimDiv monthly area averages, ${period}. Statistics use complete calendar years only.`}
        right={<div className="flex gap-2">
          <SaveToProject kind="chart" title={`Historical analysis: ${region.name} ${period}`} config={{ page: "history", region, range, units }} />
          <Button size="sm" variant="outline" asChild><a href={csv}><Download size={13} /> CSV (monthly)</a></Button>
        </div>} />
      {isLoading && <Loading />}
      {error && <ErrorNote error={error} />}
      {s && (
        <>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader title="Annual precipitation totals" subtitle="Grey bars: incomplete years (excluded from statistics)" />
              <CardBody><AnnualBars block={s.annual_precipitation} /><ProvenanceLine p={s.annual_precipitation.provenance} period={period} units={unitLabel(s.annual_precipitation.units)} /></CardBody>
            </Card>
            <Card>
              <CardHeader title="Annual mean temperature" />
              <CardBody><TempLine block={s.annual_temperature} height={240} /><ProvenanceLine p={s.annual_temperature.provenance} period={period} units={unitLabel(s.annual_temperature.units)} /></CardBody>
            </Card>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <StatsCard title="Precipitation statistics" d={s.annual_precipitation.distribution} units={s.annual_precipitation.units} trend={s.annual_precipitation.trend} />
            <StatsCard title="Temperature statistics" d={s.annual_temperature.distribution} units={s.annual_temperature.units} trend={s.annual_temperature.trend} />
            <Card>
              <CardHeader title="Drought (PDSI classes)" subtitle="Share of months" />
              <CardBody className="space-y-1 text-xs">
                {Object.entries(s.drought.classes).map(([k, v]) => (
                  <div key={k} className="flex items-center gap-2">
                    <span className="w-32 capitalize text-muted">{k.replace("_", " ")}</span>
                    <div className="h-1.5 flex-1 rounded bg-panel-2"><div className="h-1.5 rounded" style={{ width: `${v * 100}%`, background: k.includes("drought") ? "#d9a441" : "#5b8def" }} /></div>
                    <span className="tabular w-10 text-right">{pct(v)}</span>
                  </div>
                ))}
                <div className="pt-2 text-[11px] text-muted">Longest severe episodes: {s.drought.severe_episodes.slice().sort((a, b) => b.months - a.months).slice(0, 3).map((e) => `${e.start} (${e.months} mo)`).join(", ") || "none"}</div>
                <ProvenanceLine p={s.drought.provenance} period={period} />
              </CardBody>
            </Card>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader title="Monthly precipitation climatology" subtitle="Mean and interquartile range by calendar month" />
              <CardBody><MonthlyClimatology months={s.monthly_precipitation_climatology.months} units={s.monthly_precipitation_climatology.units} /></CardBody>
            </Card>
            <Card>
              <CardHeader title="Seasonal pattern" subtitle={s.seasonal_precipitation.method} />
              <CardBody><SeasonalBars s={s.seasonal_precipitation} /></CardBody>
            </Card>
          </div>
          {pcp && tavg && (
            <Card>
              <CardHeader title="Monthly series" subtitle="Scroll or drag to zoom" />
              <CardBody><MonthlyLine series={[pcp, tavg]} height={280} /><ProvenanceLine p={pcp.provenance} period={period} /></CardBody>
            </Card>
          )}
          {pdsi && (
            <Card>
              <CardHeader title="Palmer Drought Severity Index (monthly)" subtitle="Red: severe or worse (≤ −3); amber: moderate (−3 to −2)" />
              <CardBody><PdsiChart series={pdsi} /><ProvenanceLine p={pdsi.provenance} period={period} /></CardBody>
            </Card>
          )}
          <Card>
            <CardHeader title="Year-over-year" />
            <CardBody className="max-h-80 overflow-y-auto">
              <table className="tabular w-full text-xs">
                <thead className="sticky top-0 bg-panel text-left text-[10px] uppercase tracking-wider text-muted">
                  <tr><th className="py-1">Year</th><th>Precip. ({unitLabel(s.annual_precipitation.units)})</th><th>Δ vs prior</th><th>vs mean</th><th>Temp. ({unitLabel(s.annual_temperature.units)})</th><th>Months</th></tr>
                </thead>
                <tbody>
                  {s.annual_precipitation.by_year.slice().reverse().map((r, i, arr) => {
                    const prev = arr[i + 1];
                    const t = s.annual_temperature.by_year.find((x) => x.year === r.year);
                    const mean = s.annual_precipitation.distribution.mean ?? 0;
                    return (
                      <tr key={r.year} className={`border-t border-border ${r.complete ? "" : "text-muted"}`}>
                        <td className="py-1">{r.year}</td><td>{fmt(r.value, 2)}</td>
                        <td>{prev ? fmt(r.value - prev.value, 2) : "—"}</td>
                        <td>{mean ? `${fmt(((r.value - mean) / mean) * 100, 0)}%` : "—"}</td>
                        <td>{fmt(t?.value, 1)}</td><td>{r.n_months}{r.complete ? "" : " (partial)"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </CardBody>
          </Card>
        </>
      )}
    </div>
  );
}

function StatsCard({ title, d, units, trend }: { title: string; d: Distribution; units: string; trend: { slope_per_decade: number; p_value: number; r_squared: number; n_years: number; method: string } | null }) {
  const u = unitLabel(units);
  const rows: [string, string][] = [["Complete years", String(d.n)], ["Mean", `${fmt(d.mean, 2)} ${u}`], ["Std. deviation", `${fmt(d.std, 2)} ${u}`],
    ["Coeff. of variation", pct(d.cv)], ["P10 / P25", `${fmt(d.p10, 2)} / ${fmt(d.p25, 2)}`], ["Median", fmt(d.p50, 2)], ["P75 / P90", `${fmt(d.p75, 2)} / ${fmt(d.p90, 2)}`],
    ["Min / Max", `${fmt(d.min, 2)} / ${fmt(d.max, 2)}`]];
  return (
    <Card>
      <CardHeader title={title} />
      <CardBody className="space-y-1 text-xs">
        {rows.map(([k, v]) => <div key={k} className="flex justify-between"><span className="text-muted">{k}</span><span className="tabular">{v}</span></div>)}
        <div className="border-t border-border pt-1.5">
          {trend ? (
            <div className="flex justify-between"><span className="text-muted">Linear trend</span>
              <span className="tabular">{trend.slope_per_decade > 0 ? "+" : ""}{fmt(trend.slope_per_decade, 3)} {u}/decade · p={fmt(trend.p_value, 3)} {trend.p_value < 0.05 ? "" : "(n.s.)"}</span></div>
          ) : <span className="text-muted">Trend requires ≥10 complete years.</span>}
          <p className="mt-1 text-[10px] text-muted">OLS, no autocorrelation correction; indicative only.</p>
        </div>
      </CardBody>
    </Card>
  );
}
