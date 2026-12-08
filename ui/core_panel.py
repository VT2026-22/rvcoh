"""One Hart on screen: status, pc, current instruction, registers and C source (M2.2).

A detailed panel shows, top to bottom:

    HART 0   WAIT_BUS
    pc 0x000000ac   lw a5, 0(a4)
    zero 00000000  s0 ...          32 registers in 4 columns; yellow = changed
    main.c:16                      this cycle
      15   for (int i = 0; ...)
    > 16       total += square(i)  the C line this pc came from (D065)
      17   }
    L1 D$ table in the space left (cache_panel.py, M3.4)

A summary row (3-4 Harts, D064) shows only status, pc and file:line.
"""

from pathlib import Path

import pygame

from rvcoh.debug_line import LineTable, SourceLine
from rvcoh.decoder import REGISTER_NAMES, disassemble
from ui.cache_panel import CachePanel, waiting_request
from ui.theme import (
    BORDER,
    CURRENT_LINE,
    DIM_TEXT,
    HART_STATUS_COLORS,
    HIGHLIGHT,
    LINE_HEIGHT,
    PADDING,
    SMALL_LINE_HEIGHT,
    TEXT,
    Display,
    Fonts,
    draw_panel,
    draw_text,
    format_word,
)

REGISTER_ROWS = 8  # 32 registers = 4 columns x 8 rows; x0-x7 in the first column
SOURCE_CONTEXT = 2  # at least this many C lines above and below the current one
REGISTER_COLUMN_MAX = 170  # keep the 4 register columns together on a wide panel


def hart_status(hart) -> str:
    """One word for what a Hart is doing: running, MISS, UPGRADE or EXITED (D068)."""
    if hart.exited:
        return "EXITED"
    if hart.stalled:
        return wait_reason(hart)
    return "running"


def wait_reason(hart) -> str:
    """MISS when the line was not in L1, UPGRADE when only write permission is missing."""
    request = waiting_request(hart)
    if request is None:
        return "WAIT_BUS"
    if request.bus_tx is not None:  # selected: the bus has decided the transaction
        return "UPGRADE" if request.bus_tx == "BusUpgr" else "MISS"
    return "UPGRADE" if hart.l1.find_way(request.address) is not None else "MISS"


class SourceFiles:
    """Read C files once and keep their lines; paths are relative to `root`."""

    def __init__(self, root: Path):
        self.root = root
        self.cache: dict[str, list[str] | None] = {}

    def lines(self, path: str) -> list[str] | None:
        """All lines of one file, or None if it cannot be read."""
        if path not in self.cache:
            try:
                text = (self.root / path).read_text(encoding="utf-8", errors="replace")
                self.cache[path] = text.expandtabs(4).splitlines()
            except OSError:
                self.cache[path] = None
        return self.cache[path]


