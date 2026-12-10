"""Correctness validation (PLAN §1.4 A): the pass table for VAL-1 to VAL-7.

Four parts:
- a sweep: every program x protocol x L1 size x line size x associativity,
  with the checker on. Each run must finish with exit code 0, raise no
  coherence violation (VAL-2), pass the metrics cross-checks (VAL-5) and,
  when the program allows it, end with the same memory as the golden
  model (VAL-1);
- VAL-6: ten mutant protocols, each with one broken table row, run on the
  stress workload; the table shows how many runs caught each (mutants.py);
- VAL-7: 4-core random stress under every protocol (stress.py) and the
  transition-table coverage of the stress runs and of the C programs above
  (coverage.py);
- the pytest files behind each VAL item, run once and recorded.

Results go to results/val/.

    python -m experiments.val_correctness.run
"""

import hashlib
import json
import subprocess
import sys
from collections import Counter
from functools import cache
from multiprocessing import Pool
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.common import (
    PROJECT_ROOT,
    load_image,
    make_meta,
    size_text,
    write_csv,
)
from experiments.val_correctness.coverage import build_recorded, coverage_rows
from experiments.val_correctness.mutants import (
    MUTANTS,
    mark_triggered,
    mutant_jobs,
    run_mutant_job,
    summarize_mutants,
)
from experiments.val_correctness.stress import run_stress, stress_jobs
from rvcoh.checker import CoherenceViolation
from rvcoh.config import Config
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System

OUT_DIR = PROJECT_ROOT / "results" / "val"
# (name, ELF, cores, workload parameters, golden model applies? - PLAN §7 point 5)
PROGRAMS = (
    ("two_harts", "programs/scenarios/two_harts/main.elf", 2, {}, True),
    ("hello_harts", "programs/scenarios/hello_harts/main.elf", 2, {}, True),
    ("matmul", "programs/scenarios/matmul/main.elf", 2, {}, True),
    ("matmul_race", "programs/scenarios/matmul/race.elf", 2, {}, False),  # lost update
    ("rv32i", "programs/isa_tests/rv32i/main.elf", 1, {}, True),
    ("rv32im", "programs/isa_tests/rv32im/main.elf", 1, {}, True),
    (
        "false_sharing",
        "programs/workloads/false_sharing/main.elf",
        2,
        {"param_iterations": 30, "param_padded": 0},
        True,
    ),
    (
        "capacity",
        "programs/workloads/capacity/main.elf",
        2,
        {"param_elems": 64, "param_passes": 2},
        True,
    ),
    (
        "private_rw",
        "programs/workloads/private_rw/main.elf",
        2,
        {"param_elems": 64, "param_passes": 2},
        True,
    ),
    (
        "producer_consumer",
        "programs/workloads/producer_consumer/main.elf",
        2,
        {"param_words": 16, "param_rounds": 3},
        True,
    ),
)
PROTOCOLS = ("MSI", "MESI", "MOESI")
L1_SIZES = (256, 1024, 4096)
LINE_SIZES = (16, 32, 64)
ASSOCS = (1, 2, 4)
MAX_CYCLES = 2_000_000
# VAL item -> pytest files that check it (PLAN §1.4 A table, "已有的基礎")
PYTEST_FILES = {
    "VAL-1": ["tests/integration/test_system_golden.py", "tests/integration/test_workloads.py"],
    "VAL-2": ["tests/unit/test_checker.py", "tests/integration/test_mesi_system.py",
              "tests/integration/test_moesi_system.py"],
    "VAL-3": ["tests/unit/test_msi.py", "tests/unit/test_mesi.py", "tests/unit/test_moesi.py"],
    "VAL-4": ["tests/unit/test_miss_classifier.py"],
    "VAL-5": ["tests/unit/test_stats.py", "tests/unit/test_stats_resume.py",
              "tests/integration/test_system_monitoring.py"],
    "VAL-6": ["tests/integration/test_system_monitoring.py",
              "tests/integration/test_val_fault_injection.py"],
    "VAL-7": ["tests/integration/test_val_stress_coverage.py"],
}  # fmt: skip


def base_config(cores: int) -> dict:
    """Defaults plus the core count and a cycle limit."""
    return {"system": {"num_cores": cores, "max_cycles": MAX_CYCLES}}


def memory_digest(system: System) -> str:
    """SHA-256 of DMEM as the program sees it (dirty L1 lines win, PF-8)."""
    size = system.dmem.size
    data = system.debug_read(DMEM_BASE, size).to_bytes(size, "little")
    return hashlib.sha256(data).hexdigest()


