"""RQ1 sweep: line size x counter layout x iterations x protocol (PLAN §1.4 B).

Two cores each increment their own counter. "packed" puts both counters in
one line (false sharing); "padded" puts them 64 bytes apart. Results go to
results/rq1/ (docs/metrics.md MET-6).

    python -m experiments.rq1_false_sharing.run
"""

from experiments.common import PROJECT_ROOT, make_meta, run_sweep, size_text, write_results

OUT_DIR = PROJECT_ROOT / "results" / "rq1"
ELF = "programs/workloads/false_sharing/main.elf"
LINE_SIZES = (16, 32, 64)  # padding is 64 bytes, so larger lines are out of scope (D014)
LAYOUTS = {"packed": 0, "padded": 1}  # value of param_padded
ITERATIONS = (50, 100, 200, 400)
PROTOCOLS = ("MSI", "MESI", "MOESI")
L1_SIZE = 1024
ASSOC = 2
MAX_CYCLES = 1_000_000  # far above any run here; a hit means something is stuck


def make_points() -> list[dict]:
    """One point per combination, in a fixed order (run_id follows it)."""
    points = []
    for protocol in PROTOCOLS:
        for line_size in LINE_SIZES:
            for layout, padded in LAYOUTS.items():
                for iterations in ITERATIONS:
                    config = {
                        "system": {
                            "num_cores": 2,
                            "protocol": protocol,
                            "max_cycles": MAX_CYCLES,
                        },
                        "l1d": {
                            "size": size_text(L1_SIZE),
                            "line_size": size_text(line_size),
                            "assoc": ASSOC,
                        },
                    }
                    points.append(
                        {
                            "elf": ELF,
                            "config": config,
                            "params": {"param_iterations": iterations, "param_padded": padded},
                            "labels": {"layout": layout},
                        }
                    )
    return points


def main() -> int:
    sweep = {
        "line_sizes": LINE_SIZES,
        "layouts": list(LAYOUTS),
        "iterations": ITERATIONS,
        "protocols": PROTOCOLS,
        "l1d.size": L1_SIZE,
        "l1d.assoc": ASSOC,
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
