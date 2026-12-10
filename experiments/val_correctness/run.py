"""Correctness validation (PLAN §1.4 A): build the pass table for VAL-1 to VAL-5.

Two parts:
- a sweep: every program x protocol x L1 size x line size x associativity,
  with the checker on. Each run must finish with exit code 0, raise no
  coherence violation (VAL-2), pass the metrics cross-checks (VAL-5) and,
  when the program allows it, end with the same memory as the golden
  model (VAL-1);
- the pytest files behind each VAL item, run once and recorded.

VAL-6 and VAL-7 (fault injection, random stress, coverage) belong to M7.8.
Results go to results/val/.

    python -m experiments.val_correctness.run
"""

import hashlib
import json
import subprocess
import sys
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
from rvcoh.checker import CoherenceViolation
from rvcoh.config import Config
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System, run_headless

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


def check_job(job: dict) -> dict:
    """Run one job with the checker on and report every VAL-1/2/5 result."""
    _, elf, cores, params, golden_applies = next(p for p in PROGRAMS if p[0] == job["program"])
    mapping = base_config(cores)
    mapping["system"]["protocol"] = job["protocol"]
    mapping["l1d"] = {
        "size": size_text(job["l1d.size"]),
        "line_size": size_text(job["l1d.line_size"]),
        "assoc": job["l1d.assoc"],
    }
    row = dict(job)
    try:
        system = run_headless(Config.from_mapping(mapping), load_image(elf, params))
    except CoherenceViolation as violation:
        return {**row, "finished": False, "checker": str(violation)}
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
    return row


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
        rows = pool.map(check_job, make_jobs())
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pytest_rows = run_pytest()
    pass_table = summarize(rows) + pytest_rows
    write_csv(OUT_DIR / "runs.csv", rows)
    write_csv(OUT_DIR / "pass_table.csv", pass_table)
    (OUT_DIR / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    for line in pass_table:
        print(line)
    return int(validation_failed(rows, pytest_rows))


if __name__ == "__main__":
    raise SystemExit(main())
