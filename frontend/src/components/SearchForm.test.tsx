import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SearchForm } from "./SearchForm";

vi.mock("../api", () => ({
  geocode: vi.fn((q: string) =>
    Promise.resolve([{ label: `${q}, USA`, lat: q === "Chicago" ? 41.9 : 39.7, lon: q === "Chicago" ? -87.6 : -105 }])),
}));

async function pick(label: string, text: string) {
  const input = screen.getByLabelText(label);
  await userEvent.type(input, text);
  await userEvent.click(await screen.findByRole("option", {}, { timeout: 2000 }));
}

test("submit stays disabled until both places are chosen from the suggestions", async () => {
  render(<SearchForm busy={false} onSubmit={() => {}} />);
  const btn = screen.getByRole("button", { name: /find safest route/i });
  expect(btn).toBeDisabled();
  await pick("Origin", "Chicago");
  expect(btn).toBeDisabled();
  await pick("Destination", "Denver");
  await waitFor(() => expect(btn).toBeEnabled());
});

test("submits coordinates, UTC departure, load and interval", async () => {
  const onSubmit = vi.fn();
  render(<SearchForm busy={false} onSubmit={onSubmit} />);
  await pick("Origin", "Chicago");
  await pick("Destination", "Denver");
  await userEvent.clear(screen.getByLabelText("Load (lb)"));
  await userEvent.type(screen.getByLabelText("Load (lb)"), "42000");
  await userEvent.click(screen.getByRole("radio", { name: "50 mi" }));
  await userEvent.click(screen.getByRole("button", { name: /find safest route/i }));
  const q = onSubmit.mock.calls[0][0];
  expect(q).toMatchObject({ loadLb: 42000, interval: 50 });
  expect(q.origin).toMatchObject({ lat: 41.9, lon: -87.6 });
  expect(q.destination.label).toBe("Denver, USA");
  expect(q.departure).toMatch(/Z$/);
});

test("editing a chosen place clears the selection", async () => {
  render(<SearchForm busy={false} onSubmit={() => {}} />);
  await pick("Origin", "Chicago");
  await pick("Destination", "Denver");
  await userEvent.type(screen.getByLabelText("Origin"), "x");
  expect(screen.getByRole("button", { name: /find safest route/i })).toBeDisabled();
});

test("shows a busy label and blocks submit while analyzing", () => {
  render(<SearchForm busy onSubmit={() => {}} />);
  expect(screen.getByRole("button", { name: /analyzing/i })).toBeDisabled();
});