class CorePanel:
    """Draws Harts; knows the program's line table and where its C files are."""

    def __init__(self, line_table: LineTable | None, sources: SourceFiles, cache_panel: CachePanel):
        self.line_table = line_table
        self.sources = sources
        self.cache_panel = cache_panel

    def source_line(self, hart) -> SourceLine | None:
        """The C line of the instruction at the Hart's pc, if the ELF has -g info."""
        return None if self.line_table is None else self.line_table.lookup(hart.pc)

    def draw(
        self, surface, fonts: Fonts, rect, hart, previous_regs, display: Display, selected=False
    ) -> None:
        """Draw the Hart box with status, registers and source (D070)."""
        draw_panel(surface, rect, HIGHLIGHT if selected else BORDER)
        clip = surface.get_clip()
        surface.set_clip(clip.clip(rect.inflate(-4, -4)))
        try:
            x, y = rect.left + PADDING, rect.top + PADDING
            y = self._draw_title(surface, fonts, x, y, hart)
            y = self._draw_registers(surface, fonts, rect, y, hart, previous_regs, display.decimal)
            self._draw_source(surface, fonts, rect, y + PADDING, hart)
        finally:
            surface.set_clip(clip)

    def draw_cache(
        self, surface, fonts: Fonts, rect, hart, previous_cache, display: Display, selected=False
    ) -> int:
        """Draw the L1 box and return the clamped scroll position."""
        draw_panel(surface, rect, HIGHLIGHT if selected else BORDER)
        clip = surface.get_clip()
        surface.set_clip(clip.clip(rect.inflate(-4, -4)))
        try:
            table = rect.inflate(-2 * PADDING, -2 * PADDING)
            request = waiting_request(hart)
            return self.cache_panel.draw(
                surface, fonts, table, hart.l1, previous_cache, display, request, hart.hart_id
            )
        finally:
            surface.set_clip(clip)

    def draw_summary(self, surface, fonts: Fonts, rect, hart) -> None:
        """One line for a Hart that is not shown in detail (3-4 Harts, D064)."""
        draw_panel(surface, rect)
        status = hart_status(hart)
        x, y = rect.left + PADDING, rect.top + (rect.height - LINE_HEIGHT) // 2 + 2
        draw_text(surface, fonts.text, f"H{hart.hart_id}", (x, y))
        draw_text(surface, fonts.text, status, (x + 50, y), HART_STATUS_COLORS[status])
        draw_text(surface, fonts.text, f"pc 0x{hart.pc:08x}", (x + 170, y))
        where = self.source_line(hart)
        if where is not None:
            draw_text(surface, fonts.text, f"{Path(where.path).name}:{where.line}", (x + 360, y))
        hint = f"[{hart.hart_id + 1}] show"
        draw_text(surface, fonts.text, hint, (rect.right - PADDING - 90, y), DIM_TEXT)

    def _draw_title(self, surface, fonts: Fonts, x: int, y: int, hart) -> int:
        """Hart number, status, pc and the instruction at pc; return the next free y."""
        status = hart_status(hart)
        draw_text(surface, fonts.title, f"HART {hart.hart_id}", (x, y))
        draw_text(surface, fonts.title, status, (x + 110, y), HART_STATUS_COLORS[status])
        if hart.exited:
            draw_text(surface, fonts.title, f"exit code {hart.exit_code}", (x + 260, y))
        request = waiting_request(hart)
        if hart.stalled and request is not None:  # which address the miss is for
            where = f"0x{request.address:08x}"
            draw_text(surface, fonts.title, where, (x + 230, y), HART_STATUS_COLORS[status])
        y += LINE_HEIGHT + 4
        draw_text(surface, fonts.text, f"pc 0x{hart.pc:08x}", (x, y))
        draw_text(surface, fonts.text, current_instruction(hart), (x + 150, y), HIGHLIGHT)
        return y + LINE_HEIGHT + 4

    def _draw_registers(self, surface, fonts: Fonts, rect, y, hart, previous, decimal) -> int:
        """x0-x31 with ABI names, 4 columns; yellow = changed this cycle, grey = kept hex."""
        column_width = min((rect.width - 2 * PADDING) // 4, REGISTER_COLUMN_MAX)
        for index, name in enumerate(REGISTER_NAMES):
            value = hart.read_reg(index)
            text, kept_hex = format_word(value, decimal)
            color = DIM_TEXT if kept_hex else TEXT
            if previous is not None and previous[index] != value:
                color = HIGHLIGHT
            column, row = divmod(index, REGISTER_ROWS)
            position = (rect.left + PADDING + column * column_width, y + row * SMALL_LINE_HEIGHT)
            draw_text(surface, fonts.small, f"{name:>4} {text}", position, color)
        return y + REGISTER_ROWS * SMALL_LINE_HEIGHT

    def _draw_source(self, surface, fonts: Fonts, rect, y: int, hart) -> int:
        """The C line of this pc with a little context; explain when it is unknown."""
        x = rect.left + PADDING
        where = self.source_line(hart)
        lines = None if where is None else self.sources.lines(where.path)
        if where is None or lines is None:
            draw_text(surface, fonts.small, self._no_source_reason(where), (x, y), DIM_TEXT)
            return y + SMALL_LINE_HEIGHT
        draw_text(surface, fonts.small, f"{where.path}:{where.line}", (x, y), DIM_TEXT)
        y += SMALL_LINE_HEIGHT
        if not 1 <= where.line <= len(lines):
            draw_text(surface, fonts.small, "C source: line outside file", (x, y), DIM_TEXT)
            return y + SMALL_LINE_HEIGHT
        rows = (rect.bottom - PADDING - y) // SMALL_LINE_HEIGHT  # use the whole box height
        context = max((rows - 1) // 2, SOURCE_CONTEXT)
        first = max(where.line - context, 1)
        for number in range(first, min(where.line + context, len(lines)) + 1):
            current = number == where.line
            if current:
                bar = pygame.Rect(x - 4, y, rect.width - 2 * PADDING + 8, SMALL_LINE_HEIGHT)
                pygame.draw.rect(surface, CURRENT_LINE, bar)
            marker = ">" if current else " "
            text = f"{marker}{number:4} {lines[number - 1]}"
            draw_text(surface, fonts.small, text, (x, y), TEXT if current else DIM_TEXT)
            y += SMALL_LINE_HEIGHT
        return y

    def _no_source_reason(self, where: SourceLine | None) -> str:
        if self.line_table is None:
            return "C source: none (compile with -g to see it, D065)"
        if where is None:
            return "C source: no line for this pc"
        return f"C source: cannot read {where.path}"


def current_instruction(hart) -> str:
    """Disassemble the word at pc; say so when it is not a valid instruction."""
    try:
        return disassemble(hart.decode(hart.fetch()))
    except (ValueError, IndexError):
        return "(not a valid instruction)"
