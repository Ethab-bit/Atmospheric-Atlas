"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { RegionRef, UnitSystem } from "./api";

export interface DateRange { preset: "1" | "5" | "10" | "20" | "30" | "custom"; start: string; end: string }

interface AtlasState {
  region: RegionRef | null;
  setRegion: (r: RegionRef | null) => void;
  range: DateRange;
  setRange: (r: DateRange) => void;
  units: UnitSystem;
  setUnits: (u: UnitSystem) => void;
  recent: RegionRef[];
  compare: RegionRef[];
  toggleCompare: (r: RegionRef) => void;
  hydrated: boolean;
}

const Ctx = createContext<AtlasState | null>(null);

// nClimDiv is published monthly with a short lag; default the end of the window to the last complete year.
export function presetRange(preset: DateRange["preset"], lastYear = new Date().getUTCFullYear() - 1): DateRange {
  if (preset === "custom") return { preset, start: `${lastYear - 29}-01`, end: `${lastYear}-12` };
  const n = Number(preset);
  return { preset, start: `${lastYear - n + 1}-01`, end: `${lastYear}-12` };
}

function load<T>(k: string, d: T): T {
  try {
    const v = localStorage.getItem(k);
    return v ? (JSON.parse(v) as T) : d;
  } catch {
    return d;
  }
}

export function AtlasProvider({ children }: { children: React.ReactNode }) {
  const [region, setRegionState] = useState<RegionRef | null>(null);
  const [range, setRangeState] = useState<DateRange>({ preset: "30", start: "", end: "" });
  const [units, setUnitsState] = useState<UnitSystem>("imperial");
  const [recent, setRecent] = useState<RegionRef[]>([]);
  const [compare, setCompare] = useState<RegionRef[]>([]);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- hydrate persisted UI state once on mount
    setRegionState(load("atlas.region", null));
    setRangeState(load("atlas.range", presetRange("30")));
    setUnitsState(load("atlas.units", "imperial"));
    setRecent(load("atlas.recent", []));
    setCompare(load("atlas.compare", []));
    setHydrated(true);
  }, []);

  const setRegion = useCallback((r: RegionRef | null) => {
    setRegionState(r);
    localStorage.setItem("atlas.region", JSON.stringify(r));
    if (r) {
      setRecent((prev) => {
        const next = [r, ...prev.filter((x) => x.id !== r.id)].slice(0, 8);
        localStorage.setItem("atlas.recent", JSON.stringify(next));
        return next;
      });
    }
  }, []);
  const setRange = useCallback((r: DateRange) => {
    setRangeState(r);
    localStorage.setItem("atlas.range", JSON.stringify(r));
  }, []);
  const setUnits = useCallback((u: UnitSystem) => {
    setUnitsState(u);
    localStorage.setItem("atlas.units", JSON.stringify(u));
  }, []);
  const toggleCompare = useCallback((r: RegionRef) => {
    setCompare((prev) => {
      const next = prev.some((x) => x.id === r.id) ? prev.filter((x) => x.id !== r.id) : [...prev, r].slice(0, 8);
      localStorage.setItem("atlas.compare", JSON.stringify(next));
      return next;
    });
  }, []);

  const value = useMemo(
    () => ({ region, setRegion, range, setRange, units, setUnits, recent, compare, toggleCompare, hydrated }),
    [region, setRegion, range, setRange, units, setUnits, recent, compare, toggleCompare, hydrated],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAtlas() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useAtlas outside provider");
  return c;
}
