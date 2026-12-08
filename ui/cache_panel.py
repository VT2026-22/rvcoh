"""One Hart's L1 data cache as a table (M3.4, D067; highlights D068).

Every way of every set is listed, in set / way order, and the table
scrolls with PgUp / PgDn. An INVALID line holds nothing, so its address
and data show as dashes; a line that became INVALID in this cycle still
shows the address it held, so a snoop's S -> I or M -> I is visible.
V switches to listing only lines that hold data, plus the ones invalidated
in this cycle (D069):

    L1 D$  1024 B, 16 B lines, 1-way               3 valid lines
    set w line      st  data (32-bit words)                 C variables
      0 0 -------- [I]  -------- -------- -------- --------
      1 0 80000010 [M]  00000007 0000000b 0000000c 00000010  inputs results
      2 0 80000020 [I]  00000000 ...                          (just invalidated)

Highlights:
- yellow frame: the row changed in this cycle (state, tag or data); when
  such rows are scrolled out of view, the last line says how many;
- red row: the line this Hart is waiting for after a miss or upgrade;
- hollow state block: the bus has already filled that line, but the Hart
  stalls until the latency is over (docs/cache_and_bus.md §3.2, "fill");
- red word: its value came from a lost update (ui/race_watch.py).
Values are hex, or signed decimal after H (theme.format_word).
"""

from dataclasses import dataclass

import pygame

from ui.theme import (
    DIM_TEXT,
    HIGHLIGHT,
    MISS_ROW,
    RACE_WORD,
    SMALL_LINE_HEIGHT,
    STATE_COLORS,
    TEXT,
    WORD_CHARS,
    Display,
    Fonts,
    draw_text,
    format_word,
)

WORD_BYTES = 4  # data is shown as 32-bit words, like the registers
FIXED_CHARS = 20  # "set w line      st  " before the data words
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
    empty: bool = False  # INVALID and not just invalidated: address and data mean nothing
    waiting: bool = False  # the Hart waits for this line (miss or upgrade)


def waiting_request(hart):
    """The bus request a Hart with an L1 is waiting for, or None."""
    request = hart.pending_request
    if hart.l1 is None or request is None or request.done:
        return None
    return request


def table_rows(cache, previous, request=None) -> list[Row]:
    """One row for every way of every set, in set / way order."""
    invalid = cache.protocol.INVALID
    rows = []
    for index, ways in enumerate(cache.sets):
        for way, line in enumerate(ways):
            before = previous.get((index, way)) if previous is not None else None
            now = (line.tag, line.state, bytes(line.data))
            invalidated = line.state == invalid and before is not None and before[1] != invalid
            empty = line.state == invalid and not invalidated
            address = cache.line_address(line.tag, index)
            changed = before is not None and before != now
            waiting = (
                request is not None
                and line.state != invalid
                and address <= request.address < address + cache.line_size
            )
            filling = waiting and request.selected_cycle is not None
            state, data = line.state, now[2]
            row = Row(
                index, way, address, state, data, changed, invalidated, filling, empty, waiting
            )
            rows.append(row)
    return rows


