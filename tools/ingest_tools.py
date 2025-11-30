
"""
Ingestion tools for the HUMS capstone project.

These tools simulate *streaming* pump telemetry by reading rows from a local
CSV file (data/pump_anomaly_windows.csv). In the ADK / Gemini setting you can
expose these functions as plain Python function tools by including them in an
agent's `tools=[...]` list.

The typical usage pattern is:

    from tools.ingest_tools import get_window_by_index, get_next_window_state

    state = None
    while True:
        result = get_next_window_state(state)
        if result["is_last"]:
            break
        window = result["window"]
        state = result["state"]
        ...do something with `window`...

"""

from __future__ import annotations

import csv
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "pump_anomaly_windows.csv"


@dataclass
class StreamState:
    """Keeps track of where we are in the CSV file.

    Attributes:
        index: The zero-based row index that was last returned.
        total_rows: Total number of rows detected when the file was scanned.
    """
    index: int = -1
    total_rows: int = 0


def _load_all_rows() -> Tuple[List[Dict[str, Any]], List[str]]:
    """Load all rows from the CSV file into memory.

    Returns:
        A tuple (rows, fieldnames) where rows is a list of dicts.
    """
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Expected CSV file at {DATA_PATH}. "
            "Place your pump_anomaly_windows.csv file in the data/ folder."
        )

    with DATA_PATH.open("r", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames or []

    return rows, fieldnames


def get_window_by_index(index: int) -> Dict[str, Any]:
    """Return a single pump telemetry window from the CSV by row index.

    Args:
        index: Zero-based row index to fetch.

    Returns:
        A dictionary with keys:

        - "index": row index that was read.
        - "window": dict of column -> value for that row.
        - "fieldnames": list of CSV column names.
        - "is_last": True if this was the final row.
    """
    rows, fieldnames = _load_all_rows()

    if index < 0 or index >= len(rows):
        raise IndexError(f"Row index {index} is out of range (0..{len(rows)-1}).")

    row = rows[index]
    is_last = index == len(rows) - 1

    return {
        "index": index,
        "window": row,
        "fieldnames": fieldnames,
        "is_last": is_last,
    }


def get_next_window_state(state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Return the next telemetry window plus an updated streaming state.

    This is the function you will typically expose as an ADK tool.

    Args:
        state: Optional dictionary describing previous state. If None, we
            start from the beginning of the file. Expected structure is the
            dict returned in the "state" key of this function.

    Returns:
        A dictionary with keys:

        - "window": The next CSV row as a dict (or None if finished).
        - "state": Updated state dict you can feed back into the next call.
        - "index": Index of the returned row, or -1 if finished.
        - "total_rows": Total number of rows in the CSV.
        - "is_last": True if this was the final row; False otherwise.
    """
    rows, _ = _load_all_rows()
    total = len(rows)

    if state is None:
        stream_state = StreamState(index=-1, total_rows=total)
    else:
        stream_state = StreamState(
            index=int(state.get("index", -1)),
            total_rows=int(state.get("total_rows", total)),
        )

    next_idx = stream_state.index + 1

    if next_idx >= total:
        # We've reached the end of the file
        stream_state.index = total - 1
        stream_state.total_rows = total
        return {
            "window": None,
            "state": asdict(stream_state),
            "index": -1,
            "total_rows": total,
            "is_last": True,
        }

    window = rows[next_idx]
    stream_state.index = next_idx
    stream_state.total_rows = total

    return {
        "window": window,
        "state": asdict(stream_state),
        "index": next_idx,
        "total_rows": total,
        "is_last": next_idx == (total - 1),
    }
