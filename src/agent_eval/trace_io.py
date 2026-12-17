from pathlib import Path

from agent_eval.models import RunTrace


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