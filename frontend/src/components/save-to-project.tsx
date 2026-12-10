"use client";

import { useState } from "react";
import useSWR from "swr";
import { Save } from "lucide-react";
import { api, fetcher } from "@/lib/api";
import { Button } from "./ui/button";

export function SaveToProject({ kind, title, config }: { kind: "chart" | "map" | "export" | "report"; title: string; config: object }) {
  const { data } = useSWR<{ id: number; name: string }[]>("/api/projects", fetcher);
  const [open, setOpen] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const save = async (pid: number) => {
    await api(`/api/projects/${pid}/items`, { method: "POST", body: JSON.stringify({ kind, title, config }) });
    setMsg("Saved");
    setOpen(false);
    setTimeout(() => setMsg(null), 2000);
  };
  return (
    <div className="relative">
      <Button size="sm" variant="outline" onClick={() => setOpen((o) => !o)}><Save size={13} /> {msg ?? "Save to project"}</Button>
      {open && (
        <div className="absolute right-0 z-40 mt-1 w-64 rounded-md border border-border-strong bg-panel p-1 shadow-xl">
          {!data?.length && <div className="p-2 text-xs text-muted">No projects. Create one under Research projects.</div>}
          {data?.map((p) => <button key={p.id} onClick={() => save(p.id)} className="block w-full rounded px-2 py-1.5 text-left text-xs hover:bg-panel-2">{p.name}</button>)}
        </div>
      )}
    </div>
  );
}
