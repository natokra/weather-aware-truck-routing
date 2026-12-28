import { fmtHours, riskColor, riskLabel, RISK } from "./risk";

test("labels and colors cover every level, with a neutral fallback for no forecast", () => {
  expect(RISK.map((r) => r.label)).toEqual(["Low", "Moderate", "High", "Severe", "No Travel"]);
  expect(riskLabel(4)).toBe("No Travel");
  expect(riskLabel(null)).toBe("No forecast");
  expect(riskColor(null)).toBe("#9ca3af");
  expect(new Set(RISK.map((r) => r.color)).size).toBe(5);
});

test("fmtHours pads minutes", () => {
  expect(fmtHours(19.5)).toBe("19h 30m");
  expect(fmtHours(2.05)).toBe("2h 03m");
});
