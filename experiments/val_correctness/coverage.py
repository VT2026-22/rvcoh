"""Transition-table coverage (VAL-7): which rows of docs/protocols/<p>.md really ran?

"Zero violations" means nothing for a row that never ran, so every run of
VAL-7 counts how often each table row was used. A RecordingProtocol sits
between the caches / bus and the real protocol and counts each call.

Two kinds of calls are not counted, because they are not protocol events:
- the checker's own questions ("is this state writable / dirty?"): the
  checker gets the real protocol object instead;
- debug reads (ECALL write, golden-model comparison) asking on_evict()
  whether a copy is dirty: recording is paused while they run.

Rows that can never run by design are left out of the target:
- rows marked 報錯 (impossible combinations that raise an error);
- snoop rows for state I and the evict row for I: a cache without the line
  returns before asking the protocol (cache.py snoop() and _evict()).
"""

from collections import Counter
from pathlib import Path
from unittest import mock

from rvcoh.system import make_protocol

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SHARED_CELL = {"是": True, "否": False}


class RecordingProtocol:
    """Forwards every call to the real protocol and counts it (not hardware)."""

    def __init__(self, real):
        self.real = real
        self.INVALID = real.INVALID
        self.counts = Counter()
        self.recording = True

    def on_cpu(self, state, op):
        if self.recording:
            self.counts[("cpu", state, op)] += 1
        return self.real.on_cpu(state, op)

    def on_fill(self, bus_tx, shared):
        if self.recording:
            self.counts[("fill", bus_tx, shared)] += 1
        return self.real.on_fill(bus_tx, shared)

    def on_snoop(self, state, bus_tx):
        if self.recording:
            self.counts[("snoop", state, bus_tx)] += 1
        return self.real.on_snoop(state, bus_tx)

    def on_evict(self, state):
        if self.recording:
            self.counts[("evict", state)] += 1
        return self.real.on_evict(state)


def build_recorded(protocol_name: str, build):
    """Call build() (which creates a System) with a RecordingProtocol inside.

    Returns (system, recorder). The checker keeps the real protocol, and
    debug reads are not recorded.
    """
    recorder = RecordingProtocol(make_protocol(protocol_name))
    with mock.patch("rvcoh.system.make_protocol", lambda _name: recorder):
        system = build()
    if system.checker is not None:
        system.checker.protocol = recorder.real
    real_debug_read = system.bus.debug_read_bytes

    def quiet_debug_read(*args, **kwargs):
        recorder.recording = False
        try:
            return real_debug_read(*args, **kwargs)
        finally:
            recorder.recording = True

    system.bus.debug_read_bytes = quiet_debug_read  # Harts call it through the bus
    return system, recorder


def doc_rows(protocol_name: str) -> list[dict]:
    """Every row of the four tables in docs/protocols/<p>.md, with its key and target."""
    text = (PROJECT_ROOT / "docs" / "protocols" / f"{protocol_name.lower()}.md").read_text(
        encoding="utf-8"
    )
    rows = []
    for section, kind in (("2.", "cpu"), ("3.", "fill"), ("4.", "snoop"), ("5.", "evict")):
        body = text.split(f"\n## {section}", 1)[1].split("\n## ", 1)[0]
        lines = [line for line in body.splitlines() if line.startswith("|")][2:]
        for line in lines:
            cells = [cell.strip().strip("`") for cell in line.strip("|").split("|")]
            rows.append(_row(kind, cells))
    return rows


def _row(kind: str, cells: list[str]) -> dict:
    """One table row: its name, the counter keys it stands for, and whether it can run."""
    if kind == "cpu":
        keys = [("cpu", cells[0], cells[1])]
        reachable = True
    elif kind == "fill":
        # MSI's fill table has no `shared` column (MSI ignores it): same as "—".
        no_shared_column = len(cells) == 2 or cells[1] == "—"
        shared_values = [False, True] if no_shared_column else [SHARED_CELL[cells[1]]]
        keys = [("fill", cells[0], shared) for shared in shared_values]
        reachable = True
        if len(cells) == 2:
            return {"table": kind, "row": cells[0], "keys": keys, "reachable": reachable}
    elif kind == "snoop":
        keys = [("snoop", cells[0], cells[1])]
        reachable = cells[2] != "報錯" and cells[0] != "I"
    else:
        keys = [("evict", cells[0])]
        reachable = cells[0] != "I"
    return {"table": kind, "row": " ".join(cells[:2]), "keys": keys, "reachable": reachable}


def coverage_rows(protocol_name: str, counts_by_source: dict[str, Counter]) -> list[dict]:
    """One coverage.csv row per table row: hits from each source (e.g. stress, programs)."""
    table = []
    for row in doc_rows(protocol_name):
        line = {
            "protocol": protocol_name,
            "table": row["table"],
            "row": row["row"],
            "reachable": row["reachable"],
        }
        for source, counts in counts_by_source.items():
            line[source] = sum(counts[key] for key in row["keys"])
        table.append(line)
    return table
