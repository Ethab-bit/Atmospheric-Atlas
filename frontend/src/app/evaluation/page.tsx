"use client";

import { useEffect, useMemo, useState } from "react";
import useSWR from "swr";
import { Plus, X } from "lucide-react";
import { Metric } from "@/components/metric";
import { ProvenanceLine } from "@/components/provenance";
import { RegionSearch } from "@/components/region-search";
import { ErrorNote, Loading, PageTitle } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { ResidualBars, TargetControlScatter } from "@/components/water-charts";
import { api, fetcher, qs, type RegionRef, type StationCollection, type TargetControl, type TCMember } from "@/lib/api";
import { useAtlas } from "@/lib/store";
import { cn, fmt } from "@/lib/utils";

const METRICS = [
  { id: "apr1_swe", label: "April 1 SWE", kind: "snotel", seasonal: false },
  { id: "peak_swe", label: "Peak SWE", kind: "snotel", seasonal: false },
  { id: "season_precip", label: "Seasonal precipitation (SNOTEL gauge)", kind: "snotel", seasonal: true },
  { id: "runoff_volume", label: "Water-year runoff volume", kind: "usgs", seasonal: false },
  { id: "season_flow", label: "Seasonal mean flow", kind: "usgs", seasonal: true },
  { id: "season_precip", label: "Seasonal precipitation (nClimDiv state/county)", kind: "region", seasonal: true },
] as const;
const MONTHS = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep"];
const MONTH_NUM = [10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9];

// Illustrative only: two Bear River headwater sites vs two sites in the adjacent Franklin/Emigrant area.
// Real stations, but not a vetted design; whether either group was ever seeded is not checked here.
const EXAMPLE = {
  metric: 0,
  target: [{ kind: "snotel", id: "517:UT:SNTL", label: "Hayden Fork" }, { kind: "snotel", id: "579:UT:SNTL", label: "Lily Lake" }] as TCMember[],
  control: [{ kind: "snotel", id: "484:ID:SNTL", label: "Franklin Basin" }, { kind: "snotel", id: "471:ID:SNTL", label: "Emigrant Summit" }] as TCMember[],
};