@cache
def golden_digest(program: str) -> str | None:
    """Final memory after a successful golden run, or None if it did not finish cleanly."""
    _, elf, cores, params, _ = next(p for p in PROGRAMS if p[0] == program)
    golden = System(
        Config.from_mapping(base_config(cores)), load_image(elf, params), use_cache=False
    )
    golden.run_to_end()
    if not golden.finished or golden.failed:
        return None
    return memory_digest(golden)


def make_jobs() -> list[dict]:
    """One job per program x protocol x L1 geometry, in a fixed order."""
    jobs = []
    for program, *_ in PROGRAMS:
        for protocol in PROTOCOLS:
            for l1_size in L1_SIZES:
                for line_size in LINE_SIZES:
                    for assoc in ASSOCS:
                        jobs.append(
                            {
                                "program": program,
                                "protocol": protocol,
                                "l1d.size": l1_size,
                                "l1d.line_size": line_size,
                                "l1d.assoc": assoc,
                            }
                        )
    return jobs


def check_job(job: dict) -> tuple[dict, dict]:
    """Run one job with the checker on; return its VAL-1/2/5 row and coverage counts."""
    _, elf, cores, params, golden_applies = next(p for p in PROGRAMS if p[0] == job["program"])
    mapping = base_config(cores)
    mapping["system"]["protocol"] = job["protocol"]
    mapping["l1d"] = {
        "size": size_text(job["l1d.size"]),
        "line_size": size_text(job["l1d.line_size"]),
        "assoc": job["l1d.assoc"],
    }
    row = dict(job)
    config, image = Config.from_mapping(mapping), load_image(elf, params)
    system, recorder = build_recorded(job["protocol"], lambda: System(config, image))
    try:
        system.run_to_end()
    except CoherenceViolation as violation:
        return {**row, "finished": False, "checker": str(violation)}, dict(recorder.counts)
    row["finished"] = system.finished and not system.failed
    row["exit_codes"] = " ".join(str(h.exit_code) for h in system.harts)
    row["cycles"] = system.cycle
    row["checker"] = "pass"
    row["cross_check_errors"] = "; ".join(system.stats.check_consistency())
    if not golden_applies:
        row["golden"] = "n/a"
    elif row["finished"]:
        expected = golden_digest(job["program"])
        if expected is None:
            row["golden"] = "failed"
        else:
            row["golden"] = "same" if memory_digest(system) == expected else "different"
    else:
        row["golden"] = "not run"
    return row, dict(recorder.counts)


def summarize(rows: list[dict]) -> list[dict]:
    """One pass-table line per program: counts of runs and of failures."""
    table = []
    for program, _, _, _, golden_applies in PROGRAMS:
        mine = [r for r in rows if r["program"] == program]
        table.append(
            {
                "item": "VAL-1/2/5 sweep",
                "program": program,
                "runs": len(mine),
                "not_finished": sum(not r["finished"] for r in mine),
                "checker_violations": sum(r["checker"] != "pass" for r in mine),
                "cross_check_failures": sum(bool(r.get("cross_check_errors")) for r in mine),
                "golden_mismatches": sum(r.get("golden") == "different" for r in mine),
                "golden_failures": sum(r.get("golden") == "failed" for r in mine),
                "golden_applies": golden_applies,
            }
        )
    return table


