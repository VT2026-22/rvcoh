"""RQ5 sweep: L1 size x associativity x working set (PLAN §1.4 B).

Two cores each scan their own working set; see
programs/workloads/capacity/GUIDE.md for where each kind of miss comes
from. Results go to results/rq5/ (docs/metrics.md MET-6).

    python -m experiments.rq5_l1_capacity.run
"""

from experiments.common import PROJECT_ROOT, make_meta, run_sweep, size_text, write_results

OUT_DIR = PROJECT_ROOT / "results" / "rq5"
ELF = "programs/workloads/capacity/main.elf"
L1_SIZES = (256, 512, 1024, 2048, 4096, 8192)
ASSOCS = (1, 2, 4)
ELEMS = (64, 256)  # working set per core = 2 * elems * 4 bytes: 512 B and 2 KiB
PASSES = 8
PROTOCOL = "MESI"
LINE_SIZE = 16
MAX_CYCLES = 5_000_000  # far above any run here; a hit means something is stuck


def working_set(elems: int) -> int:
    """Bytes of a and b that one core scans every pass."""
    return 2 * elems * 4


def make_points() -> list[dict]:
    """One point per combination, in a fixed order (run_id follows it)."""
    points = []
    for elems in ELEMS:
        for assoc in ASSOCS:
            for l1_size in L1_SIZES:
                config = {
                    "system": {"num_cores": 2, "protocol": PROTOCOL, "max_cycles": MAX_CYCLES},
                    "l1d": {
                        "size": size_text(l1_size),
                        "line_size": size_text(LINE_SIZE),
                        "assoc": assoc,
                    },
                }
                points.append(
                    {
                        "elf": ELF,
                        "config": config,
                        "params": {"param_elems": elems, "param_passes": PASSES},
                        "labels": {"working_set": working_set(elems)},
                    }
                )
    return points


def main() -> int:
    sweep = {
        "l1d.size": L1_SIZES,
        "l1d.assoc": ASSOCS,
        "elems": ELEMS,
        "passes": PASSES,
        "protocol": PROTOCOL,
        "line_size": LINE_SIZE,
        "num_cores": 2,
    }
    meta = make_meta(sweep)
    runs, harts, marks = run_sweep(make_points(), workers=4)
    write_results(OUT_DIR, runs, harts, marks, meta)
    bad = [r["run_id"] for r in runs if not r["finished"] or r["cross_check_errors"]]
    print(f"{len(runs)} runs written to {OUT_DIR}; unfinished or failing checks: {bad}")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