export default function Evaluation() {
  const { region: globalRegion, units, hydrated } = useAtlas();
  const [mi, setMi] = useState(0);
  const metric = METRICS[mi];
  const [browse, setBrowse] = useState<RegionRef | null>(null);
  useEffect(() => { if (hydrated && !browse && globalRegion) setBrowse(globalRegion); }, [hydrated, globalRegion, browse]); // eslint-disable-line react-hooks/set-state-in-effect
  const [target, setTarget] = useState<TCMember[]>([]);
  const [control, setControl] = useState<TCMember[]>([]);
  const [months, setMonths] = useState<number[]>([11, 12, 1, 2, 3]);
  const [startWy, setStartWy] = useState("");
  const [endWy, setEndWy] = useState("");
  const [effect, setEffect] = useState("");
  const [res, setRes] = useState<TargetControl | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const net = metric.kind === "region" ? null : metric.kind;
  const { data: sites, isLoading } = useSWR<StationCollection>(browse && net ? `/api/stations?${qs({ region_id: browse.id, network: net })}` : null, fetcher, { revalidateOnFocus: false });
  const list = useMemo(() => (sites?.features ?? []).map((f) => f.properties).sort((a, b) => a.name.localeCompare(b.name)), [sites]);

  const inAny = (id: string) => target.some((m) => m.id === id) || control.some((m) => m.id === id);
  const add = (g: "t" | "c", m: TCMember) => { if (inAny(m.id)) return; (g === "t" ? setTarget : setControl)((x) => [...x, m]); setRes(null); };
  const changeMetric = (i: number) => { if (METRICS[i].kind !== metric.kind) { setTarget([]); setControl([]); } setMi(i); setRes(null); };

  async function run() {
    setBusy(true); setErr(null); setRes(null);
    try {
      setRes(await api<TargetControl>("/api/water/target-control", { method: "POST", body: JSON.stringify({
        metric: metric.id, target, control, months, units, start_wy: startWy ? Number(startWy) : null, end_wy: endWy ? Number(endWy) : null }) }));
    } catch (e) { setErr(e); } finally { setBusy(false); }
  }

  const eff = effect ? Number(effect) / 100 : null;
  const mdc = res ? Object.entries(res.detectable_change_fraction).map(([n, f]) => ({ n: Number(n), f })).sort((a, b) => a.n - b.n) : [];

  return (
    <div className="space-y-4">
      <PageTitle title="Evaluation Design"
        subtitle="Target/control calibration for designing an independent evaluation of a seeding program. Characterises how well control sites predict target sites in historical data, and how large a change a future comparison could detect. It does not estimate any seeding effect." />

      <div className="grid gap-4 xl:grid-cols-[380px_1fr]">
        <Card>
          <CardHeader title="Design" />
          <CardBody className="space-y-3">
            <div><Label>Response variable</Label>
              <Select value={mi} onChange={(e) => changeMetric(Number(e.target.value))} className="w-full">
                {METRICS.map((m, i) => <option key={i} value={i}>{m.label}</option>)}
              </Select></div>
            {metric.seasonal && <div><Label>Season (water-year months, all required)</Label>
              <div className="flex flex-wrap gap-1">{MONTH_NUM.map((m, i) => (
                <button key={m} onClick={() => { setMonths((x) => x.includes(m) ? x.filter((y) => y !== m) : [...x, m]); setRes(null); }}
                  className={cn("rounded border px-1.5 py-0.5 text-[11px]", months.includes(m) ? "border-accent bg-accent/15 text-fg" : "border-border text-muted")}>{MONTHS[i]}</button>))}
              </div></div>}
            <div className="grid grid-cols-2 gap-2">
              <div><Label>First water year</Label><Input value={startWy} onChange={(e) => setStartWy(e.target.value.replace(/\D/g, ""))} placeholder="all" /></div>
              <div><Label>Last water year</Label><Input value={endWy} onChange={(e) => setEndWy(e.target.value.replace(/\D/g, ""))} placeholder="all" /></div>
            </div>
            <div className="text-[11px] text-muted">Restrict to years before any seeding in either area. This tool does not know seeding history.</div>

            <div className="border-t border-border pt-3"><Label>Browse a region for {metric.kind === "region" ? "state/county members" : metric.kind === "snotel" ? "SNOTEL sites" : "USGS gauges"}</Label>
              <RegionSearch onPick={setBrowse} />
              {browse && <div className="mt-1 text-[11px] text-muted">Browsing: {browse.name}</div>}
            </div>
            {metric.kind === "region" ? (
              browse && <div className="flex gap-2">
                <Button size="sm" variant="outline" disabled={!["state", "county"].includes(browse.kind)} onClick={() => add("t", { kind: "region", id: String(browse.id), label: browse.name })}><Plus size={12} /> Target</Button>
                <Button size="sm" variant="outline" disabled={!["state", "county"].includes(browse.kind)} onClick={() => add("c", { kind: "region", id: String(browse.id), label: browse.name })}><Plus size={12} /> Control</Button>
                {!["state", "county"].includes(browse.kind) && <span className="text-[11px] text-muted">nClimDiv covers states and counties only.</span>}
              </div>
            ) : (
              <div className="max-h-56 overflow-auto rounded border border-border">
                {isLoading && <Loading label="Loading sites…" />}
                {!isLoading && browse && !list.length && <div className="p-2 text-[11px] text-muted">No sites in this region.</div>}
                {list.map((s) => (
                  <div key={s.id} className="flex items-center justify-between gap-2 border-b border-border px-2 py-1 text-[11px] last:border-0">
                    <span className="truncate">{s.name} <span className="text-muted">{s.id}</span></span>
                    <span className="flex shrink-0 gap-1">
                      <button disabled={inAny(s.id)} onClick={() => add("t", { kind: net!, id: s.id, label: s.name })} className="rounded border border-border px-1.5 text-muted hover:text-fg disabled:opacity-30">+T</button>
                      <button disabled={inAny(s.id)} onClick={() => add("c", { kind: net!, id: s.id, label: s.name })} className="rounded border border-border px-1.5 text-muted hover:text-fg disabled:opacity-30">+C</button>
                    </span>
                  </div>))}
              </div>
            )}
            <Group title="Target group" items={target} onRemove={(id) => { setTarget((x) => x.filter((m) => m.id !== id)); setRes(null); }} />
            <Group title="Control group" items={control} onRemove={(id) => { setControl((x) => x.filter((m) => m.id !== id)); setRes(null); }} />
            <div><Label>Effect size to test (%, optional)</Label><Input value={effect} onChange={(e) => setEffect(e.target.value.replace(/[^\d.]/g, ""))} placeholder="e.g. the effect a program claims" /></div>
            <div className="flex gap-2">
              <Button size="sm" onClick={run} disabled={busy || !target.length || !control.length || (metric.seasonal && !months.length)}>{busy ? "Computing…" : "Run calibration"}</Button>
              <Button size="sm" variant="outline" onClick={() => { setMi(EXAMPLE.metric); setTarget(EXAMPLE.target); setControl(EXAMPLE.control); setRes(null); }}>Load example</Button>
            </div>
            <div className="text-[10px] text-muted">The example uses real Bear River-area SNOTEL sites to show the workflow. It is not a vetted design.</div>
          </CardBody>
        </Card>

        <div className="space-y-4">
          {busy && <Loading label="Retrieving every member's full record from source…" />}
          {err != null && <ErrorNote error={err} />}
          {!res && !busy && err == null && <Card><CardBody className="text-xs text-muted">Choose a response variable, add at least one target and one control member, then run. Group values are the mean of members, computed only in years where every member reports; nothing is infilled.</CardBody></Card>}
          {res && <>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <Metric label="Common complete years" value={String(res.n_years)} sub={`${res.years[0]}–${res.years.at(-1)}`} />
              <Metric label="Correlation (r)" value={fmt(res.pearson_r, 2)} sub={`R² ${fmt(res.r_squared, 2)} · p ${res.p_value < 0.001 ? "<0.001" : fmt(res.p_value, 3)}`} />
              <Metric label="Residual SD" value={fmt(res.residual_sd, 2)} units={res.units} sub={`${fmt(res.residual_sd_pct_of_target_mean, 1)}% of target mean (${fmt(res.target_mean, 1)} ${res.units})`} />
              <Metric label="Target/control ratio" value={fmt(res.ratio_mean, 3)} sub={`CV ${fmt(res.ratio_cv, 2)} across years`} />
            </div>
            <Card>
              <CardHeader title="Minimum detectable change" subtitle={`Smallest change in target (as % of the calibration-period target mean) a future N-year comparison could detect, two-sided α=${res.alpha}, power ${res.power}.`} />
              <CardBody>
                <table className="w-full text-xs">
                  <thead className="text-left text-[10px] uppercase tracking-wider text-muted"><tr><th className="py-1">Future years (N)</th><th>Detectable change</th>{eff != null && <th>Can detect {effect}%?</th>}</tr></thead>
                  <tbody>{mdc.map((r) => (
                    <tr key={r.n} className="border-t border-border"><td className="tabular py-1">{r.n}</td><td className="tabular">±{fmt(r.f * 100, 1)}%</td>
                      {eff != null && <td className={r.f <= eff ? "text-ok" : "text-warn"}>{r.f <= eff ? "yes" : "no"}</td>}</tr>))}</tbody>
                </table>
                <p className="mt-2 text-[11px] text-muted">{res.method}</p>
              </CardBody>
            </Card>
            <div className="grid gap-4 2xl:grid-cols-2">
              <Card><CardHeader title={`Target vs control · ${res.metric_label}`} subtitle="Each point is one water year in the calibration period." />
                <CardBody><TargetControlScatter d={res} /></CardBody></Card>
              <Card><CardHeader title="Regression residuals by year" subtitle="Serial patterns here would violate the independence assumption behind the detectable-change estimate." />
                <CardBody><ResidualBars d={res} /></CardBody></Card>
            </div>
            <Card><CardHeader title="Scope and assumptions" />
              <CardBody className="space-y-2 text-[11px] text-muted">
                <p className="text-warn">{res.scope_note}</p>
                <ul className="list-disc space-y-1 pl-4">
                  <li>If any calibration year was seeded in the target or control area, the relationship is contaminated. Check program records and restrict the years.</li>
                  <li>Control sites downwind of a seeded target may themselves be affected. Choose upwind or well-separated controls.</li>
                  <li>The detectable-change estimate assumes independent, normally distributed residuals and a stable relationship over time. Real designs should also check for trends in the ratio.</li>
                  <li>Members included: {Object.entries({ ...res.member_years.target, ...res.member_years.control }).map(([k, v]) => `${k} (${v} yrs)`).join(", ")}.</li>
                </ul>
                {res.provenance.map((p) => <ProvenanceLine key={p.source_id + p.url} p={p} />)}
              </CardBody>
            </Card>
          </>}
        </div>
      </div>
    </div>
  );
}

function Group({ title, items, onRemove }: { title: string; items: TCMember[]; onRemove: (id: string) => void }) {
  return (
    <div><Label>{title} ({items.length})</Label>
      {items.length === 0 ? <div className="text-[11px] text-muted">None yet</div> : (
        <div className="flex flex-wrap gap-1">{items.map((m) => (
          <span key={m.id} className="flex items-center gap-1 rounded border border-border bg-bg px-1.5 py-0.5 text-[11px]">
            {m.label ?? m.id}<button onClick={() => onRemove(m.id)} className="text-muted hover:text-fg"><X size={11} /></button></span>))}
        </div>)}
    </div>
  );
}
