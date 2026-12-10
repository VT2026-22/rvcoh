"""Draw the RQ5 figure from results/rq5/runs.csv (no simulation here).

One small chart per kind of miss (each with its own y axis, because
coherence misses are tens while conflict misses are thousands); one row
per working set; one line per associativity.

    python -m experiments.rq5_l1_capacity.plot
"""

from experiments.common import read_runs
from experiments.plot_style import INK_SECONDARY, plot_series, save, style_axes
from experiments.rq5_l1_capacity.run import ASSOCS, ELEMS, L1_SIZES, OUT_DIR, working_set

MISS_KINDS = ("cold", "capacity", "conflict", "coherence")


def series(runs: list[dict], ws: int, assoc: int, kind: str) -> list[int]:
    """total.miss_<kind> for one working set and associativity, in L1_SIZES order."""
    picked = {}
    for row in runs:
        if int(row["working_set"]) != ws or int(row["l1d.assoc"]) != assoc:
            continue
        size = int(row["l1d.size"])
        if row["finished"] != "True" or row["cross_check_errors"]:
            raise ValueError(f"RQ5 run {row['run_id']} did not finish with passing checks")
        if size in picked:
            raise ValueError(f"duplicate RQ5 sample for {ws} B, {assoc}-way, L1={size} B")
        picked[size] = int(row["total.miss_" + kind])
    missing = sorted(set(L1_SIZES) - picked.keys())
    if missing:
        raise ValueError(f"missing RQ5 samples for {ws} B, {assoc}-way, L1={missing} B")
    return [picked[size] for size in L1_SIZES]


def main() -> None:
    import matplotlib.pyplot as plt

    runs = read_runs(OUT_DIR / "runs.csv")
    fig, grid = plt.subplots(len(ELEMS), len(MISS_KINDS), figsize=(15, 6.4))
    for row, elems in enumerate(ELEMS):
        ws = working_set(elems)
        for col, kind in enumerate(MISS_KINDS):
            ax = grid[row][col]
            style_axes(ax)
            for slot, assoc in enumerate(ASSOCS):
                label = f"{assoc}-way"
                plot_series(
                    ax, slot, L1_SIZES, series(runs, ws, assoc, kind), label, end_label=False
                )
            ax.set_xscale("log", base=2)
            ax.set_xticks(L1_SIZES, [f"{s // 1024}K" if s >= 1024 else str(s) for s in L1_SIZES])
            ax.minorticks_off()
            ax.set_ylim(bottom=0)
            ax.axvline(ws, color=INK_SECONDARY, linewidth=0.8, linestyle=":")
            ax.set_title(f"{kind} misses, working set {ws} B", fontsize=9, loc="left")
            if row == len(ELEMS) - 1:
                ax.set_xlabel("L1 size per core (bytes)")
    handles, labels = grid[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", ncol=len(ASSOCS), frameon=False, fontsize=9)
    fig.suptitle(
        "RQ5 miss mix vs. L1 size (2 cores, MESI, 16-byte lines; dotted line = working set)",
        fontsize=10,
        x=0.01,
        ha="left",
    )
    save(fig, OUT_DIR / "rq5_l1_capacity.png")
    print(f"wrote {OUT_DIR / 'rq5_l1_capacity.png'}")


if __name__ == "__main__":
    main()
