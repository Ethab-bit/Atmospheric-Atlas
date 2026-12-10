"use client";

import { useEffect, useState } from "react";
import useSWR from "swr";
import { FileDown, Plus, Trash2 } from "lucide-react";
import { RegionSearch } from "@/components/region-search";
import { PageTitle } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Input, Label, Textarea } from "@/components/ui/input";
import { api, fetcher, qs, type RegionRef } from "@/lib/api";
import { useQueryParam } from "@/lib/hooks";
import { useAtlas, type DateRange } from "@/lib/store";

interface Item { id: number; kind: string; title: string; config: Record<string, unknown>; created_at: string }
interface Project { id: number; name: string; description: string; notes: string; start_date: string | null; end_date: string | null; regions: RegionRef[]; items: Item[]; n_items: number; updated_at: string }

export default function Projects() {
  const qp = useQueryParam("id");
  const { setRegion, setRange, units } = useAtlas();
  const { data: list, mutate: ml } = useSWR<Project[]>("/api/projects", fetcher);
  const [sel, setSel] = useState<number | null>(null);
  useEffect(() => { if (qp) setSel(Number(qp)); }, [qp]); // eslint-disable-line react-hooks/set-state-in-effect
  const { data: p, mutate } = useSWR<Project>(sel ? `/api/projects/${sel}` : null, fetcher);
  const [draft, setDraft] = useState<Project | null>(null);
  useEffect(() => { setDraft(p ?? null); }, [p]); // eslint-disable-line react-hooks/set-state-in-effect
  const [newName, setNewName] = useState("");

  const create = async () => {
    const r = await api<Project>("/api/projects", { method: "POST", body: JSON.stringify({ name: newName || "Untitled project" }) });
    setNewName("");
    await ml();
    setSel(r.id);
  };
  const saveDraft = async (d: Project) => {
    await api(`/api/projects/${d.id}`, { method: "PUT", body: JSON.stringify({ name: d.name, description: d.description, notes: d.notes,
      start_date: d.start_date || null, end_date: d.end_date || null, region_ids: d.regions.map((r) => r.id) }) });
    mutate();
    ml();
  };
  const addNote = async () => {
    if (!p) return;
    await api(`/api/projects/${p.id}/items`, { method: "POST", body: JSON.stringify({ kind: "document", title: prompt("Document title") || "Document", config: { url: prompt("Link (URL) to supporting document") || "" } }) });
    mutate();
  };

  return (
    <div className="space-y-4">
      <PageTitle title="Research Projects" subtitle="Group regions, periods, saved charts, notes, documents and reports. Example: Colorado River Basin Atmospheric Assessment." />
      <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
        <Card>
          <CardHeader title="Projects" />
          <CardBody className="space-y-2">
            <div className="flex gap-2"><Input placeholder="New project name" value={newName} onChange={(e) => setNewName(e.target.value)} /><Button size="icon" onClick={create}><Plus size={14} /></Button></div>
            {list?.map((x) => (
              <button key={x.id} onClick={() => setSel(x.id)} className={`block w-full rounded px-2 py-1.5 text-left text-xs hover:bg-panel-2 ${sel === x.id ? "bg-accent-soft" : ""}`}>
                <div>{x.name}</div><div className="text-[10px] text-muted">{x.regions.length} regions · {x.n_items} items</div>
              </button>
            ))}
          </CardBody>
        </Card>
        {draft ? (
          <div className="space-y-4">
            <Card>
              <CardHeader title="Project details" right={<div className="flex gap-2">
                <Button size="sm" onClick={() => saveDraft(draft)}>Save</Button>
                <Button size="sm" variant="ghost" onClick={async () => { await api(`/api/projects/${draft.id}`, { method: "DELETE" }); setSel(null); ml(); }}><Trash2 size={13} /></Button>
              </div>} />
              <CardBody className="grid gap-3 md:grid-cols-2">
                <div><Label>Name</Label><Input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></div>
                <div className="grid grid-cols-2 gap-2">
                  <div><Label>Start</Label><Input type="date" className="[color-scheme:dark]" value={draft.start_date ?? ""} onChange={(e) => setDraft({ ...draft, start_date: e.target.value })} /></div>
                  <div><Label>End</Label><Input type="date" className="[color-scheme:dark]" value={draft.end_date ?? ""} onChange={(e) => setDraft({ ...draft, end_date: e.target.value })} /></div>
                </div>
                <div className="md:col-span-2"><Label>Description</Label><Textarea rows={2} value={draft.description} onChange={(e) => setDraft({ ...draft, description: e.target.value })} /></div>
                <div className="md:col-span-2">
                  <Label>Regions</Label>
                  <div className="flex flex-wrap items-center gap-2">
                    {draft.regions.map((r) => (
                      <span key={r.id} className="inline-flex items-center gap-1 rounded-full border border-border-strong px-2 py-0.5 text-xs">
                        <button onClick={() => setRegion(r)} className="hover:text-accent">{r.name}</button>
                        <button onClick={() => setDraft({ ...draft, regions: draft.regions.filter((x) => x.id !== r.id) })} className="text-muted">×</button>
                      </span>
                    ))}
                    <RegionSearch onPick={(r) => !draft.regions.some((x) => x.id === r.id) && setDraft({ ...draft, regions: [...draft.regions, r] })} placeholder="Add region…" />
                  </div>
                </div>
                <div className="md:col-span-2"><Label>Research notes</Label><Textarea rows={5} value={draft.notes} onChange={(e) => setDraft({ ...draft, notes: e.target.value })} /></div>
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Saved items" subtitle="Charts and comparisons saved from analysis pages; documents; reports" right={<Button size="sm" variant="outline" onClick={addNote}><Plus size={13} /> Link document</Button>} />
              <CardBody className="space-y-1 text-xs">
                {!p?.items.length && <span className="text-muted">Nothing saved yet. Use “Save to project” on Historical Analysis or Regional Comparison.</span>}
                {p?.items.map((i) => {
                  const cfg = i.config as { region?: RegionRef; range?: DateRange; url?: string };
                  return (
                    <div key={i.id} className="flex items-center justify-between rounded px-2 py-1.5 hover:bg-panel-2">
                      <div className="flex items-center gap-2"><Badge>{i.kind}</Badge>
                        {cfg.url ? <a href={cfg.url} target="_blank" rel="noreferrer" className="text-accent">{i.title}</a> :
                          <button className="hover:text-accent" onClick={() => { if (cfg.region) setRegion(cfg.region); if (cfg.range) setRange(cfg.range); }}>{i.title}</button>}
                      </div>
                      <div className="flex items-center gap-3 text-[10px] text-muted">
                        {cfg.region && cfg.range && cfg.region.kind !== "custom" && (
                          <a className="inline-flex items-center gap-1 text-accent" href={`/api/reports/region/${cfg.region.id}.pdf?${qs({ start: cfg.range.start, end: cfg.range.end, units })}`} target="_blank" rel="noreferrer"><FileDown size={11} /> PDF</a>
                        )}
                        {new Date(i.created_at).toLocaleDateString()}
                        <button onClick={async () => { await api(`/api/projects/${p.id}/items/${i.id}`, { method: "DELETE" }); mutate(); }}><Trash2 size={12} /></button>
                      </div>
                    </div>
                  );
                })}
              </CardBody>
            </Card>
          </div>
        ) : <div className="rounded-lg border border-dashed border-border-strong p-6 text-xs text-muted">Select or create a project.</div>}
      </div>
    </div>
  );
}
