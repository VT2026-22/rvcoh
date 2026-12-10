"""Draw the RQ1 figure from results/rq1/runs.csv (no simulation here).

python -m experiments.rq1_false_sharing.plot
"""

from experiments.common import read_runs
from experiments.plot_style import new_figure, plot_series, save
from experiments.rq1_false_sharing.run import ITERATIONS, OUT_DIR

LAYOUTS = ("packed", "padded")
SHOWN_PROTOCOL = "MESI"
SHOWN_LINE_SIZE = "64"


def series(runs: list[dict], layout: str, column: str) -> list[int]:
    """`column` for one layout, in ITERATIONS order (one protocol, one line size)."""
    picked = {}
    for row in runs:
        point = (row["layout"], row["system.protocol"], row["l1d.line_size"])
        if point != (layout, SHOWN_PROTOCOL, SHOWN_LINE_SIZE):
            continue
        iterations = int(row["param.param_iterations"])
        if row["finished"] != "True" or row["cross_check_errors"]:
            raise ValueError(f"RQ1 run {row['run_id']} did not finish with passing checks")
        if iterations in picked:
            raise ValueError(f"duplicate RQ1 sample for {layout}, N={iterations}")
        picked[iterations] = int(row[column])
    missing = sorted(set(ITERATIONS) - picked.keys())
    if missing:
        raise ValueError(f"missing RQ1 samples for {layout}, N={missing}")
    return [picked[n] for n in ITERATIONS]


def main() -> None:
    runs = read_runs(OUT_DIR / "runs.csv")
    fig, (misses_ax, cycles_ax) = new_figure(2)
    for slot, layout in enumerate(LAYOUTS):
        plot_series(
            misses_ax, slot, ITERATIONS, series(runs, layout, "total.miss_coherence"), layout
        )
        plot_series(cycles_ax, slot, ITERATIONS, series(runs, layout, "cycles"), layout)
    misses_ax.set_title("Coherence misses (both cores)", fontsize=10, loc="left")
    cycles_ax.set_title("Total cycles", fontsize=10, loc="left")
    for ax in (misses_ax, cycles_ax):
        ax.set_xlabel("Iterations per core")
        ax.set_xticks(ITERATIONS)
        ax.set_ylim(bottom=0)
        ax.set_xlim(right=ITERATIONS[-1] * 1.25)  # room for the end labels
    fig.suptitle(
        f"RQ1 false sharing: 2 cores, {SHOWN_PROTOCOL}, {SHOWN_LINE_SIZE}-byte lines "
        "(16/32 and MSI/MOESI give the same values)",
        fontsize=10,
        x=0.01,
        ha="left",
    )
    save(fig, OUT_DIR / "rq1_false_sharing.png")
    print(f"wrote {OUT_DIR / 'rq1_false_sharing.png'}")


if __name__ == "__main__":
    main()
