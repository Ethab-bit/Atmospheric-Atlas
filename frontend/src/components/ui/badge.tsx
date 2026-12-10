import { cn } from "@/lib/utils";

const tones: Record<string, string> = {
  default: "border-border-strong text-muted",
  accent: "border-accent/40 bg-accent-soft text-accent",
  warn: "border-warn/40 bg-warn/10 text-warn",
  ok: "border-ok/40 bg-ok/10 text-ok",
  danger: "border-danger/40 bg-danger/10 text-danger",
};

export function Badge({ children, tone = "default", className }: { children: React.ReactNode; tone?: keyof typeof tones; className?: string }) {
  return <span className={cn("inline-flex items-center rounded border px-1.5 py-px text-[10px] font-medium uppercase tracking-wide", tones[tone], className)}>{children}</span>;
}

/** Data-type badge: makes observed / gridded / model / reanalysis distinctions visible everywhere. */
export function DataTypeBadge({ type }: { type: string }) {
  const map: Record<string, [string, keyof typeof tones]> = {
    observed: ["Observed", "ok"],
    gridded_observation: ["Gridded observations", "accent"],
    model: ["Model", "warn"],
    reanalysis: ["Reanalysis", "warn"],
    derived: ["Derived", "default"],
    boundary: ["Boundary", "default"],
    demonstration: ["Demonstration data", "danger"],
  };
  const [label, tone] = map[type] ?? [type, "default"];
  return <Badge tone={tone}>{label}</Badge>;
}
