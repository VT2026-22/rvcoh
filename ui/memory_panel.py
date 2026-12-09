"""Side-by-side physical DMEM and coherent word values, without a simulated access."""

from dataclasses import dataclass

from rvcoh.system import System
from ui.theme import (
    DIM_TEXT,
    HIGHLIGHT,
    PADDING,
    SMALL_LINE_HEIGHT,
    TEXT,
    draw_panel,
    draw_text,
    format_word,
)

WORD_BYTES = 4
GROUPS = 3
ROWS_PER_GROUP = 4
PAGE_WORDS = GROUPS * ROWS_PER_GROUP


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


def draw_memory(surface, fonts, area, system: System, page: int, decimal: bool) -> None:
    """Draw 12 addresses across three groups; highlight a latest value not yet in DMEM."""
    draw_panel(surface, area)
    x, top = area.left + PADDING, area.top + PADDING
    draw_text(surface, fonts.title, "DMEM", (x, top))
    pages = page_count(system.dmem.size)
    hint = f"Page {page + 1}/{pages}   [ / ] page   Home start   Yellow: differs from DMEM"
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
            _draw_group(surface, fonts, x + group * group_width, top + 26, group_words, decimal)


def _draw_group(surface, fonts, x, y, words, decimal) -> None:
    """Draw one group. Address remains hex; both values follow the global H switch."""
    char_width = fonts.small.size("0" * 10)[0]
    stored_x, latest_x = x + char_width, x + 2 * char_width + 12
    for title, left in (("Address", x), ("Stored", stored_x), ("Latest", latest_x)):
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
