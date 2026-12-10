"use client";

import type { EChartsOption } from "echarts";
import type { FlowSite, SnowSite, TargetControl } from "@/lib/api";
import { axisStyle, baseOption, CHART_COLORS, EChart } from "./echart";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
// Day-of-water-year axis labels (non-leap reference year starting Oct 1).
const WY_TICKS: [number, string][] = [[0, "Oct"], [31, "Nov"], [61, "Dec"], [92, "Jan"], [123, "Feb"], [151, "Mar"], [182, "Apr"], [212, "May"], [243, "Jun"], [273, "Jul"], [304, "Aug"], [335, "Sep"]];
const wyLabel = (d: number) => WY_TICKS.find(([x]) => x === d)?.[1] ?? "";
const r2 = (v: number | null | undefined) => (v == null ? null : Number(v.toFixed(2)));

function wyAxis(): EChartsOption["xAxis"] {
  return { type: "value", min: 0, max: 365, interval: 30.4, ...axisStyle,
    axisLabel: { ...axisStyle.axisLabel, formatter: (v: number) => wyLabel(WY_TICKS.reduce((b, [x]) => (Math.abs(x - v) < Math.abs(b - v) ? x : b), 0)) } };
}

export function SweCurves({ d, height = 280 }: { d: SnowSite; height?: number }) {
  const years = Object.keys(d.curves).sort().reverse();
  const opt: EChartsOption = {
    ...baseOption(),
    xAxis: wyAxis(),
    yAxis: { type: "value", name: d.units.length, ...axisStyle },
    tooltip: { ...(baseOption().tooltip as object), valueFormatter: (v) => (v == null ? "missing" : `${Number(v).toFixed(1)} ${d.units.length}`) },
    series: [
      { type: "line", name: "NRCS daily median", showSymbol: false, color: "#9aa5b8", lineStyle: { type: "dashed", width: 1 },
        data: d.median_curve.map((r) => [r.day, r2(r.swe)]) },
      ...years.map((y, i) => ({ type: "line" as const, name: `WY ${y}`, showSymbol: false, connectNulls: false, color: CHART_COLORS[i === 0 ? 0 : 1],
        lineStyle: { width: i === 0 ? 2 : 1.2 }, data: d.curves[y].map((r) => [r.day, r2(r.swe)]) })),
    ],
  };
  return <EChart option={opt} height={height} />;
}

export function Apr1PctBars({ d, height = 220 }: { d: SnowSite; height?: number }) {
  const rows = d.by_year.filter((r) => r.apr1_pct_median != null);
  const opt: EChartsOption = {
    ...baseOption(),
    xAxis: { type: "category", data: rows.map((r) => r.water_year), ...axisStyle },
    yAxis: { type: "value", name: "% of median", ...axisStyle },
    tooltip: { ...(baseOption().tooltip as object), formatter: (p: unknown) => {
      const r = rows[(p as { dataIndex: number }[])[0].dataIndex];
      return `WY ${r.water_year}: Apr 1 SWE ${r.apr1?.toFixed(1)} ${d.units.length} (${r.apr1_pct_median?.toFixed(0)}% of median)${r.complete ? "" : " · incomplete year"}`;
    } },
    series: [{ type: "bar", data: rows.map((r) => ({ value: r2(r.apr1_pct_median), itemStyle: { color: !r.complete ? "#33415c" : (r.apr1_pct_median ?? 0) >= 100 ? CHART_COLORS[0] : CHART_COLORS[1] } })),
      markLine: { symbol: "none", lineStyle: { color: "#e6ebf2", type: "dashed", width: 1 }, label: { color: "#8b9ab0", fontSize: 10, formatter: "100%", position: "insideEndTop" }, data: [{ yAxis: 100 }] } }],
  };
  return <EChart option={opt} height={height} />;
}

export function Hydrograph({ d, height = 280 }: { d: FlowSite; height?: number }) {
  const years = Object.keys(d.hydrographs).sort().reverse();
  const start = (y: string) => new Date(`${Number(y) - 1}-10-01T00:00:00Z`).getTime();
  const opt: EChartsOption = {
    ...baseOption(),
    xAxis: wyAxis(),
    yAxis: { type: "log", name: d.units.flow, ...axisStyle },
    tooltip: { ...(baseOption().tooltip as object), valueFormatter: (v) => (v == null ? "missing" : `${Number(v).toLocaleString(undefined, { maximumFractionDigits: 1 })} ${d.units.flow}`) },
    series: [
      { type: "line", name: "Daily median (complete years)", showSymbol: false, color: "#9aa5b8", lineStyle: { type: "dashed", width: 1 },
        data: d.median_by_day.filter((r) => (r.q ?? 0) > 0).map((r) => [r.day, r.q]) },
      ...years.map((y, i) => ({ type: "line" as const, name: `WY ${y}`, showSymbol: false, color: CHART_COLORS[i === 0 ? 0 : 1], lineStyle: { width: i === 0 ? 2 : 1.2 },
        data: d.hydrographs[y].filter((r) => (r.q ?? 0) > 0).map((r) => [Math.round((new Date(`${r.date}T00:00:00Z`).getTime() - start(y)) / 86400000), r.q]) })),
    ],
  };
  return <EChart option={opt} height={height} />;
}