def run_pytest() -> list[dict]:
    """Run the pytest files behind each VAL item and record the result line."""
    table = []
    with TemporaryDirectory(prefix="pytest-", dir=OUT_DIR) as temp_dir:
        for item, files in PYTEST_FILES.items():
            command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
            basetemp = str(Path(temp_dir) / item)
            result = subprocess.run(
                [*command, "--basetemp", basetemp, *files],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            output = result.stdout.strip() or result.stderr.strip()
            lines = output.splitlines()
            table.append(
                {
                    "item": item,
                    "program": " ".join(files),
                    "pytest": "pass" if result.returncode == 0 else "FAIL",
                    "pytest_summary": lines[-1] if lines else "",
                }
            )
    return table


def validation_failed(sweep_rows: list[dict], pytest_rows: list[dict]) -> bool:
    """Report failure if any required validation did not pass."""
    sweep_failed = any(
        not row["finished"]
        or row["checker"] != "pass"
        or row.get("cross_check_errors")
        or row.get("golden") not in ("same", "n/a")
        for row in sweep_rows
    )
    return sweep_failed or any(row["pytest"] != "pass" for row in pytest_rows)


def m78_failed(stress_rows: list[dict], coverage: list[dict], mutants: list[dict]) -> bool:
    """Check stress runs, reachable table rows, and detection of each mutant."""
    stress_failed = any(
        not row["finished"]
        or row["violation"]
        or row["cross_check_errors"]
        or row["stale_line_cycles"]
        for row in stress_rows
    )
    coverage_failed = any(
        row["reachable"] and not (row["stress"] or row["programs"]) for row in coverage
    )
    detected = {
        row["mutant"]
        for row in mutants
        if row["row_ran"] and row["caught_by"].startswith(("value check", "state check"))
    }
    return stress_failed or coverage_failed or any(m[1].__name__ not in detected for m in MUTANTS)


def summarize_stress(rows: list[dict]) -> list[dict]:
    """VAL-7: one pass-table line per protocol for the random stress runs."""
    table = []
    for protocol in PROTOCOLS:
        mine = [r for r in rows if r["protocol"] == protocol]
        line = {
            "item": "VAL-7 stress",
            "program": f"4-core random stress, {protocol}",
            "runs": len(mine),
            "not_finished": sum(not r["finished"] for r in mine),
            "checker_violations": sum(bool(r["violation"]) for r in mine),
            "cross_check_failures": sum(bool(r["cross_check_errors"]) for r in mine),
            "runs_with_stale_lines": sum(r["stale_line_cycles"] > 0 for r in mine),
        }
        if protocol == "MOESI":
            line["runs_with_O_and_2_S"] = sum(r["owner_with_sharers_cycles"] > 0 for r in mine)
        table.append(line)
    return table


def summarize_coverage(coverage: list[dict]) -> list[dict]:
    """VAL-7: how many reachable table rows each source ran at least once."""
    table = []
    for protocol in PROTOCOLS:
        rows = [r for r in coverage if r["protocol"] == protocol and r["reachable"]]
        missed = [f"{r['table']} {r['row']}" for r in rows if r["stress"] + r["programs"] == 0]
        table.append(
            {
                "item": "VAL-7 coverage",
                "program": protocol,
                "reachable_rows": len(rows),
                "covered_by_stress": sum(r["stress"] > 0 for r in rows),
                "covered_by_programs": sum(r["programs"] > 0 for r in rows),
                "never_covered": "; ".join(missed),
            }
        )
    return table


def add_counts(total: dict, rows_and_counts: list, protocol_of) -> list[dict]:
    """Split (row, counts) results; add each run's counts to total[protocol]."""
    rows = []
    for row, counts in rows_and_counts:
        rows.append(row)
        for key, value in counts.items():
            total[protocol_of(row)][key] = total[protocol_of(row)].get(key, 0) + value
    return rows


def run_all(pool) -> tuple[list, list, list, list]:
    """Run the VAL-1/2/5 sweep, the stress runs and the mutants."""
    program_counts = {p: {} for p in PROTOCOLS}
    stress_counts = {p: {} for p in PROTOCOLS}
    sweep_rows = add_counts(
        program_counts, pool.map(check_job, make_jobs()), lambda r: r["protocol"]
    )
    stress_results = pool.map(run_stress, stress_jobs())
    stress_rows = add_counts(stress_counts, stress_results, lambda r: r["protocol"])
    run_counts = {(r["protocol"], r["geometry"], r["seed"]): c for r, c in stress_results}
    mutant_rows = pool.map(run_mutant_job, mutant_jobs())
    mark_triggered(mutant_rows, run_counts)
    coverage = []
    for protocol in PROTOCOLS:
        sources = {"stress": stress_counts[protocol], "programs": program_counts[protocol]}
        coverage += coverage_rows(protocol, {k: Counter(v) for k, v in sources.items()})
    return sweep_rows, stress_rows, mutant_rows, coverage


def main() -> int:
    sweep = {
        "programs": [p[0] for p in PROGRAMS],
        "protocols": PROTOCOLS,
        "l1d.size": L1_SIZES,
        "l1d.line_size": LINE_SIZES,
        "l1d.assoc": ASSOCS,
    }
    meta = make_meta(sweep)
    with Pool(4) as pool:
        sweep_rows, stress_rows, mutant_rows, coverage = run_all(pool)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pytest_rows = run_pytest()
    pass_table = (
        summarize(sweep_rows)
        + summarize_mutants(mutant_rows)
        + summarize_stress(stress_rows)
        + summarize_coverage(coverage)
        + pytest_rows
    )
    write_csv(OUT_DIR / "runs.csv", sweep_rows)
    write_csv(OUT_DIR / "stress.csv", stress_rows)
    write_csv(OUT_DIR / "mutants.csv", mutant_rows)
    write_csv(OUT_DIR / "coverage.csv", coverage)
    write_csv(OUT_DIR / "pass_table.csv", pass_table)
    (OUT_DIR / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    for line in pass_table:
        print(line)
    return int(
        validation_failed(sweep_rows, pytest_rows) or m78_failed(stress_rows, coverage, mutant_rows)
    )


if __name__ == "__main__":
    raise SystemExit(main())
