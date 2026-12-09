"""The UI main loop: read keys, step the System, draw the window (PLAN §4, D006).

App owns one System and a few UI settings. Every frame it handles key
presses, runs some cycles when in run mode, and redraws everything from the
System's current state. It never changes simulator state except through
System's public methods.

Keys: Space step one cycle, Enter run / pause, B back one cycle, R reset,
+ / - run faster / slower, Tab or 1-4 choose the detailed Hart, PgUp / PgDn
scroll the L1 tables, H switch hex / decimal, V list all L1 lines or only
valid ones, [ / ] page DMEM, Home first DMEM page, Esc quit.

After every cycle a RaceWatch looks for lost updates (D068); the header
shows the latest one and how many there were since the last reset.

Run speed is cycles per frame (30 frames per second). Below 1, the cycles
add up over frames: at x0.1 one cycle runs every 10 frames.

"Back" builds a new System and runs it to cycle - 1 (D006): the simulation
is deterministic, so this gives exactly the previous state.
"""

from fractions import Fraction
from pathlib import Path

import pygame

from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage
from rvcoh.system import System
from ui.bus_panel import BusPanel
from ui.cache_panel import CachePanel, snapshot
from ui.core_panel import CorePanel, SourceFiles
from ui.layout import make_layout
from ui.memory_panel import draw_memory, first_symbol_page, page_count
from ui.race_watch import Before, Race, RaceWatch
from ui.theme import (
    BACKGROUND,
    DIM_TEXT,
    ERROR_TEXT,
    FRAMES_PER_SECOND,
    PADDING,
    RACE_TEXT,
    WINDOW_SIZE,
    Display,
    Fonts,
    draw_panel,
    draw_text,
)

# Cycles per frame in run mode. Fractions add up exactly: ten frames at 1/10 make 1.
SPEEDS = [Fraction(1, 10000), Fraction(1, 100), Fraction(1, 10), 1, 2, 5, 10, 20, 50, 100]
DEFAULT_SPEED = SPEEDS.index(1)
KEY_HELP = (
    "[Space]step [Enter]run [B]back [R]reset [+/-]spd [Tab]hart "
    "[PgUp/Dn]L1 [[/]Home]DMEM [H]hex [V]lines"
)
SCROLL_ROWS = 4  # L1 table rows moved by one PgUp / PgDn
MESSAGE_CHARS = 80  # an error longer than this is cut to fit the header


