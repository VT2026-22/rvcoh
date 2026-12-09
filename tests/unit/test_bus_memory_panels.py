"""Bus history and DMEM display tests without a visible window."""

import os
import sys
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # noqa: E402
import pytest  # noqa: E402
from pygame import Rect  # noqa: E402

from rvcoh.config import load_config  # noqa: E402
from rvcoh.elf_loader import ELFLoader  # noqa: E402
from rvcoh.system import System  # noqa: E402
from ui.__main__ import main  # noqa: E402
from ui.app import KEY_HELP, App  # noqa: E402
from ui.bus_panel import HISTORY_SIZE, BusPanel, queued_requests  # noqa: E402
from ui.memory_panel import PAGE_WORDS, first_symbol_page, memory_words, page_count  # noqa: E402
from ui.theme import WINDOW_SIZE, Fonts  # noqa: E402

CASE = Path(__file__).resolve().parents[2] / "programs/scenarios/two_harts"


@pytest.fixture
def app():
    return App(load_config(CASE / "config.yaml"), ELFLoader.from_file(CASE / "main.elf").parse())


def test_bus_history_tracks_transfers_and_rebuilds_after_back(app):
    observed = None
    for _ in range(295):
        before = tuple(app.bus_panel.recent)
        app.step()
        active = app.system.bus.active
        if active is not None and active.selected_cycle == app.system.cycle:
            observed = app.system.cycle, before
            assert app.bus_panel.recent[0].address == active.address
            assert app.bus_panel.recent[0].ready == active.ready_cycle
            assert app.bus_panel.recent[0].kind == active.bus_tx
    assert len(app.bus_panel.recent) == HISTORY_SIZE
    assert observed is not None
    cycle, expected = observed
    while app.system.cycle > cycle:
        app.back()
    app.back()
    assert app.system.cycle == cycle - 1
    assert tuple(app.bus_panel.recent) == expected
    app.reset()
    assert not app.bus_panel.recent


def test_queue_shows_next_request_first_and_skips_cancelled(app):
    bus = app.system.bus
    h0 = bus.enqueue(0, app.system.dmem.base_address, "read")
    h1 = bus.enqueue(1, app.system.dmem.base_address + 4, "write")
    assert queued_requests(bus) == [h0, h1]
    bus.last_selected = 0
    assert queued_requests(bus) == [h1, h0]
    h1.cancelled = True
    assert queued_requests(bus) == [h0]


def test_memory_pages_cover_the_last_word_without_overrun(app):
    size = app.system.dmem.size
    first = memory_words(app.system, -1)
    last = memory_words(app.system, page_count(size) + 5)
    assert len(first) == PAGE_WORDS
    assert first[0].address == app.system.dmem.base_address
    assert last[-1].address == app.system.dmem.end_address - 4
    assert page_count(51) == 1 and page_count(52) == 2
    app.handle_key(pygame.K_LEFTBRACKET)
    assert app.memory_page == 0
    app.handle_key(pygame.K_RIGHTBRACKET)
    assert app.memory_page == 1 and app.display.scroll == 0
    app.handle_key(pygame.K_HOME)
    assert app.memory_page == 0


def test_panels_show_dirty_latest_value_without_changing_hardware(app):
    results = app.image.symbols["results"]
    for _ in range(295):
        app.step()
        words = memory_words(app.system, 0)
        dirty = [word for word in words if word.address == results and word.latest != word.stored]
        if dirty:
            break
    assert dirty and dirty[0].latest == 12
    before = hardware_view(app)
    pygame.font.init()
    try:
        app.draw(pygame.Surface(WINDOW_SIZE), Fonts())
        app.handle_key(pygame.K_h)
        app.draw(pygame.Surface(WINDOW_SIZE), Fonts())
    finally:
        pygame.font.quit()
    assert hardware_view(app) == before


