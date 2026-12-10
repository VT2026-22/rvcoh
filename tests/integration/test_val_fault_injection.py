"""VAL-6: the checker catches every mutant protocol, and stays quiet for the real ones.

Mutants come from experiments/val_correctness/mutants.py (the first three
from #40). Each changes exactly one row of a protocol table.
"""

import pytest

from experiments.val_correctness.mutants import MUTANTS, mark_triggered, run_mutant_job, which_check
from experiments.val_correctness.stress import run_stress
from rvcoh.checker import CoherenceViolation

SMALL = (32, 16, 1)  # one-set, direct-mapped L1: every bug shows quickly


@pytest.mark.parametrize("index", range(len(MUTANTS)), ids=[m[1].__name__ for m in MUTANTS])
def test_each_mutant_is_caught(index):
    row = run_mutant_job((index, SMALL, 0))
    assert row["caught_by"] != "", f"{row['mutant']} went unnoticed"


@pytest.mark.parametrize("protocol", ["MSI", "MESI", "MOESI"])
def test_the_same_workload_passes_with_the_real_protocol(protocol):
    """Control: the stress run itself is fine, so a catch above is the mutant's doing."""
    row, _ = run_stress((protocol, SMALL, 0))
    assert row["violation"] == ""
    assert row["finished"] and row["cross_check_errors"] == ""


def test_which_check_names_the_check():
    stale = CoherenceViolation("hart 0 pc=0x0: read 0x1, but the last write was 0x2")
    writer = CoherenceViolation("cycle 5: Single-Writer violated for line 0x80000000")
    owner = CoherenceViolation("cycle 5: single owner violated for line 0x80000000")
    assert which_check(stale) == "value check (stale load)"
    assert which_check(writer) == "state check: Single-Writer"
    assert which_check(owner) == "state check: single owner"
    line = CoherenceViolation(
        "cycle 5: line contents violated: hart 1 holds line 0x80000000 in state S "
        "with byte 0 = 0x01, but the last write was 0x02"
    )
    assert which_check(line) == "line-contents check (stale copy)"
    assert which_check(ValueError("bus")).startswith("other: ValueError")


def test_a_run_counts_as_triggered_only_if_the_real_protocol_used_the_row():
    """The evict-M mutant on a one-set L1: the real MESI run evicts M lines."""
    index = next(i for i, m in enumerate(MUTANTS) if m[1].__name__ == "MesiEvictDropsDirty")
    row = run_mutant_job((index, SMALL, 0))
    stress_row, counts = run_stress(("MESI", SMALL, 0))
    key = (row["protocol"], row["geometry"], row["seed"])
    mark_triggered([row], {key: counts})
    assert row["row_ran"] and row["caught_by"]
    mark_triggered([row], {key: {}})  # no eviction of M in this (made-up) run
    assert not row["row_ran"]
