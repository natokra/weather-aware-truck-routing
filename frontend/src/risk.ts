export const RISK = [
  { label: "Low", color: "#1f9d62" },
  { label: "Moderate", color: "#e3b505" },
  { label: "High", color: "#f08a24" },
  { label: "Severe", color: "#dc3545" },
  { label: "No Travel", color: "#7a1fa2" },
] as const;

export const riskLabel = (r: number | null) => (r === null ? "No forecast" : RISK[r].label);
export const riskColor = (r: number | null) => (r === null ? "#9ca3af" : RISK[r].color);
export const fmtHours = (h: number) => `${Math.floor(h)}h ${String(Math.round((h % 1) * 60)).padStart(2, "0")}m`;
export const fmtTime = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { weekday: "short", hour: "numeric", minute: "2-digit" });
