"use client";

import { useEffect, useRef, useState } from "react";
import { MapPin, Search } from "lucide-react";
import { api, qs, type RegionRef } from "@/lib/api";
import { useAtlas } from "@/lib/store";

/** Search states/counties by name or code, or enter "lat, lon" to resolve the containing county. */
export function RegionSearch({ onPick, placeholder = "Search state, county, watershed, or lat, lon" }: { onPick?: (r: RegionRef) => void; placeholder?: string }) {
  const { setRegion } = useAtlas();
  const [q, setQ] = useState("");
  const [res, setRes] = useState<RegionRef[]>([]);
  const [open, setOpen] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const t = setTimeout(async () => {
      setErr(null);
      const s = q.trim();
      if (s.length < 2) return setRes([]);
      const m = s.match(/^(-?\d+(\.\d+)?)\s*[, ]\s*(-?\d+(\.\d+)?)$/);
      try {
        if (m) {
          const lat = Number(m[1]), lon = Number(m[3]);
          const rows = await api<RegionRef[]>(`/api/regions/at?${qs({ lat, lon })}`);
          setRes(rows);
          if (!rows.length) setErr("Coordinate is outside the contiguous US regions loaded.");
        } else {
          setRes(await api<RegionRef[]>(`/api/regions?${qs({ q: s, limit: 12 })}`));
        }
      } catch (e) {
        setErr((e as Error).message);
      }
    }, 200);
    return () => clearTimeout(t);
  }, [q]);

  useEffect(() => {
    const h = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);

  const pick = (r: RegionRef) => {
    (onPick ?? setRegion)(r);
    setQ("");
    setOpen(false);
  };

  return (
    <div ref={box} className="relative w-80">
      <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" />
      <input value={q} onChange={(e) => { setQ(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)}
        placeholder={placeholder}
        className="h-8 w-full rounded-md border border-border-strong bg-bg pl-8 pr-2 text-xs placeholder:text-muted/70 focus:border-accent focus:outline-none" />
      {open && (res.length > 0 || err) && (
        <div className="absolute z-50 mt-1 max-h-80 w-full overflow-y-auto rounded-md border border-border-strong bg-panel shadow-2xl">
          {err && <div className="px-3 py-2 text-[11px] text-warn">{err}</div>}
          {res.map((r) => (
            <button key={r.id} onClick={() => pick(r)} className="flex w-full items-center gap-2 px-3 py-1.5 text-left text-xs hover:bg-panel-2">
              <MapPin size={12} className="text-muted" />
              <span className="flex-1">{r.name}</span>
              <span className="text-[10px] uppercase text-muted">{r.kind}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
