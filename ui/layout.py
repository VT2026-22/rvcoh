"""Where each panel goes on the window (PLAN §4, D064, D070). Arithmetic only, no drawing.

+--------------------------------------------------+
| header: cycle, protocol, keys                    |
+---------------------------------+----------------+
| Hart columns                    | BUS            |
|  1 Hart : one detailed column   | recent events  |
|  2 Harts: two, side by side     | stats          |
|  3-4    : the selected Hart in  |                |
|           detail, one summary   |                |
|           row for each other    |                |
+---------------------------------+                |
| DMEM                            |                |
+---------------------------------+----------------+

Each detailed column holds two boxes: the Hart (status, registers, C
source) and its L1 table. A narrow column (2 Harts) stacks them, Hart on
top; a wide one (1 Hart, or the selected one of 3-4) puts them side by
side, Hart on the left, because it is too short to stack them.
"""

from dataclasses import dataclass

from pygame import Rect

from ui.theme import WINDOW_SIZE

MAX_UI_HARTS = 4  # more Harts run only headless (D021)
HEADER_HEIGHT = 40
SIDE_WIDTH = 300  # the BUS column on the right
MEMORY_HEIGHT = 130  # the DMEM panel at the bottom
SUMMARY_HEIGHT = 34  # one summary row for a Hart that is not selected
GAP = 6  # space between two panels
HART_BOX_HEIGHT = 330  # status, pc, 8 register rows and 5 C lines, when stacked
WIDE_COLUMN = 700  # a column at least this wide puts the two boxes side by side


@dataclass
class Layout:
    """The rectangle of every panel for one frame."""

    header: Rect
    detailed: list[tuple[int, Rect]]  # (hart id, rect) of each detailed Hart box
    caches: list[tuple[int, Rect]]  # (hart id, rect) of the L1 box under / beside it
    summaries: list[tuple[int, Rect]]  # (hart id, rect) of each one-line summary
    bus: Rect
    memory: Rect


def make_layout(num_harts: int, selected: int) -> Layout:
    """Split the window for `num_harts` Harts with Hart `selected` in detail."""
    if not 1 <= num_harts <= MAX_UI_HARTS:
        raise ValueError(f"the UI shows 1 to {MAX_UI_HARTS} Harts, not {num_harts} (D021)")
    if not 0 <= selected < num_harts:
        raise ValueError(f"selected Hart {selected} does not exist")
    width, height = WINDOW_SIZE
    header = Rect(GAP, GAP, width - 2 * GAP, HEADER_HEIGHT)
    top = header.bottom + GAP
    left_width = width - SIDE_WIDTH - 3 * GAP
    bus = Rect(left_width + 2 * GAP, top, SIDE_WIDTH, height - top - GAP)
    memory = Rect(GAP, height - GAP - MEMORY_HEIGHT, left_width, MEMORY_HEIGHT)
    harts = Rect(GAP, top, left_width, memory.top - GAP - top)  # area for Hart panels
    if num_harts <= 2:
        columns, summaries = _side_by_side(harts, num_harts), []
    else:
        others = [hart for hart in range(num_harts) if hart != selected]
        detail_height = harts.height - len(others) * (SUMMARY_HEIGHT + GAP)
        columns = [(selected, Rect(harts.left, harts.top, harts.width, detail_height))]
        summaries = []
        for row, hart in enumerate(others):
            y = harts.top + detail_height + GAP + row * (SUMMARY_HEIGHT + GAP)
            summaries.append((hart, Rect(harts.left, y, harts.width, SUMMARY_HEIGHT)))
    detailed, caches = [], []
    for hart, column in columns:
        hart_box, cache_box = _split(column)
        detailed.append((hart, hart_box))
        caches.append((hart, cache_box))
    return Layout(header, detailed, caches, summaries, bus, memory)


def _split(column: Rect) -> tuple[Rect, Rect]:
    """Cut one Hart's column into its Hart box and its L1 box."""
    if column.width >= WIDE_COLUMN:  # side by side, Hart on the left
        half = (column.width - GAP) // 2
        hart_box = Rect(column.left, column.top, half, column.height)
        cache_box = Rect(
            hart_box.right + GAP, column.top, column.right - hart_box.right - GAP, column.height
        )
        return hart_box, cache_box
    hart_box = Rect(column.left, column.top, column.width, HART_BOX_HEIGHT)  # stacked, Hart on top
    cache_box = Rect(
        column.left, hart_box.bottom + GAP, column.width, column.bottom - hart_box.bottom - GAP
    )
    return hart_box, cache_box


def _side_by_side(area: Rect, count: int) -> list[tuple[int, Rect]]:
    """Cut `area` into `count` equal columns, one per Hart."""
    column_width = (area.width - (count - 1) * GAP) // count
    return [
        (hart, Rect(area.left + hart * (column_width + GAP), area.top, column_width, area.height))
        for hart in range(count)
    ]
