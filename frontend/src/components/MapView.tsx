import type * as GeoJSON from "geojson";
import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, Map } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { useEffect, useRef } from "react";
import type { Analysis, Heat } from "../api";
import { fmtTime, riskColor, riskLabel } from "../risk";

type Props = {
  data: Analysis | null; selected: number; onSelect: (id: number) => void;
  heat: Heat | null; hour: number; showHeat: boolean;
};
maplibregl.setWorkerUrl(workerUrl);
const EMPTY = { type: "FeatureCollection", features: [] } as GeoJSON.FeatureCollection;

export function MapView({ data, selected, onSelect, heat, hour, showHeat }: Props) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<Map | undefined>(undefined);
  const ready = useRef(false);
  const pending = useRef<(() => void)[]>([]);
  const popup = useRef(new maplibregl.Popup({ closeButton: false, offset: 10 }));
  const latest = useRef({ onSelect });
  useEffect(() => { latest.current = { onSelect }; });

  useEffect(() => {
    ready.current = false; // StrictMode mounts twice; the flag must belong to this map instance
    pending.current = [];
    const m = new maplibregl.Map({
      container: el.current!, style: "https://tiles.openfreemap.org/styles/positron",
      center: [-96, 38.5], zoom: 3.6, attributionControl: { compact: true },
    });
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    m.on("load", () => {
      for (const id of ["heat", "routes", "points"]) m.addSource(id, { type: "geojson", data: EMPTY });
      m.addLayer({
        id: "heat", type: "heatmap", source: "heat", maxzoom: 12,
        paint: {
          "heatmap-weight": ["interpolate", ["linear"], ["get", "risk"], 0, 0.15, 1, 0.4, 2, 0.65, 3, 0.9, 4, 1],
          "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 3, 28, 6, 60, 9, 110],
          "heatmap-intensity": 1,
          "heatmap-opacity": 0.7,
          "heatmap-color": ["interpolate", ["linear"], ["heatmap-density"],
            0, "rgba(31,157,98,0)", 0.15, "rgba(31,157,98,0.55)", 0.4, "rgba(227,181,5,0.7)",
            0.65, "rgba(240,138,36,0.8)", 0.85, "rgba(220,53,69,0.9)", 1, "rgba(122,31,162,0.95)"],
        },
      });
      m.addLayer({ id: "routes-casing", type: "line", source: "routes", layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": "#fff", "line-width": ["case", ["get", "sel"], 9, 6] } });
      m.addLayer({ id: "routes", type: "line", source: "routes", layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": ["case", ["get", "sel"], "#1b1b1b", "#8b8f98"], "line-width": ["case", ["get", "sel"], 5, 3.5] } });
      m.addLayer({ id: "points", type: "circle", source: "points", paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 4, 8, 7, 12, 9],
        "circle-color": ["get", "color"], "circle-stroke-color": "#fff", "circle-stroke-width": 2 } });
      m.on("click", "routes", (e) => { const id = e.features?.[0]?.properties?.id; if (id !== undefined) latest.current.onSelect(Number(id)); });
      m.on("mouseenter", "routes", () => (m.getCanvas().style.cursor = "pointer"));
      m.on("mouseleave", "routes", () => (m.getCanvas().style.cursor = ""));
      m.on("mouseenter", "points", (e) => {
        const p = e.features![0].properties!;
        m.getCanvas().style.cursor = "pointer";
        const num = (v: unknown, u: string) => (v === null || v === "null" ? "–" : `${Number(v).toFixed(2).replace(/\.?0+$/, "")} ${u}`);
        popup.current.setLngLat((e.features![0].geometry as GeoJSON.Point).coordinates as [number, number])
          .setHTML(`<div class="pop"><b>Mile ${p.mile}</b> · ${fmtTime(p.eta)}<br>
            <span class="dot" style="background:${p.color}"></span><b>${riskLabel(p.risk === "null" ? null : Number(p.risk))}</b><br>
            Wind ${num(p.wind, "mph")}<br>Rain ${num(p.rain, "in/hr")}<br>Snow ${num(p.snow, "in/hr")}</div>`)
          .addTo(m);
      });
      m.on("mouseleave", "points", () => { m.getCanvas().style.cursor = ""; popup.current.remove(); });
      ready.current = true;
      pending.current.splice(0).forEach((f) => f());
    });
    map.current = m;
    return () => m.remove();
  }, []);

  const whenReady = (fn: (m: Map) => void) => {
    const m = map.current!;
    if (ready.current) fn(m); else pending.current.push(() => fn(m));
  };

  // routes + checkpoints
  useEffect(() => {
    whenReady((m) => {
      const routes: GeoJSON.Feature[] = [], pts: GeoJSON.Feature[] = [];
      const ordered = [...(data?.routes ?? [])].sort((a, b) => Number(a.id === selected) - Number(b.id === selected));
      for (const r of ordered) {
        const sel = r.id === selected;
        routes.push({ type: "Feature", properties: { id: r.id, sel }, geometry: { type: "LineString", coordinates: r.geometry } });
        if (sel) for (const c of r.checkpoints)
          pts.push({ type: "Feature", geometry: { type: "Point", coordinates: [c.lon, c.lat] },
            properties: { mile: c.mile, eta: c.eta, wind: c.wind, rain: c.rain, snow: c.snow, risk: c.risk, color: riskColor(c.risk) } });
      }
      (m.getSource("routes") as GeoJSONSource).setData({ type: "FeatureCollection", features: routes });
      (m.getSource("points") as GeoJSONSource).setData({ type: "FeatureCollection", features: pts });
    });
  }, [data, selected]);

  // fit bounds only when a new analysis arrives
  useEffect(() => {
    if (!data) return;
    const b = new maplibregl.LngLatBounds();
    data.routes.forEach((r) => r.geometry.forEach((c) => b.extend(c)));
    map.current!.fitBounds(b, { padding: { top: 60, bottom: 130, left: 60, right: 60 }, duration: 900 });
  }, [data]);

  // heatmap: swap properties only, geometry is static
  useEffect(() => {
    whenReady((m) => {
      m.setLayoutProperty("heat", "visibility", showHeat ? "visible" : "none");
      if (!showHeat) return;
      (m.getSource("heat") as GeoJSONSource).setData({
        type: "FeatureCollection",
        features: (heat?.points ?? []).map((p) => ({ type: "Feature", properties: { risk: p.risk[hour] ?? 0 },
          geometry: { type: "Point", coordinates: [p.lon, p.lat] } })),
      });
    });
  }, [heat, hour, showHeat]);

  return <div ref={el} className="map" />;
}
