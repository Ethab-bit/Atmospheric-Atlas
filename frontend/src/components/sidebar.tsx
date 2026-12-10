"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity, BarChart3, Building2, Cloud, CloudRain, Database, Droplets, FileText, FlaskConical, GitCompare, Globe2, LayoutDashboard, Settings,
} from "lucide-react";
import { cn } from "@/lib/utils";

export const NAV = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/atlas", label: "Atmospheric Atlas", icon: Globe2 },
  { href: "/history", label: "Historical Analysis", icon: BarChart3 },
  { href: "/profiles", label: "Atmospheric Profiles", icon: Activity },
  { href: "/clouds", label: "Cloud Intelligence", icon: Cloud, planned: true },
  { href: "/precipitation", label: "Precipitation", icon: CloudRain },
  { href: "/water", label: "Water Resources", icon: Droplets },
  { href: "/evaluation", label: "Evaluation Design", icon: FlaskConical },
  { href: "/compare", label: "Regional Comparison", icon: GitCompare },
  { href: "/market", label: "Market Intelligence", icon: Building2 },
  { href: "/reports", label: "Reports", icon: FileText },
  { href: "/sources", label: "Data Sources", icon: Database },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar({ brand }: { brand: string }) {
  const path = usePathname();
  return (
    <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col border-r border-border bg-panel/80">
      <div className="flex h-14 items-center gap-2.5 border-b border-border px-4">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden>
          <circle cx="12" cy="12" r="10" stroke="#5b8def" strokeWidth="1.4" />
          <ellipse cx="12" cy="12" rx="4.5" ry="10" stroke="#5b8def" strokeWidth="1" opacity="0.7" />
          <path d="M2 12h20M4 7h16M4 17h16" stroke="#5b8def" strokeWidth="0.9" opacity="0.55" />
        </svg>
        <div className="leading-tight">
          <div className="text-[13px] font-semibold tracking-wide">{brand}</div>
          <div className="text-[9px] uppercase tracking-[0.18em] text-muted">Atmospheric intelligence</div>
        </div>
      </div>
      <nav className="flex-1 overflow-y-auto px-2 py-3">
        {NAV.map(({ href, label, icon: Icon, planned }) => {
          const active = href === "/" ? path === "/" : path.startsWith(href);
          return (
            <Link key={href} href={href}
              className={cn("group mb-0.5 flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[12.5px] transition-colors",
                active ? "bg-accent-soft text-fg" : "text-muted hover:bg-panel-2 hover:text-fg")}>
              <Icon size={15} className={active ? "text-accent" : ""} />
              <span className="flex-1">{label}</span>
              {planned && <span className="rounded border border-warn/30 px-1 text-[8.5px] uppercase tracking-wide text-warn/80">Planned</span>}
            </Link>
          );
        })}
      </nav>
      <div className="border-t border-border px-4 py-3 text-[10px] leading-relaxed text-muted">
        Historical data only. No forecasts, no operational control.
        <Link href="/projects" className="mt-1 block text-accent hover:underline">Research projects →</Link>
      </div>
    </aside>
  );
}
