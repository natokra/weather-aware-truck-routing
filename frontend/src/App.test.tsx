import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { analysis } from "./fixtures";
import App from "./App";

const api = vi.hoisted(() => ({ analyze: vi.fn(), heatmap: vi.fn(), geocode: vi.fn() }));
vi.mock("./api", () => api);
vi.mock("./components/MapView", () => ({ MapView: () => <div data-testid="map" /> })); // WebGL is unavailable in jsdom

async function pick(label: string, text: string) {
  await userEvent.type(screen.getByLabelText(label), text);
  await userEvent.click(await screen.findByRole("option", {}, { timeout: 2000 }));
}

beforeEach(() => {
  api.geocode.mockResolvedValue([{ label: "Somewhere", lat: 40, lon: -100 }]);
  api.heatmap.mockResolvedValue({ start: "2027-01-01T00:00:00Z", points: [] });
});

async function search() {
  render(<App />);
  await pick("Origin", "Chi");
  await pick("Destination", "Den");
  await userEvent.click(screen.getByRole("button", { name: /find safest route/i }));
}

test("search shows the routes, then enables the forecast slider", async () => {
  api.analyze.mockResolvedValue(analysis);
  await search();
  expect(await screen.findByText("Route 2")).toBeInTheDocument();
  expect(screen.getByText("Recommended")).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole("slider")).toBeEnabled());
  expect(api.heatmap).toHaveBeenCalledWith(analysis.corridor, 40000);
});

test("API failures are shown to the user", async () => {
  api.analyze.mockRejectedValue(new Error("Upstream service failed"));
  await search();
  expect(await screen.findByRole("alert")).toHaveTextContent("Upstream service failed");
  expect(screen.queryByText("Route 1")).not.toBeInTheDocument();
});
