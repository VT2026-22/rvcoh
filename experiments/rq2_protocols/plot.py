"""Draw the RQ2 figure from results/rq2/runs.csv (no simulation here).

Each panel shows one metric relative to MSI (MSI = 1.0) at each workload
size. Bars: one per protocol, grouped by size.

    python -m experiments.rq2_protocols.plot
"""

from experiments.common import read_runs
from experiments.plot_style import AXIS, INK, SERIES_COLORS, save, style_axes
from experiments.rq2_protocols.run import OUT_DIR, PROTOCOLS, WORKLOADS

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
    parameter = size_column.removeprefix("param.")
    sizes = sorted(params[parameter] for params in WORKLOADS[case][1])
    expected = {(size, protocol) for size in sizes for protocol in PROTOCOLS}
    for row in runs:
        if row["case"] != case:
            continue
        point = (int(row[size_column]), row["system.protocol"])
        if row["finished"] != "True" or row["cross_check_errors"]:
            raise ValueError(f"RQ2 run {row['run_id']} did not finish with passing checks")
        if point not in expected or point in values:
            raise ValueError(f"unexpected or duplicate RQ2 sample for {case}: {point}")
        values[point] = int(row[metric])
    missing = sorted(expected - values.keys())
    if missing:
        raise ValueError(f"missing RQ2 samples for {case}: {missing}")
    result = {}
    for size in sizes:
        baseline = values[(size, "MSI")]
        if baseline == 0:
            raise ValueError(f"zero MSI baseline for {case}, size {size}, metric {metric}")
        result[size] = [values[(size, protocol)] / baseline for protocol in PROTOCOLS]
    return result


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
    peak = max(max(heights) for heights in by_size.values())
    ax.set_ylim(0, 1.25 * peak)
    ax.set_ylabel("relative to MSI")
    ax.set_title(title, fontsize=9, loc="left")


def main() -> None:
    import matplotlib.pyplot as plt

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
