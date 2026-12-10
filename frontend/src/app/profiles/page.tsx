"use client";

import { useEffect, useState } from "react";
import useSWR from "swr";
import { Download } from "lucide-react";
import type { EChartsOption } from "echarts";
import { axisStyle, baseOption, EChart } from "@/components/echart";
import { ProvenanceLine } from "@/components/provenance";
import { SkewT, WindProfile, type Level } from "@/components/skewt";
import { ErrorNote, Loading, PageTitle } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { fetcher, qs, type Provenance } from "@/lib/api";
import { useQueryParam } from "@/lib/hooks";
import { useAtlas } from "@/lib/store";
import { fmt } from "@/lib/utils";

interface Station { id: string; label: string; name: string; elevation_m: number; first_year: number; last_year: number }
interface Diag {
  n_levels: number; surface?: { pressure_hpa: number; height_m: number | null; temperature_c: number; dewpoint_c: number | null };
  freezing_levels_m: number[]; minus10c_levels_m: number[]; minus20c_levels_m: number[];
  inversions: { base_m: number; top_m: number; base_hpa: number; top_hpa: number; strength_c: number; surface_based: boolean }[];
  lcl?: { pressure_hpa: number; temperature_c: number; height_m: number | null }; precipitable_water_mm?: number | null;
  sbcape_jkg?: number | null; sbcin_jkg?: number | null; methods: Record<string, string>;
}
interface Sounding { levels: Level[]; diagnostics: Diag; provenance: Provenance; kind: string }

