"use client";

import { CalendarRange, MapPinned } from "lucide-react";
import { presetRange, useAtlas, type DateRange } from "@/lib/store";
import { RegionSearch } from "./region-search";
import { Badge } from "./ui/badge";

const PRESETS: DateRange["preset"][] = ["1", "5", "10", "20", "30", "custom"];

export function TopBar() {
  const { region, range, setRange, units, setUnits } = useAtlas();
  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-4 border-b border-border bg-bg/90 px-5 backdrop-blur">
      <RegionSearch />
      <div className="flex min-w-0 items-center gap-2 text-xs">
        <MapPinned size={14} className="text-accent" />
        {region ? (
          <>
            <span className="truncate font-medium">{region.name}</span>
            <Badge>{region.kind}</Badge>
          </>
        ) : (
          <span className="text-muted">No region selected</span>
        )}
      </div>
      <div className="ml-auto flex items-center gap-3">
        <div className="flex items-center gap-1.5">
          <CalendarRange size={14} className="text-muted" />
          <div className="flex overflow-hidden rounded-md border border-border-strong">
            {PRESETS.map((p) => (
              <button key={p} onClick={() => setRange(p === "custom" ? { ...range, preset: "custom" } : presetRange(p))}
                className={`px-2 py-1 text-[11px] ${range.preset === p ? "bg-accent-soft text-fg" : "text-muted hover:text-fg"}`}>
                {p === "custom" ? "Custom" : `${p}Y`}
              </button>
            ))}
          </div>
          <input type="month" value={range.start} min="1895-01" onChange={(e) => setRange({ ...range, preset: "custom", start: e.target.value })}
            className="h-7 rounded border border-border-strong bg-bg px-1.5 text-[11px] text-fg [color-scheme:dark]" aria-label="Start month" />
          <span className="text-muted">–</span>
          <input type="month" value={range.end} onChange={(e) => setRange({ ...range, preset: "custom", end: e.target.value })}
            className="h-7 rounded border border-border-strong bg-bg px-1.5 text-[11px] text-fg [color-scheme:dark]" aria-label="End month" />
        </div>
        <div className="flex overflow-hidden rounded-md border border-border-strong">
          {(["imperial", "metric"] as const).map((u) => (
            <button key={u} onClick={() => setUnits(u)} className={`px-2 py-1 text-[11px] ${units === u ? "bg-accent-soft text-fg" : "text-muted hover:text-fg"}`}>
              {u === "imperial" ? "in / °F" : "mm / °C"}
            </button>
          ))}
        </div>
      </div>
    </header>
  );
}
