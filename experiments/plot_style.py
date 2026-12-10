"""One look for every validation figure (static PNGs for the report).

Colors are the validated default categorical palette, used in fixed order
(slot 1 first, never cycled). Each series also gets its own marker and line
style, and lines are named at their ends, so color is never the only cue.
"""

import matplotlib

matplotlib.use("Agg")  # write files only; no window

import matplotlib.pyplot as plt  # noqa: E402

SERIES_COLORS = ("#257de0", "#f47230", "#00b894", "#f2a600")  # slots 1-4, light mode
MARKERS = ("o", "s", "^", "D")
LINE_STYLES = ("-", "--", "-.", ":")
INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"


def new_figure(columns: int, width: float = 4.2, height: float = 3.2):
    """A row of small multiples with the shared style."""
    fig, axes = plt.subplots(1, columns, figsize=(width * columns, height), squeeze=False)
    for ax in axes[0]:
        style_axes(ax)
    return fig, list(axes[0])


def style_axes(ax) -> None:
    """Recessive grid and axes; text in ink colors, never series colors."""
    ax.grid(True, axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_SECONDARY, labelsize=9)
    ax.xaxis.label.set_color(INK_SECONDARY)
    ax.yaxis.label.set_color(INK_SECONDARY)
    ax.title.set_color(INK)


def plot_series(ax, slot: int, xs, ys, label: str, *, end_label: bool = True) -> None:
    """One line in palette slot `slot`, optionally named at its last point."""
    ax.plot(
        xs,
        ys,
        color=SERIES_COLORS[slot],
        marker=MARKERS[slot],
        linestyle=LINE_STYLES[slot],
        linewidth=2,
        markersize=6,
        label=label,
    )
    if end_label:
        ax.annotate(
            label,
            (xs[-1], ys[-1]),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            fontsize=9,
            color=INK,
        )


def save(fig, path) -> None:
    """Write a PNG next to the CSV files."""
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
