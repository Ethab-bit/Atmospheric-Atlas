"use client";

import useSWR from "swr";
import { PageTitle } from "@/components/states";
import { Badge, DataTypeBadge } from "@/components/ui/badge";
import { Card, CardBody } from "@/components/ui/card";
import { fetcher } from "@/lib/api";

interface Src {
  id: string; name: string; provider: string; data_type: string; status: string; url: string; access_method: string; authentication: string;
  spatial_coverage: string; temporal_coverage: string; update_frequency: string; spatial_resolution: string; temporal_resolution: string;
  variables: string[]; license: string; citation: string; limitations: string[]; est_cost: string;
}

export default function Sources() {
  const { data } = useSWR<Src[]>("/api/sources", fetcher);
  const integ = data?.filter((s) => s.status === "integrated") ?? [], planned = data?.filter((s) => s.status === "planned") ?? [];
  return (
    <div className="space-y-4">
      <PageTitle title="Data Sources" subtitle="Central registry. Every chart, layer and export links back to one of these entries. 'Integrated' means an adapter fetches real data from the source today." />
      <div className="text-[10px] font-semibold uppercase tracking-wider text-muted">Integrated ({integ.length})</div>
      <div className="grid gap-3 lg:grid-cols-2">
        {integ.map((s) => (
          <Card key={s.id}>
            <CardBody className="space-y-2 text-xs">
              <div className="flex items-start justify-between gap-2">
                <div><div className="text-sm font-semibold">{s.name}</div><div className="text-muted">{s.provider}</div></div>
                <div className="flex gap-1"><DataTypeBadge type={s.data_type} /><Badge tone="ok">integrated</Badge></div>
              </div>
              <dl className="grid grid-cols-[120px_1fr] gap-x-3 gap-y-1">
                {([["Access", s.access_method], ["Authentication", s.authentication], ["Coverage", s.spatial_coverage], ["Period", s.temporal_coverage],
                  ["Updates", s.update_frequency], ["Spatial res.", s.spatial_resolution], ["Temporal res.", s.temporal_resolution],
                  ["Variables", s.variables.join(", ")], ["License", s.license], ["Est. cost", s.est_cost]] as const).map(([k, v]) => (
                  <div key={k} className="contents"><dt className="text-muted">{k}</dt><dd>{v}</dd></div>
                ))}
              </dl>
              {s.limitations.length > 0 && <ul className="list-disc space-y-0.5 pl-4 text-[11px] text-muted">{s.limitations.map((l) => <li key={l}>{l}</li>)}</ul>}
              {s.citation && <div className="text-[11px] text-muted">Cite: {s.citation}</div>}
              <a href={s.url} target="_blank" rel="noreferrer" className="text-accent">{s.url}</a>
            </CardBody>
          </Card>
        ))}
      </div>
      <div className="pt-2 text-[10px] font-semibold uppercase tracking-wider text-muted">Planned ({planned.length})</div>
      <Card>
        <CardBody className="p-0">
          <table className="w-full text-xs">
            <tbody>
              {planned.map((s) => (
                <tr key={s.id} className="border-b border-border">
                  <td className="px-4 py-2 font-medium">{s.name}</td><td>{s.provider}</td><td><DataTypeBadge type={s.data_type} /></td>
                  <td className="text-muted">{s.access_method}</td><td className="text-muted">{s.authentication}</td>
                  <td className="pr-4"><a href={s.url} target="_blank" rel="noreferrer" className="text-accent">docs</a></td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardBody>
      </Card>
    </div>
  );
}
