"""The UI main loop: read keys, step the System, draw the window (PLAN §4, D006).

App owns one System and a few UI settings. Every frame it handles key
presses, runs some cycles when in run mode, and redraws everything from the
System's current state. It never changes simulator state except through
System's public methods.

Keys: Space step one cycle, Enter run / pause, B back one cycle, R reset,
+ / - run faster / slower, Tab or 1-4 choose the detailed Hart, Esc quit.

Run speed is cycles per frame (30 frames per second). Below 1, the cycles
add up over frames: at x0.1 one cycle runs every 10 frames.

"Back" builds a new System and runs it to cycle - 1 (D006): the simulation
is deterministic, so this gives exactly the previous state.
"""

from fractions import Fraction

import pygame

from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage
from rvcoh.system import System
from ui.layout import make_layout
from ui.theme import (
    BACKGROUND,
    BORDER,
    DIM_TEXT,
    ERROR_TEXT,
    FRAMES_PER_SECOND,
    HART_STATUS_COLORS,
    HIGHLIGHT,
    LINE_HEIGHT,
    PADDING,
    WINDOW_SIZE,
    Fonts,
    draw_panel,
    draw_text,
)

# Cycles per frame in run mode. Fractions add up exactly: ten frames at 1/10 make 1.
SPEEDS = [Fraction(1, 10000), Fraction(1, 100), Fraction(1, 10), 1, 2, 5, 10, 20, 50, 100]
DEFAULT_SPEED = SPEEDS.index(1)
KEY_HELP = "[Space]step [Enter]run [B]back [R]reset [+/-]speed [Tab]hart"
MESSAGE_CHARS = 80  # an error longer than this is cut to fit the header


def hart_status(hart) -> str:
    """One word for what a Hart is doing: running, WAIT_BUS or EXITED."""
    if hart.exited:
        return "EXITED"
    if hart.stalled:
        return "WAIT_BUS"
    return "running"


class App:
    """The UI's state: the System being shown plus run mode, speed and selection."""

    def __init__(self, config: Config, image: ELFImage):
        make_layout(config.system.num_cores, 0)
        self.config = config
        self.image = image
        self.system = System(config, image)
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
        try:
            self.system.step()
        except Exception as error:  # show any simulator error instead of closing the window
            self.message = f"{type(error).__name__}: {error}"
        if self.message or self.system.finished:
            self.running = False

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
        elif key == pygame.K_TAB:
            self.select((self.selected + 1) % len(self.system.harts))
        elif pygame.K_1 <= key <= pygame.K_4:
            self.select(key - pygame.K_1)
        return True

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
        for hart_id, rect in layout.detailed:
            self._draw_hart(surface, fonts, rect, self.system.harts[hart_id])
        for hart_id, rect in layout.summaries:
            self._draw_summary(surface, fonts, rect, self.system.harts[hart_id])
        self._draw_placeholder(surface, fonts, layout.bus, "BUS", "bus_panel: M4.4")
        self._draw_placeholder(surface, fonts, layout.memory, "DMEM", "memory_panel: M2.3")

    def _draw_header(self, surface, fonts: Fonts, rect) -> None:
        """Cycle number, protocol, run state and the key help (or the last error)."""
        draw_panel(surface, rect)
        mode = "finished" if self.system.finished else "running" if self.running else "paused"
        speed = f"x{float(SPEEDS[self.speed]):g}"  # x0.0001 ... x100
        protocol = self.config.system.protocol
        left = f"Cycle {self.system.cycle:<6} {protocol:<5} {mode} {speed}"
        y = rect.top + PADDING
        draw_text(surface, fonts.title, left, (rect.left + PADDING, y))
        if self.message:
            message = self.message[:MESSAGE_CHARS]
            draw_text(surface, fonts.text, message, (rect.left + 420, y), ERROR_TEXT)
        else:
            draw_text(surface, fonts.text, KEY_HELP, (rect.left + 420, y), DIM_TEXT)

    def _draw_hart(self, surface, fonts: Fonts, rect, hart) -> None:
        """A detailed Hart panel; registers and the L1 table come in M2.2 / M3.4."""
        multi = len(self.system.harts) > 2
        draw_panel(surface, rect, HIGHLIGHT if multi else BORDER)  # 3-4 Harts: mark the chosen one
        status = hart_status(hart)
        x, y = rect.left + PADDING, rect.top + PADDING
        draw_text(surface, fonts.title, f"HART {hart.hart_id}", (x, y))
        draw_text(surface, fonts.title, status, (x + 110, y), HART_STATUS_COLORS[status])
        draw_text(surface, fonts.text, f"pc 0x{hart.pc:08x}", (x, y + 2 * LINE_HEIGHT))
        if hart.exited:
            draw_text(surface, fonts.text, f"exit code {hart.exit_code}", (x, y + 3 * LINE_HEIGHT))
        notes = ["registers: core_panel (M2.2)", "L1 table: cache_panel (M3.4)"]
        for row, note in enumerate(notes):
            y = rect.bottom - PADDING - (len(notes) - row) * LINE_HEIGHT
            draw_text(surface, fonts.text, note, (x, y), DIM_TEXT)

    def _draw_summary(self, surface, fonts: Fonts, rect, hart) -> None:
        """One line for a Hart that is not shown in detail (3-4 Harts, D064)."""
        draw_panel(surface, rect)
        status = hart_status(hart)
        x, y = rect.left + PADDING, rect.top + (rect.height - LINE_HEIGHT) // 2 + 2
        draw_text(surface, fonts.text, f"H{hart.hart_id}", (x, y))
        draw_text(surface, fonts.text, status, (x + 50, y), HART_STATUS_COLORS[status])
        draw_text(surface, fonts.text, f"pc 0x{hart.pc:08x}", (x + 170, y))
        hint = f"[{hart.hart_id + 1}] show"
        draw_text(surface, fonts.text, hint, (rect.right - PADDING - 90, y), DIM_TEXT)

    def _draw_placeholder(self, surface, fonts: Fonts, rect, title: str, note: str) -> None:
        """A panel that a later milestone fills in."""
        draw_panel(surface, rect)
        x, y = rect.left + PADDING, rect.top + PADDING
        draw_text(surface, fonts.title, title, (x, y))
        draw_text(surface, fonts.text, note, (x, y + 2 * LINE_HEIGHT), DIM_TEXT)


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
