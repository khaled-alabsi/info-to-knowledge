import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { installServer } from "../test/fakeServer";
import CleanView from "./CleanView";

const RUNS = [
  { root: "output", name: "gateway-review", display_name: "Gateway review", output_bytes: 2_000_000,
    recording_bytes: 300_000_000, is_recording_in_inbox: false, run_files_bytes: 50_000_000 },
  { root: "output", name: "jonas-call", display_name: "", output_bytes: 1_000_000,
    recording_bytes: 0, is_recording_in_inbox: false, run_files_bytes: 0 },
];

describe("CleanView", () => {
  it("deletes the ticked runs' recording and run files, says the documents are kept, and never offers a run with nothing to free", async () => {
    const calls = installServer({
      "GET /api/clean/runs": RUNS,
      "POST /api/clean": { freed_bytes: 350_000_000, left_out: [] },
    });
    const onMessage = vi.fn();
    const onChanged = vi.fn();
    render(<CleanView onBack={() => {}} onChanged={onChanged} onMessage={onMessage} />);
    expect(await screen.findByText("Gateway review")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "tick jonas-call" })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Tick runs to clean/ })).toBeDisabled();

    await userEvent.click(screen.getByRole("checkbox", { name: "tick Gateway review" }));
    // only the run files: the button counts what they free alone
    await userEvent.click(screen.getByRole("checkbox", { name: /Recording/ }));
    expect(screen.getByRole("button", { name: /Delete 50/ })).toBeEnabled();
    await userEvent.click(screen.getByRole("checkbox", { name: /Recording/ }));
    await userEvent.click(screen.getByRole("button", { name: /Delete .* from 1 run/ }));
    expect(calls.find((call) => call.url === "/api/clean")?.body).toEqual({
      runs: [{ root: "output", name: "gateway-review" }], parts: ["recording", "run-files"] });
    await vi.waitFor(() => expect(onMessage).toHaveBeenCalledWith(expect.stringMatching(/^Deleted .* from 1 run; their documents are kept$/)));
    expect(onChanged).toHaveBeenCalled();
  });
});
