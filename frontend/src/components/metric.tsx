import type { Provenance } from "@/lib/api";
import { ProvenanceLine } from "./provenance";
import { Card } from "./ui/card";

export function Metric({ label, value, units, sub, p, period }: {
  label: string; value: string; units?: string; sub?: React.ReactNode; p?: Provenance | null; period?: string;
}) {
  return (
    <Card className="p-3.5">
      <div className="text-[10px] font-semibold uppercase tracking-[0.08em] text-muted">{label}</div>
      <div className="mt-1.5 flex items-baseline gap-1">
        <span className="tabular text-2xl font-semibold tracking-tight">{value}</span>
        {units && <span className="text-xs text-muted">{units}</span>}
      </div>
      {sub && <div className="mt-0.5 text-[11px] text-muted">{sub}</div>}
      <ProvenanceLine p={p} period={period} />
    </Card>
  );
}
