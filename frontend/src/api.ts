export type Place = { label: string; lat: number; lon: number };
export type Checkpoint = {
  mile: number; lat: number; lon: number; eta: string; segment_miles: number;
  wind: number | null; rain: number | null; snow: number | null; risk: number | null;
};
export type Metrics = {
  miles: number; hours: number; no_travel_miles: number; severe_miles: number; high_miles: number;
  moderate_miles: number; low_miles: number; avg_risk: number | null; worst_risk: number | null; forecast_coverage: number;
};
export type Route = {
  id: number; summary: string; geometry: [number, number][]; arrival: string; recommended: boolean;
  metrics: Metrics; checkpoints: Checkpoint[];
};
export type Analysis = { routes: Route[]; recommended_id: number; reason: string; corridor: [number, number][] };
export type Heat = { start: string; points: { lat: number; lon: number; risk: number[] }[] };
export type Query = { origin: Place; destination: Place; departure: string; loadLb: number; interval: 10 | 25 | 50 };

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";

async function call<T>(path: string, init?: RequestInit, signal?: AbortSignal): Promise<T> {
  const r = await fetch(BASE + path, { ...init, signal, headers: { "Content-Type": "application/json" } });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.error ?? `Request failed (${r.status})`);
  return body as T;
}
const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const geocode = (q: string, s?: AbortSignal) => call<Place[]>(`/api/geocode?q=${encodeURIComponent(q)}`, undefined, s);

export const analyze = (q: Query) =>
  call<Analysis>("/api/analyze", post({
    origin: q.origin, destination: q.destination, departure_time: q.departure,
    load_lb: q.loadLb, interval_miles: q.interval,
  }));

export const heatmap = (points: [number, number][], loadLb: number) =>
  call<Heat>("/api/heatmap", post({ points, load_lb: loadLb }));
