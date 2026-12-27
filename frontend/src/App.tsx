import { useRef, useState } from "react";
import { analyze, heatmap, type Analysis, type Heat, type Query } from "./api";
import { HeatSlider } from "./components/HeatSlider";
import { MapView } from "./components/MapView";
import { RouteCards } from "./components/RouteCards";
import { SearchForm } from "./components/SearchForm";

export default function App() {
  const [data, setData] = useState<Analysis | null>(null);
  const [selected, setSelected] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [heat, setHeat] = useState<Heat | null>(null);
  const [heatBusy, setHeatBusy] = useState(false);
  const [hour, setHour] = useState(0);
  const [showHeat, setShowHeat] = useState(true);
  const run = useRef(0);

  async function submit(q: Query) {
    const id = ++run.current;
    setBusy(true); setError(""); setHeat(null); setHour(0);
    try {
      const a = await analyze(q);
      if (id !== run.current) return;
      setData(a); setSelected(a.recommended_id); setBusy(false);
      setHeatBusy(true);
      const h = await heatmap(a.corridor, q.loadLb);
      if (id === run.current) setHeat(h);
    } catch (e) {
      if (id === run.current) setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      if (id === run.current) { setBusy(false); setHeatBusy(false); }
    }
  }

  return (
    <div className="app">
      <aside className="panel">
        <header>
          <h1>Weather-aware routing</h1>
          <p className="muted">Pick the safest of three routes, using the forecast at the time your truck actually gets there.</p>
        </header>
        <SearchForm busy={busy} onSubmit={submit} />
        {error && <div className="error" role="alert">{error}</div>}
        {busy && <div className="skeleton" aria-hidden />}
        {data && <RouteCards data={data} selected={selected} onSelect={setSelected} />}
        {data && <p className="foot muted">Times shown in your local time zone. Duration includes a 10% truck factor.</p>}
      </aside>
      <main>
        <MapView data={data} selected={selected} onSelect={setSelected} heat={heat} hour={hour} showHeat={showHeat} />
        <HeatSlider heat={heat} loading={heatBusy} hour={hour} onHour={setHour} show={showHeat} onShow={setShowHeat} />
      </main>
    </div>
  );
}
