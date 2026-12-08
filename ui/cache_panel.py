"""One Hart's L1 data cache as a table (M3.4, D064).

Only lines that hold data are listed, plus lines that became INVALID in
this cycle, so a snoop's S -> I or M -> I stays visible for one step:

    L1 D$  1 KiB, 16 B lines, 1-way                3 valid lines
    set w line      st  data (32-bit words)                 C variables
      1 0 80000010 [M]  00000007 0000000b 0000000c 00000010  inputs results
      3 0 80000030 [I]  ...                                   (just invalidated)

A row with a yellow frame changed in this cycle (state, tag or data). A
hollow state block marks the line a Hart is still waiting for: its state
and data changed when the bus selected the transaction, but the Hart
stalls until the latency is over (docs/cache_and_bus.md §3.2, "fill").
The table scrolls with PgUp / PgDn when it does not fit.
"""

from dataclasses import dataclass

import pygame

from ui.theme import (
    DIM_TEXT,
    HIGHLIGHT,
    SMALL_LINE_HEIGHT,
    STATE_COLORS,
    TEXT,
    Fonts,
    draw_text,
)

WORD_BYTES = 4  # data is shown as 32-bit words, like the registers
UNKNOWN_STATE_COLOR = (90, 90, 90)


def snapshot(cache) -> dict[tuple[int, int], tuple[int, str, bytes]]:
    """(tag, state, data) of every way, to compare against the next cycle."""
    lines = {}
    for index, ways in enumerate(cache.sets):
        for way, line in enumerate(ways):
            lines[(index, way)] = (line.tag, line.state, bytes(line.data))
    return lines


@dataclass(frozen=True)
class Row:
    """One line of the table."""

    index: int  # set
    way: int
    address: int  # first byte of the line
    state: str
    data: bytes
    changed: bool  # state, tag or data differ from one cycle ago
    invalidated: bool  # valid one cycle ago, INVALID now
    filling: bool = False  # the bus has filled it, but the Hart still waits (§3.2)


def filling_address(hart) -> int | None:
    """The address a Hart waits for after the bus selected its request, else None."""
    request = hart.pending_request
    if hart.l1 is None or request is None or request.done:
        return None
    return request.address if request.selected_cycle is not None else None


def table_rows(cache, previous, filling: int | None = None) -> list[Row]:
    """Valid lines and lines invalidated this cycle, in set / way order."""
    invalid = cache.protocol.INVALID
    rows = []
    for index, ways in enumerate(cache.sets):
        for way, line in enumerate(ways):
            before = previous.get((index, way)) if previous is not None else None
            now = (line.tag, line.state, bytes(line.data))
            invalidated = line.state == invalid and before is not None and before[1] != invalid
            if line.state == invalid and not invalidated:
                continue
            address = cache.line_address(line.tag, index)
            changed = before is not None and before != now
            fill = filling is not None and address <= filling < address + cache.line_size
            rows.append(Row(index, way, address, line.state, now[2], changed, invalidated, fill))
    return rows


