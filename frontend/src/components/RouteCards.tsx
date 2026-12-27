import type { Analysis } from "../api";
import { fmtHours, fmtTime, riskColor, riskLabel } from "../risk";

type Props = { data: Analysis; selected: number; onSelect: (id: number) => void };

export function RouteCards({ data, selected, onSelect }: Props) {
  return (
    <div className="cards">
      {data.routes.map((r) => {
        const m = r.metrics;
        const sel = r.id === selected;
        return (
          <button key={r.id} className={`card ${sel ? "sel" : ""}`} onClick={() => onSelect(r.id)} aria-pressed={sel}>
            <div className="card-top">
              <strong>Route {r.id + 1}</strong>
              {r.recommended && <span className="badge">Recommended</span>}
              <span className="pill" style={{ background: riskColor(m.worst_risk) }}>
                Worst: {riskLabel(m.worst_risk)}
              </span>
            </div>
            <div className="muted">{r.summary}</div>
            <div className="stats">
              <span><b>{Math.round(m.miles)}</b> mi</span>
              <span><b>{fmtHours(m.hours)}</b></span>
              <span>Arrive <b>{fmtTime(r.arrival)}</b></span>
            </div>
            <div className="exposure">
              {[["No Travel", m.no_travel_miles], ["Severe", m.severe_miles], ["High", m.high_miles]].map(([n, v]) => (
                <span key={n as string}><b>{Math.round(v as number)}</b> mi {n}</span>
              ))}
              <span>Avg risk <b>{m.avg_risk === null ? "–" : m.avg_risk.toFixed(2)}</b>/4</span>
            </div>
            {m.forecast_coverage < 0.999 && <div className="warn">Forecast covers only {Math.round(m.forecast_coverage * 100)}% of this route.</div>}
            {r.recommended && <div className="reason">{data.reason}</div>}
          </button>
        );
      })}
    </div>
  );
}
