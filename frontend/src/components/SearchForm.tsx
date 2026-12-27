import { useState } from "react";
import type { Place, Query } from "../api";
import { PlaceInput } from "./PlaceInput";

const localInput = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
const defaultDeparture = () => { const d = new Date(Date.now() + 3600e3); d.setMinutes(0, 0, 0); return localInput(d); };

export function SearchForm({ busy, onSubmit }: { busy: boolean; onSubmit: (q: Query) => void }) {
  const [origin, setOrigin] = useState<Place | null>(null);
  const [destination, setDestination] = useState<Place | null>(null);
  const [departure, setDeparture] = useState(defaultDeparture);
  const [load, setLoad] = useState("40000");
  const [interval, setInterval] = useState<10 | 25 | 50>(25);

  const ready = origin && destination && departure && Number(load) >= 0 && load !== "";
  return (
    <form className="form" onSubmit={(e) => {
      e.preventDefault();
      if (origin && destination)
        onSubmit({ origin, destination, departure: new Date(departure).toISOString(), loadLb: Number(load), interval });
    }}>
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
      <PlaceInput label="Destination" value={destination} onChange={setDestination} />
      <div className="row">
        <div className="field">
          <label htmlFor="dep">Departure</label>
          <input id="dep" type="datetime-local" required value={departure} onChange={(e) => setDeparture(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="load">Load (lb)</label>
          <input id="load" type="number" min={0} step={500} required value={load} onChange={(e) => setLoad(e.target.value)} />
        </div>
      </div>
      <div className="field">
        <span className="lbl">Checkpoint every</span>
        <div className="seg" role="radiogroup" aria-label="Checkpoint interval">
          {([10, 25, 50] as const).map((n) => (
            <button type="button" key={n} role="radio" aria-checked={interval === n}
              className={interval === n ? "on" : ""} onClick={() => setInterval(n)}>{n} mi</button>
          ))}
        </div>
      </div>
      <button className="primary" disabled={!ready || busy}>{busy ? "Analyzing weather…" : "Find safest route"}</button>
    </form>
  );
}
