"""The look of the window: size, colors, fonts and two small drawing helpers.

Every panel takes its colors and fonts from here, so the whole UI can be
restyled in one place. Coherence-state colors follow PLAN §4: M red,
O orange, E purple, S green, I grey.
"""

from dataclasses import dataclass, field

import pygame

WINDOW_SIZE = (1280, 720)  # PLAN §4: readable on a classroom projector
FRAMES_PER_SECOND = 30

BACKGROUND = (22, 24, 30)
PANEL = (34, 37, 46)
BORDER = (72, 77, 92)
HIGHLIGHT = (250, 210, 80)  # selected Hart, changed registers, current instruction
CURRENT_LINE = (52, 60, 82)  # background bar behind the current C line
TEXT = (232, 232, 232)
DIM_TEXT = (140, 145, 160)
ERROR_TEXT = (255, 120, 120)

STATE_COLORS = {
    "M": (215, 60, 60),
    "O": (235, 145, 40),
    "E": (155, 90, 215),
    "S": (60, 175, 90),
    "I": (105, 105, 115),
}

HART_STATUS_COLORS = {
    "running": (120, 200, 120),
    "WAIT_BUS": (235, 175, 60),
    "MISS": (240, 90, 90),  # waiting for the bus because the line was not in L1
    "UPGRADE": (240, 150, 70),  # line present, but write permission is missing
    "EXITED": (140, 145, 160),
}
MISS_ROW = (95, 35, 40)  # background of the L1 row a Hart is waiting for
RACE_WORD = (190, 40, 40)  # background of a word whose value came from a lost update
RACE_TEXT = (255, 150, 150)  # race message in the header

FONT_NAMES = "consolas,dejavusansmono,menlo,couriernew"  # first one installed wins
FONT_SIZE = 18
TITLE_FONT_SIZE = 20
SMALL_FONT_SIZE = 15  # registers and C source, where space is tight
LINE_HEIGHT = 22  # vertical distance between two lines of FONT_SIZE text
SMALL_LINE_HEIGHT = 18  # the same for SMALL_FONT_SIZE
PADDING = 8  # space between a panel's border and its text


@dataclass
class Display:
    """Choices the user changes while the program runs; every panel reads them."""

    decimal: bool = False  # H: values in signed decimal instead of hex (D068)
    scroll: int = 0  # PgUp / PgDn: L1 table rows scrolled past
    race_words: set[int] = field(default_factory=set)  # words written by a lost update
    valid_only: bool = False  # V: list only lines that hold data (D069)


class Fonts:
    """The three monospaced fonts the UI uses."""

    def __init__(self):
        self.text = pygame.font.SysFont(FONT_NAMES, FONT_SIZE)
        self.small = pygame.font.SysFont(FONT_NAMES, SMALL_FONT_SIZE)
        self.title = pygame.font.SysFont(FONT_NAMES, TITLE_FONT_SIZE, bold=True)


WORD_CHARS = 8  # one 32-bit value: 8 hex digits, or up to 8 decimal characters


def format_word(value: int, decimal: bool) -> tuple[str, bool]:
    """Text of a 32-bit value and whether it stayed hex because it did not fit (D068).

    Hex: 8 digits. Decimal: signed, like a C int, right-aligned in 8 characters;
    a value that needs more (usually an address) stays hex with "0x".
    """
    if not decimal:
        return f"{value:08x}", False
    signed = value - (1 << 32) if value >= 1 << 31 else value
    text = str(signed)
    if len(text) <= WORD_CHARS:
        return text.rjust(WORD_CHARS), False
    return f"0x{value:08x}", True


def draw_text(surface, font, text: str, position: tuple[int, int], color=TEXT) -> None:
    """Draw one line of text with its top-left corner at `position`."""
    surface.blit(font.render(text, True, color), position)


def draw_panel(surface, rect, outline=BORDER) -> None:
    """Fill a panel's background and draw its border."""
    pygame.draw.rect(surface, PANEL, rect)
    pygame.draw.rect(surface, outline, rect, width=2)