class App:
    """The UI's state: the System being shown plus run mode, speed and selection."""

    def __init__(self, config: Config, image: ELFImage, source_root: Path | None = None):
        make_layout(config.system.num_cores, 0)
        self.config = config
        self.image = image
        self.system = System(config, image)
        # C file paths in the ELF are relative to where it was compiled (D065)
        sources = SourceFiles(source_root if source_root is not None else Path.cwd())
        dmem = self.system.dmem
        cache_panel = CachePanel(image.symbols, dmem.base_address, dmem.end_address)
        self.core_panel = CorePanel(image.line_table, sources, cache_panel)
        self.display = Display()  # hex / decimal, L1 scroll and race marks
        self.bus_panel = BusPanel()
        self.home_memory_page = first_symbol_page(
            image.symbols, dmem.base_address, dmem.end_address
        )
        self.memory_page = self.home_memory_page
        self._start_race_watch()
        self._remember_cycle()  # to mark registers and L1 lines changed this cycle
        self.running = False  # run mode: step every frame until paused or finished
        self.speed = DEFAULT_SPEED  # index into SPEEDS
        self.credit = Fraction(0)  # cycles earned in run mode but not run yet
        self.selected = 0  # the Hart shown in detail when there are 3-4 Harts
        self.message = ""  # last simulator error, shown in the header

    # ---- Controls -----------------------------------------------------------

    def step(self) -> None:
        """Advance one cycle; an error stops run mode and is shown, not raised."""
        if self.message or self.system.finished:
            self.running = False
            return
        self._remember_cycle()
        before = [Before(hart.pc, tuple(hart.regs)) for hart in self.system.harts]
        try:
            self.system.step()
        except Exception as error:  # show any simulator error instead of closing the window
            self.message = f"{type(error).__name__}: {error}"
        finally:
            self.bus_panel.observe(self.system.bus, self.system.cycle)
        if self.message or self.system.finished:
            self.running = False
        if not self.message:
            self.race_watch.observe(self.system.cycle, before, self.system.harts)

    def back(self) -> None:
        """Go back one cycle by replaying a new System to cycle - 1."""
        target = self.system.cycle - 1
        if target < 0:
            return
        self.reset()
        while self.system.cycle < target and not self.message:
            self.step()

    def reset(self) -> None:
        """Start the program again from cycle 0."""
        self.system = System(self.config, self.image)
        self.bus_panel.recent.clear()
        self._start_race_watch()
        self._remember_cycle()
        self.running = False
        self.credit = Fraction(0)
        self.message = ""

    def toggle_run(self) -> None:
        """Switch between run mode and pause."""
        self.running = not self.running and not self.message and not self.system.finished
        self.credit = Fraction(0)

    def change_speed(self, delta: int) -> None:
        """Move to the next faster (+1) or slower (-1) run speed."""
        self.speed = min(max(self.speed + delta, 0), len(SPEEDS) - 1)

    def select(self, hart_id: int) -> None:
        """Show Hart `hart_id` in detail; ignore Harts that do not exist."""
        if 0 <= hart_id < len(self.system.harts):
            self.selected = hart_id

    def handle_key(self, key: int) -> bool:
        """React to one key press; return False when the window should close."""
        if key in (pygame.K_ESCAPE, pygame.K_q):
            return False
        if key == pygame.K_SPACE:
            self.running = False
            self.step()
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.toggle_run()
        elif key == pygame.K_b:
            self.back()
        elif key == pygame.K_r:
            self.reset()
        elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
            self.change_speed(+1)
        elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.change_speed(-1)
        elif key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            step = SCROLL_ROWS if key == pygame.K_PAGEDOWN else -SCROLL_ROWS
            self.display.scroll = max(self.display.scroll + step, 0)
        elif key in (pygame.K_LEFTBRACKET, pygame.K_RIGHTBRACKET, pygame.K_HOME):
            self._page_memory(key)
        elif key == pygame.K_h:
            self.display.decimal = not self.display.decimal
        elif key == pygame.K_v:
            self.display.valid_only = not self.display.valid_only
            self.display.scroll = 0  # the row count changes a lot: start from the top
        elif key == pygame.K_TAB:
            self.select((self.selected + 1) % len(self.system.harts))
        elif pygame.K_1 <= key <= pygame.K_4:
            self.select(key - pygame.K_1)
        return True

    def _page_memory(self, key: int) -> None:
        if key == pygame.K_HOME:
            self.memory_page = self.home_memory_page
        else:
            step = 1 if key == pygame.K_RIGHTBRACKET else -1
            last = page_count(self.system.dmem.size) - 1
            self.memory_page = min(max(0, self.memory_page + step), last)

    def _start_race_watch(self) -> None:
        """A fresh RaceWatch; the panels read its marked words through `display`."""
        self.race_watch = RaceWatch()
        self.display.race_words = self.race_watch.marked_words

    def _remember_cycle(self) -> None:
        """Copy every Hart's registers and L1 now, to show what the next cycle changes."""
        self.previous_regs = [list(hart.regs) for hart in self.system.harts]
        self.previous_caches = [snapshot(cache) for cache in self.system.caches]

    def update(self) -> None:
        """Called once per frame: in run mode, earn SPEEDS[speed] cycles and run whole ones."""
        if not self.running:
            return
        self.credit += SPEEDS[self.speed]
        while self.credit >= 1 and self.running:
            self.credit -= 1
            self.step()

    # ---- Drawing ------------------------------------------------------------

    def draw(self, surface, fonts: Fonts) -> None:
        """Redraw the whole window from the System's current state."""
        surface.fill(BACKGROUND)
        layout = make_layout(len(self.system.harts), self.selected)
        self._draw_header(surface, fonts, layout.header)
        marked = len(self.system.harts) > 2  # 3-4 Harts: outline the one chosen with Tab
        actual_scroll = 0
        for hart_id, rect in layout.detailed:
            hart = self.system.harts[hart_id]
            previous = self.previous_regs[hart_id]
            self.core_panel.draw(surface, fonts, rect, hart, previous, self.display, marked)
        for hart_id, rect in layout.caches:
            hart = self.system.harts[hart_id]
            previous = self._previous_cache(hart_id)
            scroll = self.core_panel.draw_cache(
                surface, fonts, rect, hart, previous, self.display, marked
            )
            actual_scroll = max(actual_scroll, scroll)
        self.display.scroll = actual_scroll
        for hart_id, rect in layout.summaries:
            self.core_panel.draw_summary(surface, fonts, rect, self.system.harts[hart_id])
        self.bus_panel.draw(surface, fonts, layout.bus, self.system.bus, self.system.cycle)
        draw_memory(
            surface,
            fonts,
            layout.memory,
            self.system,
            self.memory_page,
            self.display.decimal,
            self.core_panel.cache_panel.names_in,
        )

    def _previous_cache(self, hart_id: int):
        """The L1 snapshot of one cycle ago; None without caches (golden model)."""
        return self.previous_caches[hart_id] if self.previous_caches else None

    def _draw_header(self, surface, fonts: Fonts, rect) -> None:
        """Cycle number, protocol, run state and the key help (or the last error)."""
        draw_panel(surface, rect)
        mode = "finished" if self.system.finished else "running" if self.running else "paused"
        speed = f"x{float(SPEEDS[self.speed]):g}"  # x0.0001 ... x100
        protocol = self.config.system.protocol
        base = "dec" if self.display.decimal else "hex"
        left = f"Cycle {self.system.cycle:<6} {protocol:<5} {mode} {speed} {base}"
        y = rect.top + PADDING
        draw_text(surface, fonts.title, left, (rect.left + PADDING, y))
        x = rect.left + 450
        if self.message:
            message = self.message[:MESSAGE_CHARS]
            draw_text(surface, fonts.text, message, (x, y), ERROR_TEXT)
        elif self.race_watch.races:
            draw_text(
                surface, fonts.text, self.race_text(self.race_watch.races[-1]), (x, y), RACE_TEXT
            )
        else:
            draw_text(surface, fonts.small, KEY_HELP, (x, y + 2), DIM_TEXT)

    def race_text(self, race: Race) -> str:
        """Describe the latest suspected lost update."""
        names = self.core_panel.cache_panel.names_in(race.word, 4)
        where = names[0] if names else f"0x{race.word:08x}"
        return (
            f"Possible race #{race.number} @{race.cycle}: "
            f"H{race.winner} overwrote H{race.loser} at {where}"
        )


def run_window(app: App, title: str) -> None:
    """Open the window and run the main loop until it is closed."""
    pygame.init()
    try:
        surface = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption(title)
        # Disable the window's IME so it does not consume shortcut keys.
        pygame.key.stop_text_input()
        fonts = Fonts()
        clock = pygame.time.Clock()
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.KEYDOWN and not app.handle_key(event.key):
                    return
            app.update()
            app.draw(surface, fonts)
            pygame.display.flip()
            clock.tick(FRAMES_PER_SECOND)
    finally:
        pygame.quit()
