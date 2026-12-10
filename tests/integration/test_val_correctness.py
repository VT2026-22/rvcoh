"""experiments/val_correctness: one sweep job reports every VAL-1/2/5 result."""

from experiments.val_correctness.run import PROGRAMS, check_job, make_jobs, summarize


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
    row = check_job(job)
    assert row["finished"] and row["checker"] == "pass"
    assert row["cross_check_errors"] == "" and row["golden"] == "same"
    table = summarize([row])
    two_harts = next(line for line in table if line["program"] == "two_harts")
    assert two_harts["runs"] == 1 and two_harts["golden_mismatches"] == 0
