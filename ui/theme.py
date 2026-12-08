"""The look of the window: size, colors, fonts and two small drawing helpers.

Every panel takes its colors and fonts from here, so the whole UI can be
restyled in one place. Coherence-state colors follow PLAN §4: M red,
O orange, E purple, S green, I grey.
"""

import pygame

WINDOW_SIZE = (1280, 720)  # PLAN §4: readable on a classroom projector
FRAMES_PER_SECOND = 30

BACKGROUND = (22, 24, 30)
PANEL = (34, 37, 46)
BORDER = (72, 77, 92)
HIGHLIGHT = (250, 210, 80)  # outline of the selected Hart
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
    "EXITED": (140, 145, 160),
}

FONT_NAMES = "consolas,dejavusansmono,menlo,couriernew"  # first one installed wins
FONT_SIZE = 18
TITLE_FONT_SIZE = 20
LINE_HEIGHT = 22  # vertical distance between two lines of FONT_SIZE text
PADDING = 8  # space between a panel's border and its text


class Fonts:
    """The two monospaced fonts the UI uses."""

    def __init__(self):
        self.text = pygame.font.SysFont(FONT_NAMES, FONT_SIZE)
        self.title = pygame.font.SysFont(FONT_NAMES, TITLE_FONT_SIZE, bold=True)


def draw_text(surface, font, text: str, position: tuple[int, int], color=TEXT) -> None:
    """Draw one line of text with its top-left corner at `position`."""
    surface.blit(font.render(text, True, color), position)


def draw_panel(surface, rect, outline=BORDER) -> None:
    """Fill a panel's background and draw its border."""
    pygame.draw.rect(surface, PANEL, rect)
    pygame.draw.rect(surface, outline, rect, width=2)
