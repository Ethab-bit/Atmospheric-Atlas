"use client";

import { useEffect, useRef } from "react";
import type { EChartsOption } from "echarts";

export const CHART_COLORS = ["#5b8def", "#d9a441", "#4fae8a", "#c76d8e", "#8f7fe0", "#58b4c9", "#c98f5b", "#9aa5b8"];

export const baseOption = (): EChartsOption => ({
  backgroundColor: "transparent",
  textStyle: { color: "#8b9ab0", fontFamily: "ui-sans-serif, system-ui", fontSize: 11 },
  color: CHART_COLORS,
  grid: { left: 48, right: 16, top: 28, bottom: 32, containLabel: false },
  tooltip: { trigger: "axis", backgroundColor: "#0b1322", borderColor: "#26385a", textStyle: { color: "#e6ebf2", fontSize: 11 } },
  legend: { textStyle: { color: "#8b9ab0", fontSize: 10 }, top: 0, right: 0, itemWidth: 12, itemHeight: 8 },
});

export const axisStyle = {
  axisLine: { lineStyle: { color: "#26385a" } },
  axisTick: { lineStyle: { color: "#26385a" } },
  splitLine: { lineStyle: { color: "#152036" } },
  axisLabel: { color: "#8b9ab0", fontSize: 10 },
  nameTextStyle: { color: "#8b9ab0", fontSize: 10 },
};

export function EChart({ option, height = 260, className }: { option: EChartsOption; height?: number; className?: string }) {
  const el = useRef<HTMLDivElement>(null);
  const chart = useRef<import("echarts").ECharts | null>(null);
  const latest = useRef(option);
  useEffect(() => { latest.current = option; }, [option]);

  useEffect(() => {
    let disposed = false;
    let ro: ResizeObserver | null = null;
    import("echarts").then((echarts) => {
      if (disposed || !el.current) return;
      chart.current = echarts.init(el.current, undefined, { renderer: "canvas" });
      chart.current.setOption(latest.current, true);
      ro = new ResizeObserver(() => chart.current?.resize());
      ro.observe(el.current);
    });
    return () => {
      disposed = true;
      ro?.disconnect();
      chart.current?.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    chart.current?.setOption(option, true);
  }, [option]);

  return <div ref={el} className={className} style={{ height, width: "100%" }} />;
}
