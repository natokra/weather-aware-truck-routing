import { analyze, geocode, heatmap } from "./api";

const ok = (body: unknown) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });

afterEach(() => vi.unstubAllGlobals());

test("analyze posts the backend's field names", async () => {
  const f = vi.fn(() => ok({ routes: [] }));
  vi.stubGlobal("fetch", f);
  const p = { label: "A", lat: 1, lon: 2 };
  await analyze({ origin: p, destination: p, departure: "2027-01-01T00:00:00Z", loadLb: 42000, interval: 25 });
  const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit];
  expect(url).toMatch(/\/api\/analyze$/);
  expect(JSON.parse(init.body as string)).toMatchObject({ load_lb: 42000, interval_miles: 25, departure_time: "2027-01-01T00:00:00Z" });
});

test("surfaces the server's error message", async () => {
  vi.stubGlobal("fetch", () => Promise.resolve({ ok: false, status: 502, json: () => Promise.resolve({ error: "Upstream service failed" }) }));
  await expect(heatmap([[1, 2]], 0)).rejects.toThrow("Upstream service failed");
});

test("falls back to a generic message when the body is not JSON", async () => {
  vi.stubGlobal("fetch", () => Promise.resolve({ ok: false, status: 500, json: () => Promise.reject(new Error("x")) }));
  await expect(geocode("Denver")).rejects.toThrow("Request failed (500)");
});

test("geocode url-encodes the query", async () => {
  const f = vi.fn(() => ok([]));
  vi.stubGlobal("fetch", f);
  await geocode("St. Louis, MO");
  expect((f.mock.calls[0] as unknown as [string])[0]).toContain("q=St.%20Louis%2C%20MO");
});
