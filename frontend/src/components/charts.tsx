"use client";

import type { EChartsOption } from "echarts";
import type { AnnualBlock, Distribution, MonthlySeries, Summary } from "@/lib/api";
import { unitLabel } from "@/lib/utils";
import { axisStyle, baseOption, CHART_COLORS, EChart } from "./echart";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function AnnualBars({ block, color = CHART_COLORS[0], height = 240 }: { block: AnnualBlock; color?: string; height?: number }) {
  const rows = block.by_year;
  const mean = block.distribution.mean;
  const opt: EChartsOption = {
    ...baseOption(),
    xAxis: { type: "category", data: rows.map((r) => r.year), ...axisStyle },
    yAxis: { type: "value", name: unitLabel(block.units), ...axisStyle },
    series: [{
      type: "bar", name: "Annual total",
      data: rows.map((r) => ({ value: Number(r.value.toFixed(2)), itemStyle: { color: r.complete ? color : "#33415c" } })),
      markLine: mean ? { symbol: "none", lineStyle: { color: "#e6ebf2", type: "dashed", width: 1 }, label: { color: "#8b9ab0", fontSize: 10, formatter: "mean" }, data: [{ yAxis: Number(mean.toFixed(2)) }] } : undefined,
    }],
    tooltip: { ...(baseOption().tooltip as object), formatter: (p: unknown) => {
      const x = (p as { dataIndex: number }[])[0];
      const r = rows[x.dataIndex];
      return `${r.year}: ${r.value.toFixed(2)} ${unitLabel(block.units)}${r.complete ? "" : ` (incomplete: ${r.n_months} months, excluded from statistics)`}`;
    } },
  };
  return <EChart option={opt} height={height} />;
}

export function TempLine({ block, height = 220 }: { block: AnnualBlock; height?: number }) {
  const rows = block.by_year.filter((r) => r.complete);
  const opt: EChartsOption = {
    ...baseOption(),
    xAxis: { type: "category", data: rows.map((r) => r.year), ...axisStyle },
    yAxis: { type: "value", name: unitLabel(block.units), scale: true, ...axisStyle },
    series: [{ type: "line", name: "Annual mean", data: rows.map((r) => Number(r.value.toFixed(2))), color: CHART_COLORS[1], symbolSize: 4, lineStyle: { width: 1.5 } }],
  };
  return <EChart option={opt} height={height} />;
}

export function MonthlyClimatology({ months, units, height = 240, normals }: {
  months: (Distribution & { month: number })[]; units: string; height?: number; normals?: (number | null)[];
}) {
  const opt: EChartsOption = {
    ...baseOption(),
    legend: { ...(baseOption().legend as object), data: ["Mean", "Interquartile range", ...(normals ? ["PRISM 1991–2020 normal"] : [])] },
    xAxis: { type: "category", data: MONTHS, ...axisStyle },
    yAxis: { type: "value", name: unitLabel(units), ...axisStyle },
    series: [
      { type: "bar", name: "Mean", data: months.map((m) => Number((m.mean ?? 0).toFixed(2))), color: CHART_COLORS[0], barWidth: "55%" },
      { type: "custom", name: "Interquartile range", color: "#e6ebf2",
        renderItem: (_p, api) => {
          const x = api.value(0) as number;
          const lo = api.coord([x, api.value(1)]), hi = api.coord([x, api.value(2)]);
          return { type: "line", shape: { x1: lo[0], y1: lo[1], x2: hi[0], y2: hi[1] }, style: { stroke: "#e6ebf2", lineWidth: 1.5 } };
        },
        data: months.map((m, i) => [i, m.p25 ?? 0, m.p75 ?? 0]), z: 10 },
      ...(normals ? [{ type: "line" as const, name: "PRISM 1991–2020 normal", data: normals.map((v) => (v == null ? null : Number(v.toFixed(2)))), color: CHART_COLORS[1], symbolSize: 4, lineStyle: { type: "dashed" as const } }] : []),
    ],
  };
  return <EChart option={opt} height={height} />;
}

export function SeasonalBars({ s, height = 200 }: { s: Summary["seasonal_precipitation"]; height?: number }) {
  const keys = ["DJF", "MAM", "JJA", "SON"];
  const opt: EChartsOption = {
    ...baseOption(),
    grid: { left: 48, right: 16, top: 20, bottom: 28 },
    xAxis: { type: "category", data: ["Winter (DJF)", "Spring (MAM)", "Summer (JJA)", "Autumn (SON)"], ...axisStyle, axisLabel: { ...axisStyle.axisLabel, interval: 0 } },
    yAxis: { type: "value", name: unitLabel(s.units), ...axisStyle },
    series: [{ type: "bar", data: keys.map((k) => Number((s.seasons[k]?.mean_total ?? 0).toFixed(2))), color: CHART_COLORS[0], barWidth: "45%",
      label: { show: true, position: "top", color: "#8b9ab0", fontSize: 10, formatter: (p) => `${Math.round((s.seasons[keys[p.dataIndex]]?.share ?? 0) * 100)}%` } }],
  };
  return <EChart option={opt} height={height} />;
}

export function PdsiChart({ series, height = 200 }: { series: MonthlySeries; height?: number }) {
  const opt: EChartsOption = {
    ...baseOption(),
    xAxis: { type: "category", data: series.data.map((d) => d.date), ...axisStyle },
    yAxis: { type: "value", name: "PDSI", ...axisStyle },
    visualMap: { show: false, pieces: [{ lte: -3, color: "#d9534f" }, { gt: -3, lte: -2, color: "#d9a441" }, { gt: -2, lt: 2, color: "#5b6b85" }, { gte: 2, color: "#5b8def" }], dimension: 1 },
    series: [{ type: "bar", data: series.data.map((d) => d.value), barCategoryGap: 0,
      markLine: { symbol: "none", lineStyle: { color: "#d9534f", type: "dashed", width: 1 }, label: { formatter: "severe (−3)", color: "#d9534f", fontSize: 9 }, data: [{ yAxis: -3 }] } }],
    dataZoom: [{ type: "inside" }],
  };
  return <EChart option={opt} height={height} />;
}

export function MonthlyLine({ series, height = 240 }: { series: MonthlySeries[]; height?: number }) {
  const opt: EChartsOption = {
    ...baseOption(),
    legend: { ...(baseOption().legend as object) },
    xAxis: { type: "category", data: series[0]?.data.map((d) => d.date) ?? [], ...axisStyle },
    yAxis: series.map((s, i) => ({ type: "value" as const, name: unitLabel(s.units), position: i === 0 ? ("left" as const) : ("right" as const), ...axisStyle, splitLine: i ? { show: false } : axisStyle.splitLine })),
    series: series.map((s, i) => ({ type: i === 0 ? ("bar" as const) : ("line" as const), name: s.label, yAxisIndex: i, data: s.data.map((d) => d.value), symbol: "none", color: CHART_COLORS[i] })),
    dataZoom: [{ type: "inside" }, { type: "slider", height: 14, bottom: 4, borderColor: "#26385a", textStyle: { color: "#8b9ab0" } }],
    grid: { left: 48, right: 48, top: 28, bottom: 44 },
  };
  return <EChart option={opt} height={height} />;
}
