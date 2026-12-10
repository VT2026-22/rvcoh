"""Draw the RQ2 figure from results/rq2/runs.csv (no simulation here).

Each panel shows one metric relative to MSI (MSI = 1.0), because the two
workload sizes differ by ten times. Bars: one per protocol, grouped by size.

    python -m experiments.rq2_protocols.plot
"""

import matplotlib.pyplot as plt

from experiments.common import read_runs
from experiments.plot_style import AXIS, INK, SERIES_COLORS, save, style_axes
from experiments.rq2_protocols.run import OUT_DIR, PROTOCOLS

# (workload, size parameter, metric column, panel title)
PANELS = (
    ("private_rw", "param.param_elems", "tx_BusUpgr", "private_rw: BusUpgr transactions"),
    ("private_rw", "param.param_elems", "cycles", "private_rw: total cycles"),
    (
        "producer_consumer",
        "param.param_words",
        "total.writebacks_snoop",
        "producer_consumer: snoop write-backs",
    ),
    ("producer_consumer", "param.param_words", "cycles", "producer_consumer: total cycles"),
)
BAR_WIDTH = 0.26


def ratios(runs: list[dict], case: str, size_column: str, metric: str) -> dict:
    """{size: [metric / MSI's metric for each protocol]} for one workload."""
    values = {}
    for r in runs:
        if r["case"] == case and r["finished"] == "True":
            values[(int(r[size_column]), r["system.protocol"])] = int(r[metric])
    sizes = sorted({size for size, _ in values})
    return {s: [values[(s, p)] / values[(s, "MSI")] for p in PROTOCOLS] for s in sizes}


def draw_panel(ax, by_size: dict, size_name: str, title: str) -> None:
    sizes = list(by_size)
    for slot, protocol in enumerate(PROTOCOLS):
        xs = [i + (slot - 1) * BAR_WIDTH for i in range(len(sizes))]
        heights = [by_size[s][slot] for s in sizes]
        ax.bar(xs, heights, BAR_WIDTH * 0.9, color=SERIES_COLORS[slot], label=protocol)
        if protocol != "MSI":  # MSI is the 1.0 baseline; label only the others
            for x, h in zip(xs, heights, strict=True):
                ax.annotate(
                    f"{h:.2f}",
                    (x, h),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    fontsize=8,
                    color=INK,
                )
    ax.axhline(1.0, color=AXIS, linewidth=0.8)
    ax.set_xticks(range(len(sizes)), [f"{size_name} = {s}" for s in sizes])
    ax.set_ylim(0, 1.25)
    ax.set_ylabel("relative to MSI")
    ax.set_title(title, fontsize=9, loc="left")


def main() -> None:
    runs = read_runs(OUT_DIR / "runs.csv")
    fig, axes = plt.subplots(1, len(PANELS), figsize=(16, 3.6))
    for ax, (case, size_column, metric, title) in zip(axes, PANELS, strict=True):
        style_axes(ax)
        size_name = size_column.removeprefix("param.param_")
        draw_panel(ax, ratios(runs, case, size_column, metric), size_name, title)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", ncol=len(PROTOCOLS), frameon=False, fontsize=9)
    fig.suptitle(
        "RQ2 protocol comparison (2 cores, 1 KiB 2-way L1, 16-byte lines)",
        fontsize=10,
        x=0.01,
        ha="left",
    )
    save(fig, OUT_DIR / "rq2_protocols.png")
    print(f"wrote {OUT_DIR / 'rq2_protocols.png'}")


if __name__ == "__main__":
    main()
