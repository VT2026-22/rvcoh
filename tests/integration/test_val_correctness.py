"""experiments/val_correctness: one sweep job reports every VAL-1/2/5 result."""

import pytest

from experiments.val_correctness import run as val_run
from experiments.val_correctness.mutants import MUTANTS, summarize_mutants
from experiments.val_correctness.run import (
    PROGRAMS,
    check_job,
    m78_failed,
    make_jobs,
    summarize,
    validation_failed,
)


def test_jobs_cover_every_program_and_geometry():
    jobs = make_jobs()
    assert len(jobs) == len(PROGRAMS) * 3 * 3 * 3 * 3
    assert {job["program"] for job in jobs} == {p[0] for p in PROGRAMS}


def test_a_job_passes_every_check():
    job = {
        "program": "two_harts",
        "protocol": "MOESI",
        "l1d.size": 256,
        "l1d.line_size": 32,
        "l1d.assoc": 2,
    }
    row, counts = check_job(job)
    assert counts[("snoop", "M", "BusRd")] + counts[("fill", "BusRd", False)] > 0
    assert ("evict", "I") not in counts  # debug reads are not recorded
    assert row["finished"] and row["checker"] == "pass"
    assert row["cross_check_errors"] == "" and row["golden"] == "same"
    table = summarize([row])
    two_harts = next(line for line in table if line["program"] == "two_harts")
    assert two_harts["runs"] == 1 and two_harts["golden_mismatches"] == 0


def test_failed_golden_run_is_reported_separately(monkeypatch):
    monkeypatch.setattr(val_run, "golden_digest", lambda program: None)
    row, _ = check_job(make_jobs()[0])
    assert row["finished"] and row["golden"] == "failed"
    summary = summarize([row])[0]
    assert summary["golden_failures"] == 1 and summary["golden_mismatches"] == 0
    assert validation_failed([row], [{"pytest": "pass"}])


@pytest.mark.parametrize(
    ("changes", "pytest_result", "expected"),
    [
        ({}, "pass", False),
        ({"finished": False}, "pass", True),
        ({"checker": "violation"}, "pass", True),
        ({"cross_check_errors": "mismatch"}, "pass", True),
        ({"golden": "different"}, "pass", True),
        ({}, "FAIL", True),
    ],
)
def test_validation_exit_status(changes, pytest_result, expected):
    passed = {"finished": True, "checker": "pass", "cross_check_errors": "", "golden": "n/a"}
    assert validation_failed([{**passed, **changes}], [{"pytest": pytest_result}]) is expected


def test_m78_exit_status_covers_stress_coverage_and_mutants():
    stress = {"finished": True, "violation": "", "cross_check_errors": "", "stale_line_cycles": 0}
    covered = {"reachable": True, "stress": 1, "programs": 0}
    detected = [
        {"mutant": cls.__name__, "row_ran": True, "caught_by": "value check (stale load)"}
        for _, cls, _, _ in MUTANTS
    ]
    assert not m78_failed([stress], [covered], detected)
    assert m78_failed([{**stress, "stale_line_cycles": 1}], [covered], detected)
    assert m78_failed([stress], [{**covered, "stress": 0}], detected)
    assert m78_failed([stress], [covered], detected[1:])
    assert m78_failed([stress], [covered], [{**detected[0], "row_ran": False}, *detected[1:]])


def test_mutant_summary_does_not_count_untriggered_stops():
    mutant = {"mutant": MUTANTS[0][1].__name__, "caught_by": "state check: Single-Writer"}
    row = summarize_mutants([{**mutant, "row_ran": False}])[0]
    assert row["runs"] == 1 and row["triggered_runs"] == 0 and row["caught_runs"] == 0