def hardware_view(app):
    system = app.system
    return (
        system.cycle,
        system.stats.to_dict(),
        system.dmem.read_bytes(system.dmem.base_address, system.dmem.size),
        tuple(tuple(tuple(order) for order in cache.lru) for cache in system.caches),
        tuple(app.bus_panel.recent),
    )


def test_uncached_memory_panel_does_not_invent_snoop_traffic(app, monkeypatch):
    system = System(app.config, app.image, use_cache=False)
    system.step()
    panel = BusPanel()
    panel.observe(system.bus, system.cycle)
    text = []
    monkeypatch.setattr("ui.bus_panel.draw_text", lambda *args: text.append(args[2]))
    pygame.font.init()
    try:
        panel.draw(pygame.Surface((300, 500)), Fonts(), Rect(0, 0, 300, 500), system.bus, 1)
    finally:
        pygame.font.quit()
    assert "Direct DMEM (golden model)" in text
    assert not panel.recent
    assert all(word.stored == word.latest for word in memory_words(system, 0))


def test_ui_entrypoint_draws_real_frames_and_handles_events(monkeypatch):
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    monkeypatch.setattr(
        sys, "argv", ["python -m ui", str(CASE / "main.elf"), "--config", str(CASE / "config.yaml")]
    )
    rendered_cycles = []
    real_draw, real_flip = App.draw, pygame.display.flip

    def draw(app, surface, fonts):
        rendered_cycles.append((app.system.cycle, app.memory_page, app.display.decimal))
        real_draw(app, surface, fonts)

    def flip():
        real_flip()
        if len(rendered_cycles) == 1:
            for key in (pygame.K_SPACE, pygame.K_RIGHTBRACKET, pygame.K_h):
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        else:
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    monkeypatch.setattr(App, "draw", draw)
    monkeypatch.setattr(pygame.display, "flip", flip)
    main()
    assert rendered_cycles == [(0, 0, False), (1, 1, True)]


def test_bus_history_records_transfer_when_step_raises():
    config = load_config(CASE / "config.yaml")
    image = ELFLoader.from_file(CASE / "main.elf").parse()
    probe = System(config, image)
    first_select_cycle = None
    for _ in range(295):
        probe.step()
        if probe.bus.active is not None and probe.bus.active.selected_cycle == probe.cycle:
            first_select_cycle = probe.cycle
            break
    assert first_select_cycle is not None
    limited = replace(config, system=replace(config.system, max_cycles=first_select_cycle))
    app = App(limited, image)
    for _ in range(first_select_cycle):
        app.step()
    assert app.message and "max_cycles" in app.message
    assert app.system.bus.active is not None
    assert app.bus_panel.recent
    assert app.bus_panel.recent[0].selected == first_select_cycle
    assert app.bus_panel.recent[0].address == app.system.bus.active.address


def test_memory_starts_on_first_symbol_page_and_draws_variable_names(monkeypatch):
    config = load_config(CASE / "config.yaml")
    image = ELFLoader.from_file(CASE / "main.elf").parse()
    probe = System(config, image)
    dmem_base, dmem_end = probe.dmem.base_address, probe.dmem.end_address
    shifted_addr = dmem_base + 3 * PAGE_WORDS * 4 + 8
    shifted = replace(image, symbols={"_start": dmem_base, "late_var": shifted_addr})
    assert first_symbol_page(shifted.symbols, dmem_base, dmem_end) == 3
    app = App(config, shifted)
    assert app.memory_page == 3
    app.handle_key(pygame.K_LEFTBRACKET)
    assert app.memory_page == 2
    app.handle_key(pygame.K_HOME)
    assert app.memory_page == 3
    drawn = []
    monkeypatch.setattr("ui.memory_panel.draw_text", lambda *args: drawn.append(args[2]))
    pygame.font.init()
    try:
        app.draw(pygame.Surface(WINDOW_SIZE), Fonts())
    finally:
        pygame.font.quit()
    assert "late_var" in drawn


def test_key_help_lists_memory_paging_keys():
    assert "[" in KEY_HELP and "]" in KEY_HELP and "Home" in KEY_HELP
