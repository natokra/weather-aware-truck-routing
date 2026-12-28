import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { analysis } from "../fixtures";
import { RouteCards } from "./RouteCards";

test("shows each route's exposure and only badges the recommended one", () => {
  render(<RouteCards data={analysis} selected={1} onSelect={() => {}} />);
  expect(screen.getAllByText("Recommended")).toHaveLength(1);
  expect(screen.getByText("Worst: No Travel")).toBeInTheDocument();
  expect(screen.getByText(analysis.reason)).toBeInTheDocument(); // reason only on the winner
  expect(screen.getAllByRole("button")).toHaveLength(3);
});

test("warns when the forecast covers only part of a route", () => {
  render(<RouteCards data={analysis} selected={0} onSelect={() => {}} />);
  expect(screen.getByText(/covers only 60%/)).toBeInTheDocument();
});

test("marks the selected card and reports clicks", async () => {
  const onSelect = vi.fn();
  render(<RouteCards data={analysis} selected={1} onSelect={onSelect} />);
  const cards = screen.getAllByRole("button");
  expect(cards[1]).toHaveAttribute("aria-pressed", "true");
  await userEvent.click(cards[2]);
  expect(onSelect).toHaveBeenCalledWith(2);
});
