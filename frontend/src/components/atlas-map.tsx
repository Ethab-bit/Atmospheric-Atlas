"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, Map as MLMap, StyleSpecification } from "maplibre-gl";
import { Layers, PenTool, X, Check } from "lucide-react";
import { api, qs, type RegionRef } from "@/lib/api";
import { useAtlas } from "@/lib/store";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Input } from "./ui/input";

const BASEMAP = process.env.NEXT_PUBLIC_BASEMAP_STYLE ?? "https://tiles.openfreemap.org/styles/dark";
const DEMO_STATES = (process.env.NEXT_PUBLIC_DEMO_STATES ?? "UT,CO,ID").split(",");

const FALLBACK_STYLE: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "bg", type: "background", paint: { "background-color": "#070d18" } }],
};

interface LayerMeta { id: string; name: string; status: "available" | "planned"; source_id: string; units?: string }
interface PrismMeta { image_url: string; coordinates: [number, number][]; legend: { value: number; color: string }[]; units: string; attribution: string }

type Toggle = Record<string, boolean>;
const DEFAULT_TOGGLES: Toggle = {
  terrain: true, "prism-ppt-annual": true, "prism-tmean-annual": false, "boundaries-state": true,
  "boundaries-county": true, "stations-ghcnd": false, "stations-igra2": true,
  "boundaries-huc8": false, "stations-snotel": false, "stations-usgs": false,
};