export function VolumeBars({ d, height = 220 }: { d: FlowSite; height?: number }) {
  const rows = d.annual;
  const mean = d.volume_distribution.mean;
  const opt: EChartsOption = {
    ...baseOption(),
    grid: { ...(baseOption().grid as object), left: 64 },
    xAxis: { type: "category", data: rows.map((r) => r.water_year), ...axisStyle },
    yAxis: { type: "value", name: d.units.volume, ...axisStyle },
    tooltip: { ...(baseOption().tooltip as object), formatter: (p: unknown) => {
      const r = rows[(p as { dataIndex: number }[])[0].dataIndex];
      return `WY ${r.water_year}: ${r.volume.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${d.units.volume}${r.complete ? "" : ` · incomplete (${(r.coverage * 100).toFixed(0)}% of days), excluded from statistics`}`;
    } },
    series: [{ type: "bar", data: rows.map((r) => ({ value: r.volume, itemStyle: { color: r.complete ? CHART_COLORS[5] : "#33415c" } })),
      markLine: mean ? { symbol: "none", lineStyle: { color: "#e6ebf2", type: "dashed", width: 1 }, label: { color: "#8b9ab0", fontSize: 10, formatter: "mean", position: "insideEndTop" }, data: [{ yAxis: mean }] } : undefined }],
  };
  return <EChart option={opt} height={height} />;
}

export function FlowClimatology({ d, height = 220 }: { d: FlowSite; height?: number }) {
  const rows = d.monthly_climatology;
  const opt: EChartsOption = {
    ...baseOption(),
    xAxis: { type: "category", data: rows.map((r) => MONTHS[r.month - 1]), ...axisStyle },
    yAxis: { type: "value", name: d.units.flow, ...axisStyle },
    series: [
      { type: "bar", name: "Median monthly mean flow", color: CHART_COLORS[5], data: rows.map((r) => r2(r.p50)) },
      { type: "line", name: "10th pct", color: "#9aa5b8", symbolSize: 4, lineStyle: { type: "dotted" }, data: rows.map((r) => r2(r.p10)) },
      { type: "line", name: "90th pct", color: "#9aa5b8", symbolSize: 4, lineStyle: { type: "dotted" }, data: rows.map((r) => r2(r.p90)) },
    ],
  };
  return <EChart option={opt} height={height} />;
}

export function TargetControlScatter({ d, height = 300 }: { d: TargetControl; height?: number }) {
  const xs = d.series.map((r) => r.control);
  const lo = Math.min(...xs), hi = Math.max(...xs);
  const opt: EChartsOption = {
    ...baseOption(),
    xAxis: { type: "value", name: `Control (${d.units})`, nameLocation: "middle", nameGap: 22, scale: true, ...axisStyle },
    yAxis: { type: "value", name: `Target (${d.units})`, scale: true, ...axisStyle },
    tooltip: { trigger: "item", backgroundColor: "#0b1322", borderColor: "#26385a", textStyle: { color: "#e6ebf2", fontSize: 11 },
      formatter: (p: unknown) => { const i = (p as { dataIndex: number; seriesIndex: number }); if (i.seriesIndex !== 0) return "OLS fit"; const r = d.series[i.dataIndex];
        return `WY ${r.year}<br/>control ${r.control.toFixed(1)} · target ${r.target.toFixed(1)} ${d.units}<br/>residual ${r.residual.toFixed(2)}`; } },
    series: [
      { type: "scatter", name: "Water years", symbolSize: 7, color: CHART_COLORS[0], data: d.series.map((r) => [r.control, r.target]) },
      { type: "line", name: "OLS fit", showSymbol: false, color: CHART_COLORS[1], data: [[lo, d.intercept + d.slope * lo], [hi, d.intercept + d.slope * hi]] },
    ],
  };
  return <EChart option={opt} height={height} />;
}

export function ResidualBars({ d, height = 200 }: { d: TargetControl; height?: number }) {
  const opt: EChartsOption = {
    ...baseOption(),
    xAxis: { type: "category", data: d.series.map((r) => r.year), ...axisStyle },
    yAxis: { type: "value", name: `Residual (${d.units})`, ...axisStyle },
    series: [{ type: "bar", data: d.series.map((r) => ({ value: r2(r.residual), itemStyle: { color: r.residual >= 0 ? CHART_COLORS[0] : CHART_COLORS[1] } })) }],
  };
  return <EChart option={opt} height={height} />;
}