class CachePanel:
    """Draws L1 tables; knows which C variables live in which line."""

    def __init__(self, symbols: dict[str, int], dmem_base: int, dmem_end: int):
        # C globals only: names starting with "_" are linker or runtime symbols
        self.variables = sorted(
            (address, name)
            for name, address in symbols.items()
            if dmem_base <= address < dmem_end and not name.startswith((".", "_", "$"))
        )

    def names_in(self, address: int, size: int) -> list[str]:
        """C variables that start inside the line [address, address + size)."""
        return [name for start, name in self.variables if address <= start < address + size]

    def draw(self, surface, fonts: Fonts, area, cache, previous, scroll: int, filling=None) -> None:
        """Fill `area` with the table; `scroll` skips rows; `filling` = address being filled."""
        x, y = area.left, area.top
        if cache is None:
            draw_text(surface, fonts.small, "L1 D$: none (golden model)", (x, y), DIM_TEXT)
            return
        rows = table_rows(cache, previous, filling)
        size = cache.num_sets * cache.assoc * cache.line_size
        summary = f"L1 D$  {size} B, {cache.line_size} B lines, {cache.assoc}-way"
        draw_text(surface, fonts.small, summary, (x, y), DIM_TEXT)
        valid = sum(not row.invalidated for row in rows)
        count = f"{valid} valid line{'s' if valid != 1 else ''}"
        count_x = area.right - fonts.small.size(count)[0]  # right-aligned
        draw_text(surface, fonts.small, count, (count_x, y), DIM_TEXT)
        char = fonts.small.size("0")[0]
        words = self._words_that_fit(area.width, char, cache.line_size)
        y += SMALL_LINE_HEIGHT
        header = "set w line      st  data (32-bit words)"
        draw_text(surface, fonts.small, header, (x, y), DIM_TEXT)
        if any(row.filling for row in rows):
            legend = "hollow = filling"
            legend_x = area.right - fonts.small.size(legend)[0]
            draw_text(surface, fonts.small, legend, (legend_x, y), HIGHLIGHT)
        y += SMALL_LINE_HEIGHT
        visible = max((area.bottom - y) // SMALL_LINE_HEIGHT - 1, 1)  # keep one line for "more"
        scroll = min(scroll, max(len(rows) - visible, 0))
        for row in rows[scroll : scroll + visible]:
            self._draw_row(surface, fonts, area, y, row, words, char, cache.line_size)
            y += SMALL_LINE_HEIGHT
        hidden_above, hidden_below = scroll, max(len(rows) - scroll - visible, 0)
        if hidden_above or hidden_below:
            more = f"{hidden_above} above, {hidden_below} below  [PgUp/PgDn]"
            draw_text(surface, fonts.small, more, (x, y), DIM_TEXT)

    def _words_that_fit(self, width: int, char: int, line_size: int) -> int:
        """How many 9-character data words fit after the fixed columns (20 characters)."""
        return max(min((width // char - 20 + 1) // 9, line_size // WORD_BYTES), 1)

    def _draw_row(self, surface, fonts: Fonts, area, y, row: Row, words, char, line_size) -> None:
        """set, way, line address, colored state, data words, C variable names."""
        x = area.left
        color = DIM_TEXT if row.invalidated else TEXT
        draw_text(surface, fonts.small, f"{row.index:3} {row.way} {row.address:08x}", (x, y), color)
        block = pygame.Rect(x + 15 * char, y + 1, 3 * char, SMALL_LINE_HEIGHT - 2)
        state_color = STATE_COLORS.get(row.state, UNKNOWN_STATE_COLOR)
        if row.filling:  # hollow: the Hart is still waiting for this line
            pygame.draw.rect(surface, state_color, block, width=2)
            draw_text(surface, fonts.small, row.state.center(3), (block.left, y), state_color)
        else:
            pygame.draw.rect(surface, state_color, block)
            draw_text(surface, fonts.small, row.state.center(3), (block.left, y), TEXT)
        values = [
            int.from_bytes(row.data[i : i + WORD_BYTES], "little")
            for i in range(0, words * WORD_BYTES, WORD_BYTES)
        ]
        text = " ".join(f"{value:08x}" for value in values)
        if words * WORD_BYTES < line_size:
            text += " …"
        draw_text(surface, fonts.small, text, (x + 20 * char, y), color)
        names = "  ".join(self.names_in(row.address, line_size))
        if row.invalidated:
            names = f"(just invalidated) {names}"
        names_x = x + (20 + 9 * words + 2) * char
        if names and names_x < area.right:
            draw_text(surface, fonts.small, names, (names_x, y), DIM_TEXT)
        if row.changed:
            frame = pygame.Rect(x - 3, y, area.width + 6, SMALL_LINE_HEIGHT)
            pygame.draw.rect(surface, HIGHLIGHT, frame, width=1)
