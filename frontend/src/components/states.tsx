import { AlertTriangle, Loader2, MousePointerClick } from "lucide-react";

export function Loading({ label = "Retrieving data from source…" }: { label?: string }) {
  return <div className="flex items-center gap-2 p-6 text-xs text-muted"><Loader2 size={14} className="animate-spin" />{label}</div>;
}

export function ErrorNote({ error }: { error: unknown }) {
  return (
    <div className="flex items-start gap-2 rounded-md border border-warn/30 bg-warn/5 p-3 text-xs text-warn">
      <AlertTriangle size={14} className="mt-px shrink-0" />
      <span>{(error as Error)?.message ?? "Request failed"}. No substitute values are shown.</span>
    </div>
  );
}

export function NoRegion() {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-dashed border-border-strong p-6 text-xs text-muted">
      <MousePointerClick size={15} /> Select a state, county or watershed with the search box or by clicking the map.
    </div>
  );
}

export function PageTitle({ title, subtitle, right }: { title: string; subtitle?: string; right?: React.ReactNode }) {
  return (
    <div className="mb-4 flex items-end justify-between gap-4">
      <div>
        <h1 className="text-lg font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-0.5 max-w-3xl text-xs text-muted">{subtitle}</p>}
      </div>
      {right}
    </div>
  );
}