export default function Profiles() {
  const { units } = useAtlas();
  const qp = useQueryParam("station");
  const { data: stations } = useSWR<Station[]>("/api/soundings/stations", fetcher);
  const [station, setStation] = useState("USM00072572");
  useEffect(() => { if (qp) setStation(qp); }, [qp]); // eslint-disable-line react-hooks/set-state-in-effect
  const { data: list, error: le } = useSWR<{ soundings: { id: string; time: string; levels: number }[]; provenance: Provenance }>(`/api/soundings/${station}/list`, fetcher);
  const [sid, setSid] = useState<string | null>(null);
  useEffect(() => { if (list?.soundings.length) setSid(list.soundings[list.soundings.length - 1].id); }, [list]); // eslint-disable-line react-hooks/set-state-in-effect
  const { data: snd, error, isLoading } = useSWR<Sounding>(sid ? `/api/soundings/${station}/${sid}` : null, fetcher);
  const [start, setStart] = useState<string | null>(null);
  useEffect(() => { const d = new Date(); d.setUTCDate(d.getUTCDate() - 120); setStart(d.toISOString().slice(0, 10)); }, []); // eslint-disable-line react-hooks/set-state-in-effect
  const { data: fl } = useSWR<{ data: { time: string; freezing_level_m: number | null; minus10c_level_m: number | null }[]; method: string; provenance: Provenance }>(
    start ? `/api/soundings/${station}/climatology/freezing-level?${qs({ start, hour: 12 })}` : null, fetcher);
  const z = (m: number | null | undefined) => (m == null ? "—" : units === "imperial" ? `${fmt(m * 3.28084, 0)} ft` : `${fmt(m, 0)} m`);
  const c = (v: number | null | undefined) => (v == null ? "—" : units === "imperial" ? `${fmt(v * 1.8 + 32)} °F` : `${fmt(v)} °C`);
  const st = stations?.find((s) => s.id === station);
  const d = snd?.diagnostics;

  const flOpt: EChartsOption | null = fl ? {
    ...baseOption(),
    legend: { ...(baseOption().legend as object) },
    xAxis: { type: "time", ...axisStyle },
    yAxis: { type: "value", name: units === "imperial" ? "ft MSL" : "m MSL", scale: true, ...axisStyle },
    series: [
      { type: "line", name: "0 °C level", showSymbol: false, color: "#5b8def", data: fl.data.map((r) => [r.time, r.freezing_level_m == null ? null : units === "imperial" ? r.freezing_level_m * 3.28084 : r.freezing_level_m]) },
      { type: "line", name: "−10 °C level", showSymbol: false, color: "#d9a441", data: fl.data.map((r) => [r.time, r.minus10c_level_m == null ? null : units === "imperial" ? r.minus10c_level_m * 3.28084 : r.minus10c_level_m]) },
    ],
  } : null;

  return (
    <div className="space-y-4">
      <PageTitle title="Atmospheric Profiles" subtitle="Observed radiosonde soundings from NOAA IGRA2 (00Z/12Z launches). Modeled profiles (HRRR, ERA5) are planned and will be labelled separately."
        right={<div className="flex items-center gap-2">
          <Select value={station} onChange={(e) => { setStation(e.target.value); setSid(null); }}>
            {stations?.map((s) => <option key={s.id} value={s.id}>{s.label} ({s.id})</option>)}
          </Select>
          <Select value={sid ?? ""} onChange={(e) => setSid(e.target.value)} className="w-48">
            {list?.soundings.slice().reverse().map((s) => <option key={s.id} value={s.id}>{s.time.slice(0, 13).replace("T", " ")}Z · {s.levels} lv</option>)}
          </Select>
          {sid && <Button size="sm" variant="outline" asChild><a href={`/api/soundings/${station}/${sid}/export.csv`}><Download size={13} /> CSV</a></Button>}
        </div>} />
      {st && <div className="text-xs text-muted">{st.name} · elevation {fmt(st.elevation_m, 0)} m · record {st.first_year}–{st.last_year} · current-year archive loaded <Badge tone="ok">observed</Badge></div>}
      {le && <ErrorNote error={le} />}
      {isLoading && <Loading label="Downloading and parsing IGRA2 archive…" />}
      {error && <ErrorNote error={error} />}
      {snd && d && (
        <div className="grid gap-4 xl:grid-cols-[1fr_220px_300px]">
          <Card>
            <CardHeader title={`Skew-T log-P · ${sid?.slice(0, 4)}-${sid?.slice(4, 6)}-${sid?.slice(6, 8)} ${sid?.slice(8)}Z`} subtitle="Red: temperature · Green: dewpoint · Faint diagonals: isotherms (0 °C highlighted) · Dashed brown: dry adiabats" />
            <CardBody><SkewT levels={snd.levels} lcl={d.lcl?.pressure_hpa} units={units} /><ProvenanceLine p={snd.provenance} /></CardBody>
          </Card>
          <Card>
            <CardHeader title="Wind" subtitle="Arrows point downwind" />
            <CardBody><WindProfile levels={snd.levels} units={units} /></CardBody>
          </Card>
          <Card>
            <CardHeader title="Derived diagnostics" subtitle="MetPy; from observed levels" />
            <CardBody className="space-y-1.5 text-xs">
              <Row k="Surface" v={`${c(d.surface?.temperature_c)} / Td ${c(d.surface?.dewpoint_c)} · ${fmt(d.surface?.pressure_hpa, 0)} hPa`} />
              <Row k="Freezing level" v={d.freezing_levels_m.length ? d.freezing_levels_m.map(z).join(", ") : "none (below 0 °C at surface or above top)"} />
              <Row k="−10 °C level" v={d.minus10c_levels_m.map(z).join(", ") || "—"} />
              <Row k="−20 °C level" v={d.minus20c_levels_m.map(z).join(", ") || "—"} />
              <Row k="LCL" v={d.lcl ? `${z(d.lcl.height_m)} · ${fmt(d.lcl.pressure_hpa, 0)} hPa · ${c(d.lcl.temperature_c)}` : "—"} />
              <Row k="Precipitable water" v={d.precipitable_water_mm == null ? "—" : units === "imperial" ? `${fmt(d.precipitable_water_mm / 25.4, 2)} in` : `${fmt(d.precipitable_water_mm, 1)} mm`} />
              <Row k="SBCAPE / CIN" v={`${fmt(d.sbcape_jkg, 0)} / ${fmt(d.sbcin_jkg, 0)} J/kg`} />
              <div className="border-t border-border pt-1.5">
                <div className="text-[10px] uppercase tracking-wider text-muted">Inversions (below 500 hPa)</div>
                {d.inversions.length === 0 && <div className="text-muted">None ≥ 0.5 °C</div>}
                {d.inversions.map((i, k) => <div key={k}>{z(i.base_m)}–{z(i.top_m)} · +{fmt(i.strength_c)} °C{i.surface_based ? " · surface-based" : ""}</div>)}
              </div>
              <details className="pt-1 text-[10px] text-muted"><summary className="cursor-pointer">Methods</summary>
                <ul className="mt-1 list-disc pl-4">{Object.entries(d.methods).map(([k, v]) => <li key={k}><b>{k}</b>: {v}</li>)}</ul></details>
              <p className="pt-1 text-[10px] text-muted">Heights are metres above sea level. Humidity at very cold temperatures is unreliable. The balloon drifts downwind; one sounding represents its region only broadly.</p>
            </CardBody>
          </Card>
        </div>
      )}
      {flOpt && fl && (
        <Card>
          <CardHeader title="Freezing level and −10 °C level, last 120 days (12Z)" subtitle={fl.method} />
          <CardBody><EChart option={flOpt} height={240} /><ProvenanceLine p={fl.provenance} /></CardBody>
        </Card>
      )}
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return <div className="flex justify-between gap-2"><span className="shrink-0 text-muted">{k}</span><span className="tabular text-right">{v}</span></div>;
}
