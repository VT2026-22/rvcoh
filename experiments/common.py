"""Shared helpers for experiments/*/run.py: run a sweep and write CSV files.

This is lab equipment, not hardware. Every validation folder uses the same
output format (docs/metrics.md MET-6), so results made by different people
can be compared:

- runs.csv  : one row per run = run_id + labels + full config + metrics;
- harts.csv : one row per Hart per run;
- marks.csv : one row per finished mark (empty until marks are implemented);
- meta.json : git commit, start time, Python version and the sweep settings.

A sweep is a list of "points". Each point is a plain dict, so it can be
sent to another process by multiprocessing:

    {"elf": "programs/workloads/false_sharing/main.elf",
     "config": {"system": {"num_cores": 2}, "l1d": {"size": "1KiB"}},
     "params": {"param_iterations": 200},   # workload parameters (D078)
     "labels": {"layout": "packed"}}        # extra columns for runs.csv
"""

import csv
import json
import platform
import subprocess
import time
from dataclasses import asdict, replace
from multiprocessing import Pool
from pathlib import Path

from rvcoh.config import Config
from rvcoh.elf_loader import PF_W, ELFImage, ELFLoader
from rvcoh.system import System, run_headless

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PARAM_BYTES = 4  # every workload parameter is one 32-bit int


def size_text(size_bytes: int) -> str:
    """Write a power-of-two byte count the way config YAML does: 64 -> "2^6"."""
    if size_bytes < 1 or size_bytes & (size_bytes - 1):
        raise ValueError(f"{size_bytes} is not a power of two")
    return f"2^{size_bytes.bit_length() - 1}"


def config_row(config: Config) -> dict:
    """Flatten the full config into "section.field" columns (MET-6)."""
    row = {}
    for section, fields in asdict(config).items():
        for name, value in fields.items():
            row[f"{section}.{name}"] = value
    return row


def set_param(image: ELFImage, name: str, value: int) -> ELFImage:
    """Return a copy of `image` whose int variable `name` starts with `value` (D078).

    The variable must be an initialized global in .data, so its bytes are
    in the ELF file. Changing the image (not DMEM) keeps the checker's
    shadow copy right, because the System copies DMEM after loading.
    """
    if name not in image.symbols:
        raise KeyError(f"workload parameter {name!r} is not a symbol of this ELF")
    address = image.symbols[name]
    segments = list(image.segments)
    for index, segment in enumerate(segments):
        offset = address - segment.address
        if segment.flags & PF_W and 0 <= offset <= len(segment.data) - PARAM_BYTES:
            data = bytearray(segment.data)
            data[offset : offset + PARAM_BYTES] = (value & 0xFFFFFFFF).to_bytes(4, "little")
            segments[index] = replace(segment, data=bytes(data))
            return replace(image, segments=tuple(segments))
    raise ValueError(f"{name!r} is not initialized writable data")


def load_image(elf: str, params: dict[str, int]) -> ELFImage:
    """Parse an ELF (path relative to the project root) and set its parameters."""
    image = ELFLoader.from_file(PROJECT_ROOT / elf).parse()
    for name, value in params.items():
        image = set_param(image, name, value)
    return image


def run_point(run_id: int, point: dict) -> tuple[dict, list[dict], list[dict], System]:
    """Run one point; return its runs.csv row, harts.csv rows, marks.csv rows and System."""
    config = Config.from_mapping(point["config"])
    image = load_image(point["elf"], point.get("params", {}))
    system = run_headless(config, image)
    stats = system.stats
    head = {"run_id": run_id, "workload": point["elf"]}
    head.update(point.get("labels", {}))
    for name, value in point.get("params", {}).items():
        head["param." + name] = value
    row = {**head, **config_row(config), **stats.to_dict()}
    row["exit_codes"] = " ".join(str(h.exit_code) for h in stats.harts)
    row["cross_check_errors"] = "; ".join(stats.check_consistency())
    harts = [{"run_id": run_id, **h} for h in stats.hart_rows()]
    marks = [{"run_id": run_id, **m} for m in stats.mark_rows()]
    return row, harts, marks, system


def _run_point_rows(job: tuple[int, dict]) -> tuple[dict, list[dict], list[dict]]:
    """Worker for Pool: the System itself stays in the worker process."""
    row, harts, marks, _ = run_point(*job)
    return row, harts, marks


def run_sweep(points: list[dict], workers: int = 1) -> tuple[list, list, list]:
    """Run every point (in parallel if workers > 1); rows keep the points' order."""
    jobs = list(enumerate(points))
    if workers > 1:
        with Pool(workers) as pool:
            results = pool.map(_run_point_rows, jobs)
    else:
        results = [_run_point_rows(job) for job in jobs]
    runs = [row for row, _, _ in results]
    harts = [h for _, rows, _ in results for h in rows]
    marks = [m for _, _, rows in results for m in rows]
    return runs, harts, marks


def make_meta(sweep: dict) -> dict:
    """The meta.json content: where and how the results were made (MET-6)."""

    def git(*args: str) -> str:
        result = subprocess.run(
            ["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True, check=False
        )
        return result.stdout.strip()

    return {
        "git_commit": git("rev-parse", "HEAD"),
        "git_dirty": git("status", "--porcelain") != "",
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "python": platform.python_version(),
        "sweep": sweep,
    }


def write_csv(path: Path, rows: list[dict], columns: list[str] | None = None) -> None:
    """Write rows as CSV, leaving missing and None values blank."""
    if columns is None:
        columns = list(dict.fromkeys(key for row in rows for key in row)) or ["run_id"]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in columns})


def write_results(out_dir: Path, runs: list, harts: list, marks: list, meta: dict) -> None:
    """Write runs.csv, harts.csv, marks.csv and meta.json into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(out_dir / "runs.csv", runs)
    write_csv(out_dir / "harts.csv", harts)
    write_csv(out_dir / "marks.csv", marks, ["run_id", "hart", "id", "begin_cycle", "end_cycle"])
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def read_runs(path: Path) -> list[dict]:
    """Read runs.csv back as a list of dicts of strings (for plot.py)."""
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))
