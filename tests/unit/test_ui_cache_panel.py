"""Check the L1 table: which lines are listed, what changed, names and scrolling (D064)."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from pathlib import Path  # noqa: E402

import pygame  # noqa: E402
import pytest  # noqa: E402

from rvcoh.config import Config  # noqa: E402
from rvcoh.elf_loader import ELFImage, ELFSegment  # noqa: E402
from rvcoh.memory import DMEM_BASE  # noqa: E402
from ui.app import App  # noqa: E402
from ui.cache_panel import CachePanel, filling_address, snapshot, table_rows  # noqa: E402
from ui.theme import WINDOW_SIZE, Fonts  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LUI_S0 = 0x80000437  # lui s0, 0x80000: s0 = DMEM_BASE
LW = 0x00042283  # lw t0, 0(s0)
SW = 0x00542023  # sw t0, 0(s0)
NOP = 0x00000013
SPIN = 0x0000006F  # jal zero, 0


@pytest.fixture(scope="module")
def fonts():
    pygame.font.init()
    yield Fonts()
    pygame.font.quit()


def two_hart_app(hart_0, hart_1, symbols=None):
    """Hart 0 runs from address 0, Hart 1 from 0x100; both share DMEM_BASE."""
    code_0 = b"".join(word.to_bytes(4, "little") for word in hart_0)
    code_1 = b"".join(word.to_bytes(4, "little") for word in hart_1)
    image = ELFImage(
        0,
        (ELFSegment(0, len(code_0), 5, code_0), ELFSegment(0x100, len(code_1), 5, code_1)),
        symbols or {},
    )
    config = Config.from_mapping({"system": {"num_cores": 2}, "dmem": {"latency": 3}})
    app = App(config, image, source_root=ROOT)
    app.system.harts[1].pc = 0x100
    return app


def run_until(app, condition, limit=200):
    for _ in range(limit):
        if condition():
            return
        app.step()
    raise AssertionError("condition never became true")


def test_only_valid_lines_are_listed():
    app = two_hart_app([LUI_S0, LW, SPIN], [SPIN])
    cache = app.system.caches[0]
    assert table_rows(cache, snapshot(cache)) == []
    run_until(app, lambda: cache.state_of(DMEM_BASE) == "S")  # filled when the bus selects it
    rows = table_rows(cache, app.previous_caches[0])
    assert [(row.address, row.state) for row in rows] == [(DMEM_BASE, "S")]
    assert rows[0].changed and not rows[0].invalidated
    app.step()  # waiting for the bus: the line stays, but nothing changed this cycle
    assert not table_rows(cache, app.previous_caches[0])[0].changed


def test_an_invalidated_line_is_listed_for_exactly_one_cycle():
    # Hart 1 reads the line first; Hart 0 then writes it and takes it away.
    app = two_hart_app([LUI_S0, *[NOP] * 12, SW, SPIN], [LUI_S0, LW, SPIN])
    cache_1 = app.system.caches[1]
    run_until(app, lambda: cache_1.state_of(DMEM_BASE) == "S")
    run_until(app, lambda: cache_1.state_of(DMEM_BASE) == "I")
    rows = table_rows(cache_1, app.previous_caches[1])
    assert [(row.address, row.state, row.invalidated, row.changed) for row in rows] == [
        (DMEM_BASE, "I", True, True)
    ]
    app.step()
    assert table_rows(cache_1, app.previous_caches[1]) == []


def test_the_line_a_hart_waits_for_is_marked_filling():
    app = two_hart_app([LUI_S0, LW, SPIN], [SPIN])
    hart, cache = app.system.harts[0], app.system.caches[0]
    run_until(app, lambda: hart.pending_request is not None)
    run_until(app, lambda: hart.pending_request.selected_cycle is not None)
    assert filling_address(hart) == DMEM_BASE
    rows = table_rows(cache, None, filling_address(hart))
    assert [(row.state, row.filling) for row in rows] == [("S", True)]
    run_until(app, lambda: hart.pending_request is None)  # retired: no longer filling
    assert filling_address(hart) is None
    assert [row.filling for row in table_rows(cache, None, None)] == [False]


def test_without_a_previous_snapshot_nothing_is_marked():
    app = two_hart_app([LUI_S0, LW, SPIN], [SPIN])
    run_until(app, lambda: app.system.harts[0].pc == 8)
    rows = table_rows(app.system.caches[0], None)
    assert len(rows) == 1 and not rows[0].changed and not rows[0].invalidated


def test_variable_names_skip_runtime_symbols_and_other_lines():
    symbols = {"counter_a": DMEM_BASE, "counter_b": DMEM_BASE + 4, "far": DMEM_BASE + 64}
    symbols |= {"_end": DMEM_BASE + 8, "main": 0x40, ".L1": DMEM_BASE}
    panel = CachePanel(symbols, DMEM_BASE, DMEM_BASE + 1024)
    assert panel.names_in(DMEM_BASE, 16) == ["counter_a", "counter_b"]
    assert panel.names_in(DMEM_BASE + 64, 16) == ["far"]
    assert panel.names_in(DMEM_BASE + 16, 16) == []


@pytest.mark.parametrize(
    "width, line_size, words", [(470, 16, 4), (300, 16, 2), (200, 16, 1), (900, 64, 10)]
)
def test_data_words_shrink_to_fit(width, line_size, words):
    # 8-pixel characters: 20 for the fixed columns, then 9 per word (8 digits + space)
    assert CachePanel({}, 0, 0)._words_that_fit(width, 8, line_size) == words


def test_page_keys_scroll_the_table_but_never_above_the_top():
    app = two_hart_app([SPIN], [SPIN])
    app.handle_key(pygame.K_PAGEDOWN)
    app.handle_key(pygame.K_PAGEDOWN)
    assert app.cache_scroll == 8
    for _ in range(3):
        app.handle_key(pygame.K_PAGEUP)
    assert app.cache_scroll == 0


@pytest.mark.parametrize("scroll", [0, 3, 1000])
def test_a_long_table_draws_at_any_scroll(scroll, fonts):
    # Hart 0 stores to 12 lines of its stack, so its table is longer than its panel.
    program = [LUI_S0]
    for line in range(12):
        offset = -16 * (line + 1)  # sw zero, offset(sp)
        high, low = (offset >> 5) & 0x7F, offset & 0x1F
        program.append(high << 25 | 2 << 15 | 2 << 12 | low << 7 | 0x23)
    app = two_hart_app(program + [SPIN], [SPIN])
    run_until(app, lambda: app.system.harts[0].pc == 4 * len(program))
    assert len(table_rows(app.system.caches[0], None)) == 12
    app.cache_scroll = scroll
    surface = pygame.Surface(WINDOW_SIZE)
    app.draw(surface, fonts)


def test_golden_model_has_no_l1_table(fonts):
    panel = CachePanel({}, 0, 0)
    surface = pygame.Surface(WINDOW_SIZE)
    panel.draw(surface, fonts, pygame.Rect(0, 0, 400, 200), None, None, 0)
