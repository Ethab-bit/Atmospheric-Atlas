"use client";

import type { EChartsOption } from "echarts";
import { axisStyle, baseOption, EChart } from "./echart";

export interface Level { pressure_hpa: number; height_m: number | null; temperature_c: number | null; dewpoint_c: number | null; wind_speed_ms: number | null; wind_dir_deg: number | null }

const SKEW = 35; // degC per ln(1000/p) unit; display transform only
const sx = (t: number, p: number) => t + SKEW * Math.log(1000 / p);
const P_LEVELS = Array.from({ length: 48 }, (_, i) => 1050 - i * 20).filter((p) => p >= 100);

/** Skew-T log-p diagram. Plotted x is a display transform; tooltips report the actual temperature. */
export function SkewT({ levels, lcl, height = 560, units = "metric" }: { levels: Level[]; lcl?: number | null; height?: number; units?: "metric" | "imperial" }) {
  const lv = levels.filter((l) => l.pressure_hpa >= 100);
  const guide = (data: [number, number][], color: string, dash: "solid" | "dashed" | "dotted" = "solid") => ({
    type: "line" as const, data, showSymbol: false, silent: true, lineStyle: { color, width: 0.6, type: dash }, z: 1, tooltip: { show: false },
  });
  const isotherms = Array.from({ length: 15 }, (_, i) => -100 + i * 10).map((t) =>
    guide(P_LEVELS.map((p) => [sx(t, p), p] as [number, number]), t === 0 ? "#5b8def" : "#24365a", "solid"));
  const ISOBARS = [1000, 850, 700, 500, 400, 300, 250, 200, 150, 100];
  const isobars = ISOBARS.map((p) => guide([[-40, p], [50, p]], "#1d2b47"));
  const isobarLabels = {
    type: "scatter" as const, silent: true, symbolSize: 0, tooltip: { show: false }, z: 6,
    data: ISOBARS.map((p) => [-40, p]),
    label: { show: true, position: "left" as const, color: "#8b9ab0", fontSize: 10, formatter: (q: { data: unknown }) => String((q.data as number[])[1]) },
  };
  const dryAdiabats = [250, 270, 290, 310, 330, 350, 370, 390, 410].map((th) =>
    guide(P_LEVELS.map((p) => [sx(th * Math.pow(p / 1000, 0.2857) - 273.15, p), p] as [number, number]), "#6a5236", "dashed"));
  const conv = (c: number) => (units === "imperial" ? c * 1.8 + 32 : c);
  const u = units === "imperial" ? "°F" : "°C";
  const opt: EChartsOption = {
    ...baseOption(),
    grid: { left: 52, right: 40, top: 24, bottom: 36 },
    legend: { ...(baseOption().legend as object), data: ["Temperature", "Dewpoint"] },
    tooltip: {
      trigger: "item", backgroundColor: "#0b1322", borderColor: "#26385a", textStyle: { color: "#e6ebf2", fontSize: 11 },
      formatter: (p: unknown) => {
        const q = p as { seriesName: string; data: [number, number, number, number | null] };
        return `${q.seriesName}: ${conv(q.data[2]).toFixed(1)} ${u}<br/>${q.data[1].toFixed(0)} hPa${q.data[3] != null ? ` · ${Math.round(q.data[3])} m` : ""}`;
      },
    },
    xAxis: { type: "value", min: -40, max: 50, name: `Temperature (${u}, skewed)`, nameLocation: "middle", nameGap: 22, ...axisStyle, splitLine: { show: false },
      axisLabel: { ...axisStyle.axisLabel, formatter: (v: number) => conv(v).toFixed(0) } },
    yAxis: { type: "log", inverse: true, min: 100, max: 1050, logBase: 10, ...axisStyle, axisLabel: { show: false }, splitLine: { show: false }, axisTick: { show: false }, axisLine: { show: false } },
    series: [
      ...isobars, ...isotherms, ...dryAdiabats, isobarLabels,
      { type: "line", name: "Temperature", color: "#e0605a", showSymbol: false, lineStyle: { width: 2 }, z: 5,
        data: lv.filter((l) => l.temperature_c != null).map((l) => [sx(l.temperature_c!, l.pressure_hpa), l.pressure_hpa, l.temperature_c!, l.height_m]) },
      { type: "line", name: "Dewpoint", color: "#4fae8a", showSymbol: false, lineStyle: { width: 2 }, z: 5,
        data: lv.filter((l) => l.dewpoint_c != null).map((l) => [sx(l.dewpoint_c!, l.pressure_hpa), l.pressure_hpa, l.dewpoint_c!, l.height_m]) },
      ...(lcl ? [{ type: "line" as const, name: "LCL", data: [[-40, lcl], [50, lcl]], showSymbol: false, silent: true, lineStyle: { color: "#5b8def", width: 1, type: "dotted" as const },
        endLabel: { show: true, formatter: "LCL", color: "#5b8def", fontSize: 10 }, tooltip: { show: false } }] : []),
    ],
  };
  return <EChart option={opt} height={height} />;
}

export function WindProfile({ levels, height = 560, units = "metric" }: { levels: Level[]; height?: number; units?: "metric" | "imperial" }) {
  const lv = levels.filter((l) => l.pressure_hpa >= 100 && l.wind_speed_ms != null);
  const k = units === "imperial" ? 1.943844 : 1; // m/s -> knots
  const opt: EChartsOption = {
    ...baseOption(),
    grid: { left: 40, right: 36, top: 24, bottom: 36 },
    tooltip: { trigger: "item", backgroundColor: "#0b1322", borderColor: "#26385a", textStyle: { color: "#e6ebf2", fontSize: 11 },
      formatter: (p: unknown) => { const d = (p as { data: number[] }).data; return `${d[0].toFixed(0)} ${units === "imperial" ? "kt" : "m/s"} from ${d[2]}°<br/>${d[1]} hPa`; } },
    xAxis: { type: "value", name: units === "imperial" ? "kt" : "m/s", nameLocation: "middle", nameGap: 22, ...axisStyle },
    yAxis: { type: "log", inverse: true, min: 100, max: 1050, ...axisStyle, axisLabel: { show: false }, splitLine: { show: false } },
    series: [{ type: "line", silent: true, showSymbol: false, data: [], markLine: { symbol: "none", silent: true, label: { show: false },
      lineStyle: { color: "#1d2b47", type: "solid", width: 0.6 }, data: [1000, 850, 700, 500, 400, 300, 250, 200, 150, 100].map((p) => ({ yAxis: p })) } },
    { type: "scatter", symbol: "arrow", symbolSize: 9, color: "#9db8f2",
      symbolRotate: (d: unknown) => 180 - (d as number[])[2],
      data: lv.map((l) => [l.wind_speed_ms! * k, l.pressure_hpa, l.wind_dir_deg ?? 0]) }],
  };
  return <EChart option={opt} height={height} />;
}
