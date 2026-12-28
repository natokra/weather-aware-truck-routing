import { fireEvent, render, screen } from "@testing-library/react";
import { HeatSlider } from "./HeatSlider";

const heat = { start: "2027-01-01T00:00:00Z", points: [] };
const base = { loading: false, hour: 0, onHour: () => {}, show: true, onShow: () => {} };

test("is disabled until a forecast is loaded", () => {
  render(<HeatSlider {...base} heat={null} />);
  expect(screen.getByRole("slider")).toBeDisabled();
  expect(screen.getByText(/Run a search/)).toBeInTheDocument();
});

test("spans 0-48h and reports changes", () => {
  const onHour = vi.fn();
  render(<HeatSlider {...base} heat={heat} onHour={onHour} />);
  const s = screen.getByRole("slider");
  expect(s).toHaveAttribute("min", "0");
  expect(s).toHaveAttribute("max", "48");
  fireEvent.change(s, { target: { value: "12" } });
  expect(onHour).toHaveBeenCalledWith(12);
});

test("toggle turns the heatmap off and disables the slider", () => {
  const onShow = vi.fn();
  const { rerender } = render(<HeatSlider {...base} heat={heat} onShow={onShow} />);
  fireEvent.click(screen.getByRole("checkbox"));
  expect(onShow).toHaveBeenCalledWith(false);
  rerender(<HeatSlider {...base} heat={heat} show={false} />);
  expect(screen.getByRole("slider")).toBeDisabled();
});
