import type { Analysis, Metrics, Route } from "./api";

const metrics = (over: Partial<Metrics> = {}): Metrics => ({
  miles: 1000, hours: 19.5, no_travel_miles: 0, severe_miles: 0, high_miles: 0, moderate_miles: 0,
  low_miles: 1000, avg_risk: 0, worst_risk: 0, forecast_coverage: 1, ...over,
});

const route = (id: number, over: Partial<Route> = {}, m: Partial<Metrics> = {}): Route => ({
  id, summary: `via I-${id}`, geometry: [[-87, 41], [-104, 39]], arrival: "2027-01-01T12:00:00Z",
  recommended: false, metrics: metrics(m), checkpoints: [], ...over,
});

export const analysis: Analysis = {
  recommended_id: 1,
  reason: "50 mi of Severe weather vs 150 mi on the next best route.",
  corridor: [[41, -87]],
  routes: [
    route(0, {}, { severe_miles: 150, worst_risk: 3, avg_risk: 0.6 }),
    route(1, { recommended: true }, { severe_miles: 50, high_miles: 25, worst_risk: 3, avg_risk: 0.4, forecast_coverage: 0.6 }),
    route(2, {}, { no_travel_miles: 40, worst_risk: 4, avg_risk: 0.9 }),
  ],
};
