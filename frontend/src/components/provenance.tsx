"use client";

import * as Tooltip from "@radix-ui/react-tooltip";
import { Info } from "lucide-react";
import type { Provenance } from "@/lib/api";
import { DataTypeBadge } from "./ui/badge";

/** Compact source line shown under every metric / chart; hover for full provenance. */
export function ProvenanceLine({ p, period, units }: { p?: Provenance | null; period?: string; units?: string }) {
  if (!p) return null;
  return (
    <Tooltip.Provider delayDuration={150}>
      <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[10px] text-muted">
        <DataTypeBadge type={p.data_type} />
        <span>{p.source_name}</span>
        {period && <span>· {period}</span>}
        {units && <span>· {units}</span>}
        <Tooltip.Root>
          <Tooltip.Trigger asChild>
            <button className="inline-flex items-center gap-0.5 text-accent hover:underline" aria-label="Provenance details">
              <Info size={11} /> provenance
            </button>
          </Tooltip.Trigger>
          <Tooltip.Portal>
            <Tooltip.Content side="top" align="start" className="z-50 max-w-md rounded-md border border-border-strong bg-panel p-3 text-[11px] leading-relaxed text-fg shadow-xl">
              <ProvenanceDetail p={p} />
            </Tooltip.Content>
          </Tooltip.Portal>
        </Tooltip.Root>
      </div>
    </Tooltip.Provider>
  );
}

export function ProvenanceDetail({ p }: { p: Provenance }) {
  return (
    <div className="space-y-1.5">
      <div className="font-semibold">{p.source_name}</div>
      <Row k="Type" v={p.data_type.replace("_", " ")} />
      <Row k="Version" v={p.dataset_version} />
      <Row k="Retrieved" v={new Date(p.retrieved_at).toISOString().replace("T", " ").slice(0, 16) + " UTC"} />
      <Row k="Units" v={`${p.original_units || "—"} → ${p.output_units || "—"}`} />
      <Row k="Resolution" v={`${p.spatial_resolution}; ${p.temporal_resolution}`} />
      <div className="break-all text-muted">{p.url}</div>
      {p.processing.length > 0 && (
        <div>
          <div className="text-muted">Processing</div>
          <ul className="list-disc pl-4">{p.processing.map((x) => <li key={x}>{x}</li>)}</ul>
        </div>
      )}
      {p.limitations.length > 0 && (
        <div>
          <div className="text-muted">Limitations</div>
          <ul className="list-disc pl-4">{p.limitations.map((x) => <li key={x}>{x}</li>)}</ul>
        </div>
      )}
      {p.citation && <div className="text-muted">Cite: {p.citation}</div>}
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex gap-2">
      <span className="w-20 shrink-0 text-muted">{k}</span>
      <span>{v || "—"}</span>
    </div>
  );
}
