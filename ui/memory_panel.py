"""Side-by-side physical DMEM and coherent word values, without a simulated access."""

from collections.abc import Callable
from dataclasses import dataclass

from rvcoh.system import System
from ui.theme import (
    DIM_TEXT,
    HIGHLIGHT,
    PADDING,
    SMALL_LINE_HEIGHT,
    TEXT,
    WORD_CHARS,
    draw_panel,
    draw_text,
    format_word,
)

WORD_BYTES = 4
GROUPS = 3
ROWS_PER_GROUP = 4
PAGE_WORDS = GROUPS * ROWS_PER_GROUP
NamesLookup = Callable[[int, int], list[str]]


@dataclass(frozen=True)
class MemoryWord:
    """One address with its stored value and the latest cache-aware value."""

    address: int
    stored: int
    latest: int


def page_count(size: int) -> int:
    """Count pages of full 32-bit words (a trailing partial word is not shown)."""
    words = size // WORD_BYTES
    return max(1, (words + PAGE_WORDS - 1) // PAGE_WORDS)


def first_symbol_page(symbols: dict[str, int], dmem_base: int, dmem_end: int) -> int:
    """Page containing the lowest C global variable in DMEM, or 0 if there are none."""
    addresses = [
        address
        for name, address in symbols.items()
        if dmem_base <= address < dmem_end and not name.startswith((".", "_", "$"))
    ]
    if not addresses:
        return 0
    return (min(addresses) - dmem_base) // (PAGE_WORDS * WORD_BYTES)


def memory_words(system: System, page: int) -> list[MemoryWord]:
    """Read one page; never inspect or copy the entire DMEM each frame."""
    end = system.dmem.end_address
    page = min(max(0, page), page_count(system.dmem.size) - 1)
    start = system.dmem.base_address + page * PAGE_WORDS * WORD_BYTES
    stop = min(start + PAGE_WORDS * WORD_BYTES, end - WORD_BYTES + 1)
    return [
        MemoryWord(
            address, system.dmem.read(address, WORD_BYTES), system.debug_read(address, WORD_BYTES)
        )
        for address in range(start, stop, WORD_BYTES)
    ]


def draw_memory(
    surface,
    fonts,
    area,
    system: System,
    page: int,
    decimal: bool,
    names_in: NamesLookup | None = None,
) -> None:
    """Draw 12 addresses across three groups; highlight a latest value not yet in DMEM."""
    draw_panel(surface, area)
    x, top = area.left + PADDING, area.top + PADDING
    draw_text(surface, fonts.title, "DMEM", (x, top))
    pages = page_count(system.dmem.size)
    hint = f"Page {page + 1}/{pages}   [ / ] page   Home data   Yellow: differs from DMEM"
    hint_x = area.right - PADDING - fonts.small.size(hint)[0]
    draw_text(surface, fonts.small, hint, (hint_x, top + 3), DIM_TEXT)
    words = memory_words(system, page)
    if not words:
        draw_text(surface, fonts.small, "No complete 32-bit words", (x, top + 27), DIM_TEXT)
        return
    group_width = (area.width - 2 * PADDING) // GROUPS
    for group in range(GROUPS):
        start = group * ROWS_PER_GROUP
        group_words = words[start : start + ROWS_PER_GROUP]
        if group_words:
            _draw_group(
                surface,
                fonts,
                x + group * group_width,
                top + 26,
                group_width,
                group_words,
                decimal,
                names_in,
            )


def _fit_text(font, text: str, max_width: int) -> str:
    """Trim `text` with an ellipsis so a long symbol never spills into the next group."""
    if not text or max_width <= 0:
        return ""
    if font.size(text)[0] <= max_width:
        return text
    if font.size("…")[0] > max_width:
        return ""
    trimmed = text
    while trimmed and font.size(f"{trimmed}…")[0] > max_width:
        trimmed = trimmed[:-1]
    return f"{trimmed}…" if trimmed else ""


def _draw_group(surface, fonts, x, y, width, words, decimal, names_in) -> None:
    """Draw one group. Address remains hex; both values follow the global H switch."""
    char = fonts.small.size("0")[0]
    field = WORD_CHARS + 2 if decimal else WORD_CHARS
    stored_x = x + 9 * char
    latest_x = stored_x + (field + 1) * char
    name_x = latest_x + (field + 1) * char
    name_width = x + width - name_x - PADDING
    headers = [("Address", x), ("Stored", stored_x), ("Latest", latest_x)]
    if names_in is not None and name_width >= fonts.small.size("Name")[0]:
        headers.append(("Name", name_x))
    for title, left in headers:
        draw_text(surface, fonts.small, title, (left, y), DIM_TEXT)
    for index, word in enumerate(words, start=1):
        row_y = y + index * SMALL_LINE_HEIGHT
        stored, stored_hex = format_word(word.stored, decimal)
        latest, latest_hex = format_word(word.latest, decimal)
        draw_text(surface, fonts.small, f"{word.address:08x}", (x, row_y))
        draw_text(surface, fonts.small, stored, (stored_x, row_y), DIM_TEXT if stored_hex else TEXT)
        color = DIM_TEXT if latest_hex else TEXT
        if word.stored != word.latest:
            color = HIGHLIGHT
        draw_text(surface, fonts.small, latest, (latest_x, row_y), color)
        if names_in is not None:
            label = _fit_text(fonts.small, ",".join(names_in(word.address, WORD_BYTES)), name_width)
            if label:
                draw_text(surface, fonts.small, label, (name_x, row_y), DIM_TEXT)
