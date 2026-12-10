"""VAL-7: 4-core random stress stays coherent and runs every reachable table row."""

from collections import Counter
from unittest import mock

import pytest

from experiments.val_correctness.coverage import build_recorded, coverage_rows, doc_rows
from experiments.val_correctness.handwritten import build_system
from experiments.val_correctness.mutants import MoesiOwnedNoSupply
from experiments.val_correctness.stress import (
    GEOMETRIES,
    run_stress,
    stress_mapping,
    stress_programs,
)
from rvcoh.checker import CoherenceViolation
from rvcoh.memory import DMEM_BASE

PROTOCOLS = ["MSI", "MESI", "MOESI"]


@pytest.mark.parametrize("protocol", PROTOCOLS)
def test_stress_is_coherent_and_covers_every_reachable_row(protocol):
    counts = Counter()
    for geometry in GEOMETRIES:
        for seed in range(2):
            row, run_counts = run_stress((protocol, geometry, seed))
            assert row["violation"] == "", row["violation"]
            assert row["finished"] and row["cross_check_errors"] == ""
            counts.update(run_counts)
    rows = [r for r in coverage_rows(protocol, {"stress": counts}) if r["reachable"]]
    missed = [f"{r['table']} {r['row']}" for r in rows if r["stress"] == 0]
    assert missed == []


def test_moesi_stress_reaches_an_owner_with_several_sharers():
    """One O plus two or more S needs 3+ cores: the C programs never get there."""
    row, _ = run_stress(("MOESI", (64, 16, 2), 0))
    assert row["owner_with_sharers_cycles"] > 0
    assert row["writebacks_snoop"] == 0  # MOESI never writes back on a snoop


@pytest.mark.parametrize(("protocol", "reachable"), [("MSI", 16), ("MESI", 22), ("MOESI", 28)])
def test_targets_leave_out_rows_that_cannot_run(protocol, reachable):
    rows = doc_rows(protocol)
    assert sum(r["reachable"] for r in rows) == reachable
    for r in rows:
        if r["table"] == "snoop" and r["row"].startswith("I "):
            assert not r["reachable"]  # a cache without the line never asks


def test_recording_skips_the_checker_and_debug_reads():
    programs = stress_programs((32, 16, 1), 0)
    system, recorder = build_recorded(
        "MESI", lambda: build_system(programs, stress_mapping("MESI", (32, 16, 1), 0))
    )
    assert system.checker.protocol is recorder.real
    system.step()  # the checker runs inside step(); it must not add counts
    before = Counter(recorder.counts)
    system.debug_read(DMEM_BASE, 64)
    assert recorder.counts == before


def test_checker_now_catches_stale_bytes_nobody_reads():
    """M7.8 found one mutant run whose stale bytes were never read (D079).

    The load check could not see them; the line-contents check (D080) does.
    """
    geometry, seed = (32, 16, 1), 1
    programs = stress_programs(geometry, seed)
    with mock.patch("rvcoh.system.make_protocol", lambda _name: MoesiOwnedNoSupply()):
        system = build_system(programs, stress_mapping("MOESI", geometry, seed))
    with pytest.raises(CoherenceViolation, match="line contents violated"):
        system.run_to_end()
