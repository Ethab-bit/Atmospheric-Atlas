"use client";

import { useRef, useState } from "react";
import useSWR from "swr";
import { Download, Plus, Trash2, Upload } from "lucide-react";
import { PageTitle } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Input, Label, Select, Textarea } from "@/components/ui/input";
import { api, fetcher } from "@/lib/api";

interface Org {
  id: number; name: string; category: string; geographic_coverage: string; website: string; contact: string; program_description: string;
  known_contract_value_usd: number | null; contract_start: string | null; contract_end: string | null; existing_contractors: string;
  funding_sources: string; source_links: string[]; verification_date: string | null; research_notes: string;
}
const EMPTY = { name: "", category: "water_authority", geographic_coverage: "", website: "", contact: "", program_description: "", known_contract_value_usd: "",
  contract_start: "", contract_end: "", existing_contractors: "", funding_sources: "", source_links: "", verification_date: "", research_notes: "" };

export default function Market() {
  const [cat, setCat] = useState("");
  const [q, setQ] = useState("");
  const { data: cats } = useSWR<string[]>("/api/market/categories", fetcher);
  const { data, mutate } = useSWR<Org[]>(`/api/market/organizations?category=${cat}&q=${encodeURIComponent(q)}`, fetcher);
  const [form, setForm] = useState<typeof EMPTY | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);

  const save = async () => {
    if (!form) return;
    const body = { ...form, known_contract_value_usd: form.known_contract_value_usd ? Number(form.known_contract_value_usd) : null,
      source_links: form.source_links.split(/[\s;]+/).filter(Boolean),
      ...Object.fromEntries(["contract_start", "contract_end", "verification_date"].map((k) => [k, (form as Record<string, string>)[k] || null])) };
    try {
      await api("/api/market/organizations", { method: "POST", body: JSON.stringify(body) });
      setForm(null);
      mutate();
    } catch (e) { setMsg((e as Error).message); }
  };
  const upload = async (f: File) => {
    const fd = new FormData();
    fd.append("file", f);
    const r = await fetch("/api/market/organizations/import", { method: "POST", body: fd });
    const j = await r.json();
    setMsg(`Imported ${j.imported} record(s)${j.errors?.length ? `; ${j.errors.length} error(s): ${j.errors.slice(0, 3).join("; ")}` : ""}`);
    mutate();
  };

  return (
    <div className="space-y-4">
      <PageTitle title="Market Intelligence" subtitle="Research database of agencies, water authorities, programs and procurement. Records are entered or imported by your team; nothing is pre-populated or inferred. Each record should carry source links and a verification date."
        right={<div className="flex gap-2">
          <Button size="sm" variant="outline" asChild><a href="/api/market/organizations/template.csv"><Download size={13} /> CSV template</a></Button>
          <Button size="sm" variant="outline" onClick={() => file.current?.click()}><Upload size={13} /> Import CSV</Button>
          <input ref={file} type="file" accept=".csv" className="hidden" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
          <Button size="sm" onClick={() => setForm({ ...EMPTY })}><Plus size={13} /> Add record</Button>
        </div>} />
      {msg && <div className="rounded-md border border-border-strong bg-panel p-2 text-xs">{msg}</div>}
      {form && (
        <Card>
          <CardHeader title="New record" />
          <CardBody className="grid gap-3 md:grid-cols-3">
            {(Object.keys(EMPTY) as (keyof typeof EMPTY)[]).map((k) => (
              <div key={k} className={["program_description", "research_notes"].includes(k) ? "md:col-span-3" : ""}>
                <Label>{k.replaceAll("_", " ")}</Label>
                {k === "category" ? (
                  <Select className="w-full" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                    {cats?.map((c) => <option key={c} value={c}>{c.replaceAll("_", " ")}</option>)}
                  </Select>
                ) : ["program_description", "research_notes"].includes(k) ? (
                  <Textarea rows={2} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
                ) : (
                  <Input type={k.includes("date") || k.startsWith("contract_") ? "date" : k === "known_contract_value_usd" ? "number" : "text"}
                    className="[color-scheme:dark]" value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })}
                    placeholder={k === "source_links" ? "URLs separated by spaces or ;" : ""} />
                )}
              </div>
            ))}
            <div className="flex gap-2 md:col-span-3">
              <Button size="sm" onClick={save} disabled={!form.name}>Save</Button>
              <Button size="sm" variant="ghost" onClick={() => setForm(null)}>Cancel</Button>
            </div>
          </CardBody>
        </Card>
      )}
      <Card>
        <CardHeader title={`Organizations and programs (${data?.length ?? 0})`} right={<div className="flex gap-2">
          <Input placeholder="Search name or coverage" value={q} onChange={(e) => setQ(e.target.value)} className="w-56" />
          <Select value={cat} onChange={(e) => setCat(e.target.value)}><option value="">All categories</option>{cats?.map((c) => <option key={c} value={c}>{c.replaceAll("_", " ")}</option>)}</Select>
        </div>} />
        <CardBody className="overflow-x-auto p-0">
          <table className="w-full text-xs">
            <thead className="text-left text-[10px] uppercase tracking-wider text-muted">
              <tr className="border-b border-border"><th className="px-4 py-2">Name</th><th>Category</th><th>Coverage</th><th>Contract value</th><th>Term</th><th>Contractors</th><th>Sources</th><th>Verified</th><th /></tr>
            </thead>
            <tbody>
              {data?.length === 0 && <tr><td colSpan={9} className="px-4 py-6 text-center text-muted">No records yet. Add one or import a CSV.</td></tr>}
              {data?.map((o) => (
                <tr key={o.id} className="border-b border-border align-top hover:bg-panel-2/50">
                  <td className="px-4 py-2"><div className="font-medium">{o.website ? <a href={o.website} target="_blank" rel="noreferrer" className="hover:text-accent">{o.name}</a> : o.name}</div>
                    <div className="max-w-sm text-[11px] text-muted">{o.program_description}</div></td>
                  <td><Badge>{o.category.replaceAll("_", " ")}</Badge></td>
                  <td>{o.geographic_coverage}</td>
                  <td className="tabular">{o.known_contract_value_usd != null ? `$${o.known_contract_value_usd.toLocaleString()}` : "—"}</td>
                  <td className="tabular">{o.contract_start ?? ""}{o.contract_end ? ` → ${o.contract_end}` : ""}</td>
                  <td>{o.existing_contractors}</td>
                  <td>{o.source_links.map((s, i) => <a key={s} href={s} target="_blank" rel="noreferrer" className="mr-1 text-accent">[{i + 1}]</a>)}{!o.source_links.length && <span className="text-warn">none</span>}</td>
                  <td className="tabular">{o.verification_date ?? <span className="text-warn">unverified</span>}</td>
                  <td className="pr-3"><button onClick={async () => { await api(`/api/market/organizations/${o.id}`, { method: "DELETE" }); mutate(); }} className="text-muted hover:text-danger"><Trash2 size={13} /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardBody>
      </Card>
      <p className="text-[11px] text-muted">Planned: integrations with SAM.gov, state procurement portals and public-records sources. Until then, every entry is only as reliable as its cited source.</p>
    </div>
  );
}
