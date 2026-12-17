from pathlib import Path

from agent_eval.models import JudgeVerdict, RunTrace


def save_trace(trace: RunTrace, directory) -> Path:
    """Write one trace to <directory>/<case_id>__<run_id>.json and return the path."""
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)  # create the folder if it is missing

    filename = f"{trace.case_id}__{trace.run_id}.json"
    path = folder / filename
    path.write_text(trace.model_dump_json(indent=2))
    return path


def load_trace(path) -> RunTrace:
    """Read one trace file back into a RunTrace. Pydantic validates it on the way in."""
    raw = Path(path).read_text()
    return RunTrace.model_validate_json(raw)


def load_traces(directory) -> list[RunTrace]:
    """Load every trace in a folder, sorted by filename so the order is stable."""
    paths = sorted(Path(directory).glob("*.json"))
    return [load_trace(path) for path in paths]

def save_verdict(verdict: JudgeVerdict, trace_dir) -> Path:
    """Verdicts live in a verdicts/ subfolder next to the traces."""
    folder = Path(trace_dir) / "verdicts"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{verdict.case_id}__{verdict.run_id}.json"
    path.write_text(verdict.model_dump_json(indent=2))
    return path


def load_verdicts(trace_dir) -> dict[str, JudgeVerdict]:
    """All saved verdicts for a trace folder, keyed by run_id. Empty if none exist."""
    folder = Path(trace_dir) / "verdicts"
    verdicts = {}
    for path in sorted(folder.glob("*.json")):
        verdict = JudgeVerdict.model_validate_json(path.read_text())
        verdicts[verdict.run_id] = verdict
    return verdicts