export function AtlasMap({ height = 560, compact = false }: { height?: number | string; compact?: boolean }) {
  const { region, setRegion, units } = useAtlas();
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<MLMap | null>(null);
  const [ready, setReady] = useState(false);
  const [layersReady, setLayersReady] = useState(false);
  const [layers, setLayers] = useState<LayerMeta[]>([]);
  const [toggles, setToggles] = useState<Toggle>(DEFAULT_TOGGLES);
  const [panel, setPanel] = useState(!compact);
  const [legend, setLegend] = useState<Record<string, PrismMeta>>({});
  const [basemapOk, setBasemapOk] = useState(true);
  const [drawing, setDrawing] = useState(false);
  const [pts, setPts] = useState<[number, number][]>([]);
  const [polyName, setPolyName] = useState("");
  const drawingRef = useRef(false);
  useEffect(() => { drawingRef.current = drawing; }, [drawing]);

  // --- init map
  useEffect(() => {
    if (!el.current) return;
    maplibregl.setWorkerUrl(`${window.location.origin}/maplibre-gl-worker.mjs`);
    let cancelled = false;
    (async () => {
      let style: StyleSpecification | string = FALLBACK_STYLE;
      try {
        const r = await fetch(BASEMAP, { method: "GET" });
        if (r.ok) style = BASEMAP; else setBasemapOk(false);
      } catch {
        setBasemapOk(false);
      }
      if (cancelled || !el.current) return;
      const m = new maplibregl.Map({
        container: el.current, style, center: [-111.5, 41.5], zoom: compact ? 4.3 : 4.8,
        attributionControl: { compact: true }, doubleClickZoom: false,
      });
      m.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), "top-right");
      m.addControl(new maplibregl.ScaleControl({ unit: "imperial" }), "bottom-right");
      m.on("load", () => { map.current = m; setReady(true); });
      m.on("error", (e) => console.warn("map error", e.error?.message ?? e));
      (window as unknown as { __atlasMap?: MLMap }).__atlasMap = m;
    })();
    api<LayerMeta[]>("/api/layers").then(setLayers).catch(() => {});
    return () => { cancelled = true; map.current?.remove(); map.current = null; };
  }, [compact]);

  // --- static layers
  useEffect(() => {
    const m = map.current;
    if (!ready || !m) return;
    const firstSymbol = m.getStyle().layers.find((l) => l.type === "symbol")?.id;

    m.addSource("terrain", {
      type: "raster-dem", tiles: ["https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"],
      encoding: "terrarium", tileSize: 256, maxzoom: 13,
      attribution: '<a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md">Terrain: Mapzen/AWS (USGS 3DEP, SRTM)</a>',
    });
    m.addLayer({ id: "terrain", type: "hillshade", source: "terrain",
      paint: { "hillshade-exaggeration": 0.45, "hillshade-shadow-color": "#02050b", "hillshade-highlight-color": "#3a4d6e", "hillshade-accent-color": "#0b1322" } }, firstSymbol);

    (async () => {
      for (const [id, v] of [["prism-ppt-annual", "ppt"], ["prism-tmean-annual", "tmean"]] as const) {
        try {
          const meta = await api<PrismMeta>(`/api/layers/prism/${v}/14`);
          setLegend((l) => ({ ...l, [id]: meta }));
          if (!m.getSource(id)) {
            m.addSource(id, { type: "image", url: window.location.origin + meta.image_url, coordinates: meta.coordinates as [[number, number], [number, number], [number, number], [number, number]] });
            m.addLayer({ id, type: "raster", source: id, paint: { "raster-opacity": 0.72, "raster-resampling": "nearest" },
              layout: { visibility: DEFAULT_TOGGLES[id] ? "visible" : "none" } }, firstSymbol);
          }
        } catch {}
      }
      const states = await api<GeoJSON.FeatureCollection>(`/api/regions/geojson?${qs({ kind: "state", simplify: 0.02 })}`);
      m.addSource("states", { type: "geojson", data: states, promoteId: "id" });
      m.addLayer({ id: "states-fill", type: "fill", source: "states", paint: { "fill-color": "#5b8def",
        "fill-opacity": ["case", ["boolean", ["feature-state", "hover"], false], 0.08, 0] } });
      m.addLayer({ id: "boundaries-state", type: "line", source: "states",
        paint: { "line-color": ["case", ["in", ["get", "code"], ["literal", DEMO_STATES]], "#9db8f2", "#4a5f85"],
          "line-width": ["case", ["in", ["get", "code"], ["literal", DEMO_STATES]], 1.3, 0.7] } });
      const counties = await api<GeoJSON.FeatureCollection>(`/api/regions/geojson?${qs({ kind: "county", state: DEMO_STATES.join(","), simplify: 0.004 })}`);
      m.addSource("counties", { type: "geojson", data: counties, promoteId: "id" });
      m.addLayer({ id: "counties-fill", type: "fill", source: "counties", paint: { "fill-color": "#5b8def",
        "fill-opacity": ["case", ["boolean", ["feature-state", "hover"], false], 0.12, 0] } });
      m.addLayer({ id: "boundaries-county", type: "line", source: "counties", paint: { "line-color": "#3c5278", "line-width": 0.4 } });

      const huc8 = await api<GeoJSON.FeatureCollection>(`/api/regions/geojson?${qs({ kind: "huc8", simplify: 0.004 })}`);
      m.addSource("huc8", { type: "geojson", data: huc8, promoteId: "id" });
      m.addLayer({ id: "huc8-fill", type: "fill", source: "huc8", layout: { visibility: "none" }, paint: { "fill-color": "#58b4c9",
        "fill-opacity": ["case", ["boolean", ["feature-state", "hover"], false], 0.14, 0] } });
      m.addLayer({ id: "boundaries-huc8", type: "line", source: "huc8", layout: { visibility: "none" }, paint: { "line-color": "#58b4c9", "line-width": 0.8, "line-opacity": 0.8 } });

      const igra = await api<GeoJSON.FeatureCollection>(`/api/stations?${qs({ network: "igra2", active_since: 2020 })}`);
      m.addSource("igra", { type: "geojson", data: igra });
      m.addLayer({ id: "stations-igra2", type: "circle", source: "igra", paint: { "circle-radius": 5, "circle-color": "#d9a441",
        "circle-stroke-color": "#060b14", "circle-stroke-width": 1.5 } });
      for (const [net, color, radius] of [["snotel", "#e6ebf2", 3.5], ["usgs", "#58b4c9", 3]] as const) {
        api<GeoJSON.FeatureCollection>(`/api/stations?${qs({ network: net })}`).then((fc) => {
          if (m.getSource(net)) return;
          m.addSource(net, { type: "geojson", data: fc });
          m.addLayer({ id: `stations-${net}`, type: "circle", source: net, layout: { visibility: "none" },
            paint: { "circle-radius": radius, "circle-color": color, "circle-stroke-color": "#060b14", "circle-stroke-width": 1 } }, "selected-fill");
          setToggles((t) => ({ ...t })); // re-apply visibility now that the layer exists
        }).catch(() => {});
      }
      m.addSource("ghcnd", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
      m.addLayer({ id: "stations-ghcnd", type: "circle", source: "ghcnd", layout: { visibility: "none" },
        paint: { "circle-radius": 3, "circle-color": "#4fae8a", "circle-opacity": 0.9, "circle-stroke-color": "#060b14", "circle-stroke-width": 0.8 } });
      m.addSource("selected", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
      m.addLayer({ id: "selected-fill", type: "fill", source: "selected", paint: { "fill-color": "#5b8def", "fill-opacity": 0.1 } });
      m.addLayer({ id: "selected-line", type: "line", source: "selected", paint: { "line-color": "#ffffff", "line-width": 2 } });
      m.addSource("draw", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
      m.addLayer({ id: "draw-line", type: "line", source: "draw", paint: { "line-color": "#d9a441", "line-width": 2, "line-dasharray": [2, 1] } });
      m.addLayer({ id: "draw-pts", type: "circle", source: "draw", filter: ["==", "$type", "Point"], paint: { "circle-radius": 4, "circle-color": "#d9a441" } });

      let hover: { src: string; id: number } | null = null;
      for (const [layer, src] of [["huc8-fill", "huc8"], ["counties-fill", "counties"], ["states-fill", "states"]] as const) {
        m.on("mousemove", layer, (e) => {
          const f = e.features?.[0];
          if (!f) return;
          if (hover) m.setFeatureState({ source: hover.src, id: hover.id }, { hover: false });
          hover = { src, id: f.id as number };
          m.setFeatureState({ source: src, id: hover.id }, { hover: true });
          m.getCanvas().style.cursor = drawingRef.current ? "crosshair" : "pointer";
        });
        m.on("mouseleave", layer, () => {
          if (hover) m.setFeatureState({ source: hover.src, id: hover.id }, { hover: false });
          hover = null;
          m.getCanvas().style.cursor = drawingRef.current ? "crosshair" : "";
        });
      }
      setLayersReady(true);
    })();
  }, [ready]);

  // --- click: select region / inspect station
  useEffect(() => {
    const m = map.current;
    if (!ready || !m) return;
    const onClick = async (e: maplibregl.MapMouseEvent) => {
      if (drawingRef.current) {
        setPts((p) => [...p, [Number(e.lngLat.lng.toFixed(5)), Number(e.lngLat.lat.toFixed(5))]]);
        return;
      }
      const st = m.queryRenderedFeatures(e.point, { layers: ["stations-igra2", "stations-ghcnd", "stations-snotel", "stations-usgs"].filter((l) => m.getLayer(l)) });
      if (st.length) {
        const p = st[0].properties as Record<string, string | number>;
        const net = ({ igra2: "Radiosonde (IGRA2)", ghcnd: "GHCN-Daily station", snotel: "SNOTEL snowpack site", usgs: "USGS streamflow gauge" } as Record<string, string>)[String(p.network)];
        const link = ({ igra2: `/profiles?station=${p.id}`, ghcnd: `/precipitation?station=${p.id}`, snotel: `/water?tab=snow&site=${p.id}`, usgs: `/water?tab=flow&site=${p.id}` } as Record<string, string>)[String(p.network)];
        new maplibregl.Popup({ closeButton: true, maxWidth: "280px" }).setLngLat(e.lngLat).setHTML(
          `<div style="font-weight:600">${p.name}</div><div style="color:#8b9ab0">${net} · ${p.id}</div>
           <div>Record ${p.first_year}–${p.last_year}${p.elevation_m && p.elevation_m !== "null" ? ` · ${Math.round(Number(p.elevation_m))} m` : ""}</div>
           <a href="${link}" style="color:#5b8def">Open data →</a>`).addTo(m);
        return;
      }
      const countyVisible = m.getLayoutProperty("boundaries-county", "visibility") !== "none";
      const hucVisible = m.getLayer("boundaries-huc8") && m.getLayoutProperty("boundaries-huc8", "visibility") !== "none";
      // Selection precedence: watershed (when shown) > county (when shown) > state.
      const order = [...(hucVisible ? ["huc8-fill"] : []), ...(countyVisible ? ["counties-fill"] : []), "states-fill"];
      const f = order.map((l) => m.queryRenderedFeatures(e.point, { layers: [l] })).find((x) => x.length) ?? [];
      if (f.length) {
        const p = f[0].properties as RegionRef;
        setRegion({ id: p.id, kind: p.kind, code: p.code, name: p.name, state: p.state });
      }
      const rows = await api<RegionRef[]>(`/api/regions/at?${qs({ lon: e.lngLat.lng, lat: e.lngLat.lat })}`).catch(() => []);
      new maplibregl.Popup({ maxWidth: "260px" }).setLngLat(e.lngLat).setHTML(
        `<div style="color:#8b9ab0">${e.lngLat.lat.toFixed(4)}°, ${e.lngLat.lng.toFixed(4)}°</div>` +
        (rows.length ? rows.map((r) => `<div>${r.name} <span style="color:#8b9ab0">(${r.kind})</span></div>`).join("") : "<div>Outside loaded regions</div>")).addTo(m);
    };
    m.on("click", onClick);
    return () => { m.off("click", onClick); };
  }, [ready, setRegion]);

  // --- selected region outline + GHCN stations within it
  useEffect(() => {
    const m = map.current;
    if (!layersReady || !m || !region) return;
    let alive = true;
    api<{ geometry: GeoJSON.Geometry; bbox: [number, number, number, number] }>(`/api/regions/${region.id}`).then((r) => {
      if (!alive) return;
      (m.getSource("selected") as GeoJSONSource | undefined)?.setData({ type: "Feature", properties: {}, geometry: r.geometry });
      m.fitBounds([[r.bbox[0], r.bbox[1]], [r.bbox[2], r.bbox[3]]], { padding: 40, duration: 600, maxZoom: 9 });
    }).catch(() => {});
    api<GeoJSON.FeatureCollection>(`/api/stations?${qs({ region_id: region.id, network: "ghcnd", min_years: 20, active_since: 2020 })}`)
      .then((fc) => { if (alive) (m.getSource("ghcnd") as GeoJSONSource | undefined)?.setData(fc); }).catch(() => {});
    return () => { alive = false; };
  }, [layersReady, region]);

  // --- toggles
  useEffect(() => {
    const m = map.current;
    if (!layersReady || !m) return;
    for (const [id, on] of Object.entries(toggles)) {
      if (m.getLayer(id)) m.setLayoutProperty(id, "visibility", on ? "visible" : "none");
    }
    if (m.getLayer("huc8-fill")) m.setLayoutProperty("huc8-fill", "visibility", toggles["boundaries-huc8"] ? "visible" : "none");
  }, [toggles, layersReady, legend]);

  // --- drawing preview
  useEffect(() => {
    const m = map.current;
    const src = m?.getSource("draw") as GeoJSONSource | undefined;
    if (!src) return;
    const feats: GeoJSON.Feature[] = pts.map((c) => ({ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: c } }));
    if (pts.length > 1) feats.push({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [...pts, pts[0]] } });
    src.setData({ type: "FeatureCollection", features: feats });
  }, [pts]);

  const finishPolygon = useCallback(async () => {
    if (pts.length < 3) return;
    const ring = [...pts, pts[0]];
    try {
      const r = await api<RegionRef>("/api/regions", { method: "POST", body: JSON.stringify({ name: polyName || "Custom region", geometry: { type: "Polygon", coordinates: [ring] } }) });
      setRegion(r);
    } catch (e) {
      alert((e as Error).message);
    }
    setDrawing(false);
    setPts([]);
    setPolyName("");
  }, [pts, polyName, setRegion]);

  const prism = toggles["prism-ppt-annual"] ? legend["prism-ppt-annual"] : toggles["prism-tmean-annual"] ? legend["prism-tmean-annual"] : null;
  const toDisp = (v: number, u: string) => (units === "imperial" ? (u === "mm" ? v / 25.4 : v * 1.8 + 32) : v);
  const dispUnit = (u: string) => (units === "imperial" ? (u === "mm" ? "in" : "°F") : u === "degC" ? "°C" : u);

  return (
    <div className="relative overflow-hidden rounded-lg border border-border" style={{ height }}>
      <div ref={el} className="h-full w-full" />
      {!basemapOk && (
        <div className="absolute bottom-8 right-3 z-10 rounded bg-panel/90 px-2 py-1 text-[10px] text-warn">Basemap unreachable; showing data layers only</div>
      )}
      <div className="absolute left-3 top-3 z-10 flex gap-2">
        <Button size="sm" variant="subtle" onClick={() => setPanel((p) => !p)}><Layers size={13} /> Layers</Button>
        {!compact && !drawing && <Button size="sm" variant="subtle" onClick={() => { setDrawing(true); setPts([]); }}><PenTool size={13} /> Draw region</Button>}
      </div>
      {drawing && (
        <div className="absolute left-1/2 top-3 z-10 flex -translate-x-1/2 items-center gap-2 rounded-md border border-border-strong bg-panel/95 px-3 py-2 text-xs shadow-xl">
          <span className="text-muted">Click to add vertices ({pts.length})</span>
          <Input value={polyName} onChange={(e) => setPolyName(e.target.value)} placeholder="Region name" className="h-7 w-40" />
          <Button size="sm" disabled={pts.length < 3} onClick={finishPolygon}><Check size={13} /> Save</Button>
          <Button size="sm" variant="ghost" onClick={() => { setDrawing(false); setPts([]); }}><X size={13} /></Button>
        </div>
      )}
      {panel && (
        <div className="absolute left-3 top-12 z-10 max-h-[calc(100%-5rem)] w-64 overflow-y-auto rounded-md border border-border-strong bg-panel/95 p-3 text-xs shadow-xl">
          <div className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">Map layers</div>
          {layers.filter((l) => l.status === "available").map((l) => (
            <label key={l.id} className="flex cursor-pointer items-center gap-2 py-1">
              <input type="checkbox" checked={!!toggles[l.id]} className="accent-[#5b8def]"
                onChange={(e) => setToggles((t) => {
                  const n = { ...t, [l.id]: e.target.checked };
                  if (e.target.checked && l.id === "prism-ppt-annual") n["prism-tmean-annual"] = false;
                  if (e.target.checked && l.id === "prism-tmean-annual") n["prism-ppt-annual"] = false;
                  return n;
                })} />
              <span>{l.name}</span>
            </label>
          ))}
          <div className="mb-1 mt-3 text-[10px] font-semibold uppercase tracking-wider text-muted">Planned</div>
          {layers.filter((l) => l.status === "planned").map((l) => (
            <div key={l.id} className="flex items-center justify-between py-0.5 text-muted/70">
              <span>{l.name}</span><Badge tone="warn">planned</Badge>
            </div>
          ))}
          <p className="mt-3 text-[10px] leading-snug text-muted">Click a watershed (when shown), county or state to select it. Click a site for its data. GHCN stations show for the selected region (≥20-yr record, active since 2020).</p>
        </div>
      )}
      {prism && (
        <div className="absolute bottom-8 left-3 z-10 rounded-md border border-border-strong bg-panel/95 p-2.5 text-[10px]">
          <div className="mb-1 font-medium text-fg">{toggles["prism-ppt-annual"] ? "Annual precipitation" : "Mean temperature"}, 1991–2020 normal</div>
          <div className="flex h-2.5 w-52 overflow-hidden rounded-sm">
            {prism.legend.map((s) => <div key={s.value} className="flex-1" style={{ background: s.color }} />)}
          </div>
          <div className="mt-0.5 flex w-52 justify-between text-muted">
            {prism.legend.map((s) => <span key={s.value}>{Math.round(toDisp(s.value, prism.units))}</span>)}
          </div>
          <div className="mt-1 text-muted">{dispUnit(prism.units)} · PRISM 4 km (modeled from stations) · {prism.attribution.split(",").slice(0, 2).join(",")}</div>
        </div>
      )}
    </div>
  );
}
