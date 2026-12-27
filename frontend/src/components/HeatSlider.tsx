import type { Heat } from "../api";

type Props = { heat: Heat | null; loading: boolean; hour: number; onHour: (h: number) => void; show: boolean; onShow: (v: boolean) => void };

export function HeatSlider({ heat, loading, hour, onHour, show, onShow }: Props) {
  const when = heat ? new Date(new Date(heat.start).getTime() + hour * 3600e3) : null;
  return (
    <div className="slider" role="group" aria-label="Weather heatmap">
      <div className="slider-top">
        <label className="switch"><input type="checkbox" checked={show} onChange={(e) => onShow(e.target.checked)} /> Weather heatmap</label>
        <span className="muted">
          {loading ? "Loading forecast…" : when ? `${when.toLocaleString(undefined, { weekday: "short", hour: "numeric" })} · +${hour}h` : "Run a search to see the forecast"}
        </span>
      </div>
      <input type="range" min={0} max={48} value={hour} disabled={!heat || !show} aria-label="Forecast hour, 0 to 48"
        onChange={(e) => onHour(Number(e.target.value))} />
      <div className="legend">
        {["Low", "Moderate", "High", "Severe", "No Travel"].map((l, i) => (
          <span key={l}><i style={{ background: ["#1f9d62", "#e3b505", "#f08a24", "#dc3545", "#7a1fa2"][i] }} />{l}</span>
        ))}
      </div>
    </div>
  );
}
