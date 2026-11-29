import { useCallback, useEffect, useState } from "react";
import { cleanRuns, describeError, fetchCleanableRuns, formatSize } from "../api";
import type { CleanableRun, CleanPart } from "../api";
import { toggleInSet } from "../sets";
import Icon from "./Icon";

function buildKey(run: CleanableRun): string {
  return `${run.root}/${run.name}`;
}

// What each part frees of one run
function measurePart(run: CleanableRun, part: CleanPart): number {
  return part === "recording" ? run.recording_bytes : run.run_files_bytes;
}

const PARTS: { key: CleanPart; label: string; hint: string }[] = [
  { key: "recording", label: "Recording", hint: "the video, audio, PDF or other file the run was made from" },
  { key: "run-files", label: "Run files", hint: "frames, notes, logs and every working file of the phases" },
];

// The Manager tab's Clean, in the detail view: every done run nothing runs on, with what deleting its recording and
// its run files frees; its output (the document, its versions and figures) is never deleted (the owner: "when I do
// run I only need the output, anything else I might want to delete")
export default function CleanView({ onBack, onChanged, onMessage }: { onBack: () => void; onChanged: () => void;
  onMessage: (text: string, isError?: boolean) => void }) {
  const [runs, setRuns] = useState<CleanableRun[] | null>(null);
  const [ticked, setTicked] = useState<Set<string>>(new Set());
  const [parts, setParts] = useState<Set<CleanPart>>(new Set(["recording", "run-files"]));
  const [isCleaning, setIsCleaning] = useState(false);

  const load = useCallback(async () => {
    try {
      setRuns(await fetchCleanableRuns());
    } catch (problem) {
      onMessage(`The runs could not be listed: ${describeError(problem)}`, true);
    }
  }, [onMessage]);
  useEffect(() => { void load(); }, [load]);

  // a run with nothing left to free in the chosen parts cannot be ticked
  const freeable = (run: CleanableRun) => [...parts].reduce((sum, part) => sum + measurePart(run, part), 0);
  const tickable = (runs ?? []).filter((run) => freeable(run) > 0);
  const chosen = tickable.filter((run) => ticked.has(buildKey(run)));
  const chosenBytes = chosen.reduce((sum, run) => sum + freeable(run), 0);

  const clean = async () => {
    setIsCleaning(true);
    try {
      const answer = await cleanRuns(chosen.map((run) => ({ root: run.root, name: run.name })),
        PARTS.map((part) => part.key).filter((key) => parts.has(key)));
      onMessage(`Deleted ${formatSize(answer.freed_bytes)} from ${chosen.length - answer.left_out.length} run`
        + `${chosen.length - answer.left_out.length === 1 ? "" : "s"}; their documents are kept`
        + (answer.left_out.length ? `. Left out, a run or a job holds them: ${answer.left_out.join(", ")}` : ""));
      setTicked(new Set());
      onChanged();
      await load();
    } catch (problem) {
      onMessage(`Nothing deleted: ${describeError(problem)}`, true);
    } finally {
      setIsCleaning(false);
    }
  };

  return (
    <div className="detail manager-tool">
      <header className="detail-head">
        <button className="btn ghost icon-only back" onClick={onBack} aria-label="back"><Icon name="back" /></button>
        <div className="detail-title">
          <h2>Clean</h2>
          <small className="muted">Deletes what a done run no longer needs. The document, its versions and its figures are
            always kept. A run cleaned cannot be resumed or redone.</small>
        </div>
      </header>
      <fieldset className="manager-parts">
        <legend>What to delete</legend>
        {PARTS.map((part) => (
          <label key={part.key} className="manager-check">
            <input type="checkbox" checked={parts.has(part.key)} onChange={() => setParts(toggleInSet(parts, part.key))} />
            <span className="menu-text">{part.label}<small>{part.hint}</small></span>
          </label>
        ))}
      </fieldset>
      {/* the action above the list, so it is in sight however many runs the list holds */}
      <div className="toolbar">
        <button className={`btn ${chosen.length && parts.size ? "danger" : "muted-btn"}`}
          disabled={!chosen.length || !parts.size || isCleaning} onClick={() => void clean()}>
          {isCleaning ? <><span className="spinner" aria-hidden="true" /> Deleting…</>
            : <><Icon name="trash" /> {chosen.length ? `Delete ${formatSize(chosenBytes)} from ${chosen.length} run${chosen.length === 1 ? "" : "s"}` : "Tick runs to clean"}</>}
        </button>
        {tickable.length > 0 && (
          <div className="tick-choices" role="group" aria-label="tick">
            <button type="button" className="btn ghost small" onClick={() => setTicked(new Set(tickable.map(buildKey)))}>All {tickable.length}</button>
            <button type="button" className="btn ghost small" onClick={() => setTicked(new Set())}>None</button>
          </div>
        )}
      </div>
      {runs === null && <p className="muted">Measuring the runs…</p>}
      {runs?.length === 0 && <p className="muted">No done run can be cleaned.</p>}
      <ul className="manager-runs">
        {(runs ?? []).map((run) => {
          const key = buildKey(run);
          const canTick = freeable(run) > 0;
          return (
            <li key={key}>
              <label className={`row selectable${ticked.has(key) && canTick ? " ticked" : ""}`}>
                <input type="checkbox" aria-label={`tick ${run.display_name || run.name}`} disabled={!canTick}
                  checked={ticked.has(key) && canTick} onChange={() => setTicked((previous) => toggleInSet(previous, key))} />
                <span className="row-main">
                  <span className="row-name" title={run.name}>{run.display_name || run.name}</span>
                  <small className="muted">
                    recording {run.recording_bytes ? formatSize(run.recording_bytes) : "none"}
                    {run.is_recording_in_inbox ? " (in the inbox)" : ""} · run files {formatSize(run.run_files_bytes)}
                    {" "}· document kept {formatSize(run.output_bytes)}
                  </small>
                </span>
              </label>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
