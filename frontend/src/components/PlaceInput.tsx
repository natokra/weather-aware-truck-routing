import { useEffect, useId, useRef, useState } from "react";
import { geocode, type Place } from "../api";

type Props = { label: string; value: Place | null; onChange: (p: Place | null) => void };

export function PlaceInput({ label, value, onChange }: Props) {
  const id = useId();
  const [text, setText] = useState(value?.label ?? "");
  const [options, setOptions] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const ctl = useRef<AbortController | undefined>(undefined);

  useEffect(() => {
    if (value || text.trim().length < 3) return;
    const t = setTimeout(() => {
      ctl.current?.abort();
      ctl.current = new AbortController();
      geocode(text.trim(), ctl.current.signal).then((o) => { setOptions(o); setActive(-1); }).catch(() => {});
    }, 300);
    return () => clearTimeout(t);
  }, [text, value]);

  const pick = (p: Place) => { setText(p.label); onChange(p); setOpen(false); };

  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id} value={text} autoComplete="off" placeholder="City or address" role="combobox"
        aria-expanded={open && options.length > 0} aria-controls={`${id}-list`} aria-autocomplete="list"
        onChange={(e) => { setText(e.target.value); onChange(null); setOpen(true); if (e.target.value.trim().length < 3) setOptions([]); }}
        onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 120)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, options.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
          else if (e.key === "Enter" && open && options[active]) { e.preventDefault(); pick(options[active]); }
          else if (e.key === "Escape") setOpen(false);
        }}
      />
      {open && options.length > 0 && (
        <ul id={`${id}-list`} role="listbox" className="options">
          {options.map((o, i) => (
            <li key={i} role="option" aria-selected={i === active} className={i === active ? "active" : ""}
              onMouseDown={() => pick(o)}>{o.label}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
