"use client";

import { useEffect } from "react";
import useSWR from "swr";
import { Download, X } from "lucide-react";
import type { EChartsOption } from "echarts";
import { axisStyle, baseOption, CHART_COLORS, EChart } from "@/components/echart";
import { ProvenanceLine } from "@/components/provenance";
import { RegionSearch } from "@/components/region-search";
import { SaveToProject } from "@/components/save-to-project";
import { ErrorNote, Loading, PageTitle } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { api, fetcher, qs, type RegionRef, type Summary } from "@/lib/api";
import { useAtlas } from "@/lib/store";
import { fmt, pct, unitLabel } from "@/lib/utils";

type Cmp = { regions: Pick<Summary, "region" | "period" | "annual_precipitation" | "annual_temperature" | "seasonal_precipitation" | "drought" | "coverage" | "monthly_precipitation_climatology">[]; note: string };
const MONTHS = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"];

export default function Compare() {
  const { compare, toggleCompare, range, units, hydrated } = useAtlas();
  // Seed with the demonstration markets on first visit.
  useEffect(() => {
    if (!hydrated || compare.length || localStorage.getItem("atlas.compare.seeded")) return;
    localStorage.setItem("atlas.compare.seeded", "1");
    api<RegionRef[]>("/api/regions?kind=state").then((rows) => rows.filter((r) => ["UT", "CO", "ID"].includes(r.code)).forEach(toggleCompare));
  }, [hydrated, compare.length, toggleCompare]);
  const usable = compare.filter((r) => r.kind !== "custom");
  const key = usable.length ? `/api/climate/compare/summary?${qs({ region_ids: usable.map((r) => r.id).join(","), start: range.start, end: range.end, units })}` : null;
  const { data, error, isLoading } = useSWR<Cmp>(key, fetcher, { revalidateOnFocus: false });
  const R = data?.regions ?? [];
  const pu = R[0]?.annual_precipitation.units ?? "", tu = R[0]?.annual_temperature.units ?? "";

  const rangeOpt: EChartsOption = {
    ...baseOption(),
    grid: { left: 110, right: 24, top: 16, bottom: 30 },
    yAxis: { type: "category", data: R.map((r) => r.region.name), ...axisStyle },
    xAxis: { type: "value", name: unitLabel(pu), ...axisStyle },
    tooltip: { trigger: "item", backgroundColor: "#0b1322", borderColor: "#26385a", textStyle: { color: "#e6ebf2", fontSize: 11 } },
    series: [
      { type: "custom", name: "P10–P90", renderItem: (_p, a) => {
        const y = a.value(0) as number; const lo = a.coord([a.value(1), y]); const hi = a.coord([a.value(2), y]);
        return { type: "rect", shape: { x: lo[0], y: lo[1] - 7, width: hi[0] - lo[0], height: 14 }, style: { fill: "rgba(91,141,239,0.25)", stroke: "#5b8def" } };
      }, encode: { x: [1, 2], y: 0 }, data: R.map((r, i) => [i, r.annual_precipitation.distribution.p10 ?? 0, r.annual_precipitation.distribution.p90 ?? 0]) },
      { type: "scatter", name: "Mean", symbolSize: 10, color: "#e6ebf2", data: R.map((r, i) => [r.annual_precipitation.distribution.mean ?? 0, i]) },
    ],
  };
  const climOpt: EChartsOption = {
    ...baseOption(),
    legend: { ...(baseOption().legend as object) },
    xAxis: { type: "category", data: MONTHS, ...axisStyle },
    yAxis: { type: "value", name: unitLabel(pu), ...axisStyle },
    series: R.map((r, i) => ({ type: "line" as const, name: r.region.name, color: CHART_COLORS[i], symbolSize: 4, data: r.monthly_precipitation_climatology.months.map((m) => Number((m.mean ?? 0).toFixed(2))) })),
  };
  const yearOpt: EChartsOption = {
    ...baseOption(),
    legend: { ...(baseOption().legend as object) },
    xAxis: { type: "category", data: R[0]?.annual_precipitation.by_year.map((y) => y.year) ?? [], ...axisStyle },
    yAxis: { type: "value", name: unitLabel(pu), ...axisStyle },
    series: R.map((r, i) => ({ type: "line" as const, name: r.region.name, color: CHART_COLORS[i], showSymbol: false, data: r.annual_precipitation.by_year.map((y) => (y.complete ? Number(y.value.toFixed(2)) : null)) })),
  };

  const downloadCsv = () => {
    const head = ["region", "kind", "period_start", "period_end", `annual_pcp_mean_${pu}`, "annual_pcp_p10", "annual_pcp_p90", "annual_pcp_cv",
      "pcp_trend_per_decade", "pcp_trend_p", `annual_temp_mean_${tu}`, "temp_trend_per_decade", "temp_trend_p", "DJF_share", "MAM_share", "JJA_share", "SON_share",
      "months_severe_drought_frac", "pcp_months_available", "pcp_months_expected"];
    const lines = R.map((r) => [r.region.name, r.region.kind, r.period.start, r.period.end, r.annual_precipitation.distribution.mean, r.annual_precipitation.distribution.p10,
      r.annual_precipitation.distribution.p90, r.annual_precipitation.distribution.cv, r.annual_precipitation.trend?.slope_per_decade, r.annual_precipitation.trend?.p_value,
      r.annual_temperature.distribution.mean, r.annual_temperature.trend?.slope_per_decade, r.annual_temperature.trend?.p_value,
      ...["DJF", "MAM", "JJA", "SON"].map((s) => r.seasonal_precipitation.seasons[s]?.share), r.drought.fraction_severe_or_worse,
      r.coverage.pcp.available_months, r.coverage.pcp.expected_months].map((v) => (v == null ? "" : typeof v === "string" ? `"${v}"` : v)).join(","));
    const p = R[0].annual_precipitation.provenance;
    const text = [`# Source: ${p.source_name} (${p.data_type}) ${p.url}`, `# Retrieved: ${p.retrieved_at}`, `# Citation: ${p.citation}`,
      "# No composite or suitability score is computed.", head.join(","), ...lines].join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
    a.download = `regional_comparison_${range.start}_${range.end}.csv`;
    a.click();
  };

  return (
    <div className="space-y-4">
      <PageTitle title="Regional Comparison" subtitle="Side-by-side historical statistics for states and counties. Variables are shown separately; no composite or suitability score is computed."
        right={<div className="flex gap-2">
          {R.length > 0 && <SaveToProject kind="chart" title={`Comparison: ${R.map((r) => r.region.name).join(", ")}`} config={{ page: "compare", regions: usable, range, units }} />}
          {R.length > 0 && <Button size="sm" variant="outline" onClick={downloadCsv}><Download size={13} /> CSV</Button>}
        </div>} />
      <div className="flex flex-wrap items-center gap-2">
        <RegionSearch onPick={(r) => !compare.some((c) => c.id === r.id) && toggleCompare(r)} placeholder="Add a state or county…" />
        {compare.map((r, i) => (
          <span key={r.id} className="inline-flex items-center gap-1.5 rounded-full border border-border-strong px-2.5 py-1 text-xs">
            <span className="h-2 w-2 rounded-full" style={{ background: CHART_COLORS[i] }} />{r.name}
            <button onClick={() => toggleCompare(r)} className="text-muted hover:text-fg"><X size={12} /></button>
          </span>
        ))}
        {compare.some((r) => r.kind === "custom") && <span className="text-[11px] text-warn">Custom polygons are excluded (no monthly series).</span>}
      </div>
      {isLoading && <Loading label="Retrieving series for each region…" />}
      {error && <ErrorNote error={error} />}
      {R.length > 0 && (
        <>
          <Card>
            <CardHeader title="Comparison table" subtitle={`${R[0].period.start} to ${R[0].period.end}`} />
            <CardBody className="overflow-x-auto">
              <table className="tabular w-full text-xs">
                <thead className="text-left text-[10px] uppercase tracking-wider text-muted">
                  <tr><th className="py-1.5">Region</th><th>Annual precip. mean</th><th>P10–P90</th><th>CV</th><th>Precip. trend /decade</th><th>Mean temp.</th><th>Temp. trend /decade</th><th>Wettest season</th><th>Severe drought months</th><th>Data coverage</th></tr>
                </thead>
                <tbody>
                  {R.map((r, i) => {
                    const ranked = Object.entries(r.seasonal_precipitation.seasons).sort((a, b) => (b[1].share ?? 0) - (a[1].share ?? 0));
                    const sea = ranked[0];
                    const tie = ranked[1] && (sea[1].share ?? 0) - (ranked[1][1].share ?? 0) < 0.02 ? ranked[1][0] : null;
                    const tp = r.annual_precipitation.trend, tt = r.annual_temperature.trend;
                    return (
                      <tr key={r.region.id} className="border-t border-border">
                        <td className="py-1.5"><span className="mr-1.5 inline-block h-2 w-2 rounded-full" style={{ background: CHART_COLORS[i] }} />{r.region.name}</td>
                        <td>{fmt(r.annual_precipitation.distribution.mean, 2)} {unitLabel(pu)}</td>
                        <td>{fmt(r.annual_precipitation.distribution.p10, 1)}–{fmt(r.annual_precipitation.distribution.p90, 1)}</td>
                        <td>{pct(r.annual_precipitation.distribution.cv)}</td>
                        <td>{tp ? `${fmt(tp.slope_per_decade, 2)}${tp.p_value < 0.05 ? "*" : ""}` : "—"}</td>
                        <td>{fmt(r.annual_temperature.distribution.mean, 1)} {unitLabel(tu)}</td>
                        <td>{tt ? `${fmt(tt.slope_per_decade, 2)}${tt.p_value < 0.05 ? "*" : ""}` : "—"}</td>
                        <td>{sea ? `${sea[0]}${tie ? ` ≈ ${tie}` : ""} (${pct(sea[1].share)})` : "—"}</td>
                        <td>{pct(r.drought.fraction_severe_or_worse)}</td>
                        <td>{pct(r.coverage.pcp.fraction)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <p className="mt-2 text-[10px] text-muted">* trend statistically distinguishable from zero at p&lt;0.05 (OLS, no autocorrelation correction). Snowfall, cloud characteristics and water-resource trends are not compared yet: no areal product is integrated (see Data Sources).</p>
              <ProvenanceLine p={R[0].annual_precipitation.provenance} period={`${R[0].period.start} to ${R[0].period.end}`} />
            </CardBody>
          </Card>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card><CardHeader title="Annual precipitation: mean and P10–P90 range" /><CardBody><EChart option={rangeOpt} height={Math.max(160, R.length * 44 + 50)} /></CardBody></Card>
            <Card><CardHeader title="Monthly precipitation climatology" subtitle="Mean monthly total" /><CardBody><EChart option={climOpt} height={240} /></CardBody></Card>
          </div>
          <Card><CardHeader title="Annual precipitation by year" subtitle="Complete years only" /><CardBody><EChart option={yearOpt} height={260} /></CardBody></Card>
        </>
      )}
    </div>
  );
}
