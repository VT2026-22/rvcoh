"""RQ2 sweep: protocol x workload x size (PLAN §1.4 B).

private_rw (S4) shows what E saves; producer_consumer (S5) shows what O
saves. Results go to results/rq2/ (docs/metrics.md MET-6).

    python -m experiments.rq2_protocols.run
"""

from experiments.common import PROJECT_ROOT, make_meta, run_sweep, size_text, write_results

OUT_DIR = PROJECT_ROOT / "results" / "rq2"
PROTOCOLS = ("MSI", "MESI", "MOESI")
# workload name -> (ELF, list of parameter sets)
WORKLOADS = {
    "private_rw": (
        "programs/workloads/private_rw/main.elf",
        [
            {"param_elems": 128, "param_passes": 4},  # 512 B per core: fits in L1
            {"param_elems": 512, "param_passes": 4},  # 2 KiB per core: reloaded every pass
        ],
    ),
    "producer_consumer": (
        "programs/workloads/producer_consumer/main.elf",
        [
            {"param_words": 16, "param_rounds": 8},  # 4 lines per round
            {"param_words": 64, "param_rounds": 8},  # 16 lines per round
        ],
    ),
}
L1_SIZE = 1024
LINE_SIZE = 16
ASSOC = 2
MAX_CYCLES = 5_000_000  # far above any run here; a hit means something is stuck


def make_points() -> list[dict]:
    """One point per combination, in a fixed order (run_id follows it)."""
    points = []
    for name, (elf, param_sets) in WORKLOADS.items():
        for params in param_sets:
            for protocol in PROTOCOLS:
                config = {
                    "system": {"num_cores": 2, "protocol": protocol, "max_cycles": MAX_CYCLES},
                    "l1d": {
                        "size": size_text(L1_SIZE),
                        "line_size": size_text(LINE_SIZE),
                        "assoc": ASSOC,
                    },
                }
                points.append(
                    {"elf": elf, "config": config, "params": params, "labels": {"case": name}}
                )
    return points


def main() -> int:
    sweep = {
        "protocols": PROTOCOLS,
        "workloads": {name: params for name, (_, params) in WORKLOADS.items()},
        "l1d.size": L1_SIZE,
        "line_size": LINE_SIZE,
        "assoc": ASSOC,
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