def listed_rows(rows: list[Row], valid_only: bool) -> list[Row]:
    """All rows, or with V only lines that hold data plus lines invalidated this cycle."""
    return [row for row in rows if not row.empty] if valid_only else rows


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
        """C variables that start inside [address, address + size)."""
        return [name for start, name in self.variables if address <= start < address + size]

    def draw(
        self, surface, fonts: Fonts, area, cache, previous, display: Display, request=None, hart=0
    ) -> int:
        """Draw one Hart's L1 table and return its clamped scroll position."""
        x, y = area.left, area.top
        if cache is None:
            draw_text(surface, fonts.small, "L1 D$: none (golden model)", (x, y), DIM_TEXT)
            return 0
        rows = listed_rows(table_rows(cache, previous, request), display.valid_only)
        size = cache.num_sets * cache.assoc * cache.line_size
        summary = f"H{hart} L1 D$ {size}B, {cache.line_size}B lines, {cache.assoc}-way"
        draw_text(surface, fonts.small, summary, (x, y), DIM_TEXT)
        valid = sum(not row.invalidated and not row.empty for row in rows)
        shown = "valid only" if display.valid_only else "all"
        count = f"{valid} valid, {shown} [V]"
        count_x = area.right - fonts.small.size(count)[0]  # right-aligned
        draw_text(surface, fonts.small, count, (count_x, y), DIM_TEXT)
        y += SMALL_LINE_HEIGHT
        draw_text(surface, fonts.small, "set w line      st  data (32-bit words)", (x, y), DIM_TEXT)
        if any(row.filling for row in rows):
            legend = "hollow = filling"
            legend_x = area.right - fonts.small.size(legend)[0]
            draw_text(surface, fonts.small, legend, (legend_x, y), HIGHLIGHT)
        y += SMALL_LINE_HEIGHT
        visible = max((area.bottom - y) // SMALL_LINE_HEIGHT - 1, 1)  # keep one line for "more"
        scroll = min(display.scroll, max(len(rows) - visible, 0))
        for row in rows[scroll : scroll + visible]:
            self._draw_row(surface, fonts, area, y, row, display, cache.line_size)
            y += SMALL_LINE_HEIGHT
        self._draw_scroll_note(surface, fonts, x, y, rows, scroll, visible)
        return scroll

    def _draw_scroll_note(self, surface, fonts: Fonts, x, y, rows, scroll, visible) -> None:
        """How many rows are out of view; yellow when some of them changed this cycle."""
        note = scroll_note(rows, scroll, visible)
        if note is not None:
            draw_text(
                surface, fonts.small, note, (x, y), HIGHLIGHT if "changed" in note else DIM_TEXT
            )

    def _draw_row(self, surface, fonts: Fonts, area, y, row: Row, display, line_size) -> None:
        """set, way, line address, colored state, data words, C variable names."""
        x, char = area.left, fonts.small.size("0")[0]
        if row.waiting:
            pygame.draw.rect(
                surface, MISS_ROW, pygame.Rect(x - 3, y, area.width + 6, SMALL_LINE_HEIGHT)
            )
        color = DIM_TEXT if row.invalidated or row.empty else TEXT
        address = "--------" if row.empty else f"{row.address:08x}"
        draw_text(surface, fonts.small, f"{row.index:3} {row.way} {address}", (x, y), color)
        self._draw_state(
            surface, fonts, pygame.Rect(x + 15 * char, y + 1, 3 * char, SMALL_LINE_HEIGHT - 2), row
        )
        field = field_chars(display.decimal)
        words = words_that_fit(area.width, char, line_size, field)
        self._draw_words(surface, fonts, x + FIXED_CHARS * char, y, row, words, display, color)
        names = "" if row.empty else "  ".join(self.names_in(row.address, line_size))
        if row.invalidated:
            names = f"(just invalidated) {names}"
        names_x = x + (FIXED_CHARS + (field + 1) * words + 2) * char
        if names and names_x + fonts.small.size(names)[0] <= area.right:  # whole names only
            draw_text(surface, fonts.small, names, (names_x, y), DIM_TEXT)
        if words * WORD_BYTES < line_size:
            draw_text(surface, fonts.small, "…", (names_x - 2 * char, y), DIM_TEXT)
        if row.changed:
            pygame.draw.rect(
                surface, HIGHLIGHT, pygame.Rect(x - 3, y, area.width + 6, SMALL_LINE_HEIGHT), 1
            )

    def _draw_state(self, surface, fonts: Fonts, block, row: Row) -> None:
        """A colored block with the state letter; hollow while the line is filling."""
        state_color = STATE_COLORS.get(row.state, UNKNOWN_STATE_COLOR)
        if row.filling:
            pygame.draw.rect(surface, state_color, block, width=2)
            draw_text(
                surface, fonts.small, row.state.center(3), (block.left, block.top - 1), state_color
            )
        else:
            pygame.draw.rect(surface, state_color, block)
            draw_text(surface, fonts.small, row.state.center(3), (block.left, block.top - 1), TEXT)

    def _draw_words(self, surface, fonts: Fonts, x, y, row: Row, words, display, color) -> None:
        """Each data word on its own, so a word from a lost update can be marked red."""
        char, field = fonts.small.size("0")[0], field_chars(display.decimal)
        for i, (text, kept_hex) in enumerate(word_texts(row, words, display.decimal)):
            left = x + i * (field + 1) * char
            if not row.empty and row.address + i * WORD_BYTES in display.race_words:
                pygame.draw.rect(
                    surface,
                    RACE_WORD,
                    pygame.Rect(left - 2, y, field * char + 4, SMALL_LINE_HEIGHT),
                )
            draw_text(surface, fonts.small, text, (left, y), DIM_TEXT if kept_hex else color)


def field_chars(decimal: bool) -> int:
    """Width of one data word: 8 hex digits, or room for "0x" + 8 digits in decimal mode."""
    return WORD_CHARS + 2 if decimal else WORD_CHARS


def words_that_fit(width: int, char: int, line_size: int, field: int = WORD_CHARS) -> int:
    """How many data words (plus a space each) fit after the fixed columns."""
    return max(min((width // char - FIXED_CHARS + 1) // (field + 1), line_size // WORD_BYTES), 1)


def word_texts(row: Row, words: int, decimal: bool) -> list[tuple[str, bool]]:
    """(text, kept_hex) for the first `words` words; dashes for an empty line."""
    field = field_chars(decimal)
    if row.empty:
        return [(("-" * WORD_CHARS).rjust(field), False)] * words
    texts = []
    for i in range(words):
        value = int.from_bytes(row.data[i * WORD_BYTES : (i + 1) * WORD_BYTES], "little")
        text, kept_hex = format_word(value, decimal)
        texts.append((text.rjust(field), kept_hex))
    return texts


def scroll_note(rows: list[Row], scroll: int, visible: int) -> str | None:
    """Report hidden rows and how many of them changed."""
    above, below = rows[:scroll], rows[scroll + visible :]
    if not above and not below:
        return None
    note = f"{len(above)} above, {len(below)} below"
    changed_above, changed_below = sum(r.changed for r in above), sum(r.changed for r in below)
    if changed_above or changed_below:
        note += f"  changed (↑/↓): {changed_above}/{changed_below}"
    return note
