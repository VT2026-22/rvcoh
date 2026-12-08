"""Check the UI controller and layout without opening a real window.

SDL's dummy video driver lets pygame draw onto an off-screen surface, so the
tests run anywhere (CI, no display).
"""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from fractions import Fraction  # noqa: E402
from itertools import combinations  # noqa: E402
from pathlib import Path  # noqa: E402

import pygame  # noqa: E402
import pytest  # noqa: E402

from rvcoh.config import Config  # noqa: E402
from rvcoh.elf_loader import ELFImage, ELFLoader, ELFSegment  # noqa: E402
from rvcoh.memory import DMEM_BASE  # noqa: E402
from ui.app import DEFAULT_SPEED, SPEEDS, App, run_window  # noqa: E402
from ui.core_panel import hart_status  # noqa: E402
from ui.layout import MAX_UI_HARTS, make_layout  # noqa: E402
from ui.theme import WINDOW_SIZE, Fonts  # noqa: E402

TWO_HARTS = Path(__file__).resolve().parents[2] / "programs/scenarios/two_harts/main.elf"
SPIN = 0x0000006F  # jal zero, 0
EXIT = [0x00000513, 0x05D00893, 0x00000073]  # a0 = 0; a7 = 93; ecall
BAD = 0xFFFFFFFF  # not an instruction


def make_app(words, cores=1):
    config = Config.from_mapping({"system": {"num_cores": cores}})
    code = b"".join(word.to_bytes(4, "little") for word in words)
    return App(config, ELFImage(0, (ELFSegment(0, len(code), 5, code),), {}))


def two_harts_app():
    return App(
        Config.from_mapping({"system": {"num_cores": 2}}), ELFLoader.from_file(TWO_HARTS).parse()
    )


def snapshot(app):
    """Everything a student can see: cycle, each Hart, and memory as the program sees it."""
    system = app.system
    harts = [(h.pc, list(h.regs), hart_status(h), h.exit_code) for h in system.harts]
    memory = system.bus.debug_read_bytes(None, DMEM_BASE, system.dmem.size)
    return system.cycle, harts, memory


@pytest.fixture(scope="module")
def fonts():
    pygame.font.init()
    yield Fonts()
    pygame.font.quit()


# ---- Layout (PLAN §4, D064) -------------------------------------------------


@pytest.mark.parametrize("num_harts", range(1, MAX_UI_HARTS + 1))
def test_every_panel_fits_and_none_overlap(num_harts):
    window = pygame.Rect((0, 0), WINDOW_SIZE)
    for selected in range(num_harts):
        layout = make_layout(num_harts, selected)
        harts = layout.detailed + layout.summaries
        assert sorted(hart for hart, _ in harts) == list(range(num_harts))
        assert [hart for hart, _ in layout.caches] == [hart for hart, _ in layout.detailed]
        boxes = harts + layout.caches
        rects = [layout.header, layout.bus, layout.memory] + [rect for _, rect in boxes]
        assert all(window.contains(rect) and rect.width > 0 and rect.height > 0 for rect in rects)
        assert not any(a.colliderect(b) for a, b in combinations(rects, 2))


@pytest.mark.parametrize("num_harts, stacked", [(1, False), (2, True), (3, False), (4, False)])
def test_hart_and_l1_boxes_stack_only_in_narrow_columns(num_harts, stacked):
    """D069: 2 Harts put the L1 box under the Hart box; wider columns put it beside."""
    layout = make_layout(num_harts, 0)
    for (_, hart_box), (_, cache_box) in zip(layout.detailed, layout.caches, strict=True):
        if stacked:
            assert cache_box.top > hart_box.bottom and cache_box.left == hart_box.left
            assert cache_box.height >= 150  # room for a useful table
        else:
            assert cache_box.left > hart_box.right and cache_box.top == hart_box.top
            assert cache_box.height == hart_box.height


@pytest.mark.parametrize("num_harts", [1, 2])
def test_one_or_two_harts_are_all_detailed(num_harts):
    layout = make_layout(num_harts, 0)
    assert [hart for hart, _ in layout.detailed] == list(range(num_harts))
    assert layout.summaries == []


@pytest.mark.parametrize("num_harts", [3, 4])
def test_three_or_four_harts_show_the_selected_one_in_detail(num_harts):
    layout = make_layout(num_harts, 2)
    assert [hart for hart, _ in layout.detailed] == [2]
    assert [hart for hart, _ in layout.summaries] == [h for h in range(num_harts) if h != 2]


@pytest.mark.parametrize(("num_harts", "selected"), [(0, 0), (5, 0), (2, 2), (3, -1)])
def test_bad_layout_requests_are_refused(num_harts, selected):
    with pytest.raises(ValueError):
        make_layout(num_harts, selected)


def test_app_refuses_more_harts_than_the_ui_shows():
    with pytest.raises(ValueError, match="1 to 4 Harts"):
        make_app([SPIN], cores=5)


# ---- Controls ---------------------------------------------------------------


def test_step_advances_one_cycle_and_space_pauses_run_mode():
    app = make_app([SPIN])
    app.running = True
    assert app.handle_key(pygame.K_SPACE)
    assert app.system.cycle == 1 and not app.running


@pytest.mark.parametrize("cycles", [1, 7, 40])
def test_back_returns_exactly_to_the_previous_cycle(cycles):
    app = two_harts_app()
    for _ in range(cycles - 1):
        app.step()
    before = snapshot(app)
    app.step()
    app.handle_key(pygame.K_b)
    assert snapshot(app) == before


def test_back_at_cycle_zero_does_nothing():
    app = make_app([SPIN])
    app.back()
    assert app.system.cycle == 0


def test_reset_starts_over_and_clears_the_error():
    app = make_app([BAD])
    app.step()
    assert app.message
    app.handle_key(pygame.K_r)
    assert app.system.cycle == 0 and app.message == "" and not app.running


def test_run_mode_steps_by_speed_and_stops_when_finished():
    app = two_harts_app()
    app.handle_key(pygame.K_RETURN)
    assert app.running
    app.update()
    assert SPEEDS[app.speed] == 1 and app.system.cycle == 1  # default: one cycle per frame
    app.change_speed(+100)
    assert app.speed == len(SPEEDS) - 1
    while app.running:
        app.update()
    assert app.system.finished and not app.system.failed
    finished_at = app.system.cycle
    app.toggle_run()
    app.update()
    assert not app.running and app.system.cycle == finished_at


def test_speed_keys_stay_within_the_list():
    app = make_app([SPIN])
    assert app.speed == DEFAULT_SPEED
    for _ in range(len(SPEEDS) + 1):
        app.handle_key(pygame.K_MINUS)
    assert SPEEDS[app.speed] == Fraction(1, 10000)
    app.handle_key(pygame.K_EQUALS)
    assert SPEEDS[app.speed] == Fraction(1, 100)


@pytest.mark.parametrize(
    "speed, frames, cycles",
    [
        (Fraction(1, 10), 10, 1),
        (Fraction(1, 10), 25, 2),
        (Fraction(1, 100), 99, 0),
        (Fraction(1, 100), 100, 1),
        (Fraction(1, 10000), 9999, 0),
        (Fraction(1, 10000), 10000, 1),
        (5, 3, 15),
    ],
)
def test_slow_speeds_run_one_cycle_every_few_frames(speed, frames, cycles):
    app = make_app([SPIN])
    app.speed = SPEEDS.index(speed)
    app.toggle_run()
    for _ in range(frames):
        app.update()
    assert app.system.cycle == cycles


def test_pausing_forgets_partly_earned_cycles():
    app = make_app([SPIN])
    app.speed = SPEEDS.index(Fraction(1, 10))
    app.toggle_run()
    for _ in range(9):
        app.update()
    app.toggle_run()  # pause after 0.9 of a cycle
    app.toggle_run()  # run again: start counting from zero
    app.update()
    assert app.system.cycle == 0


def test_simulator_error_is_shown_not_raised():
    app = make_app([BAD])
    app.running = True
    app.update()
    assert "ValueError" in app.message and "Hart 0" in app.message
    assert not app.running


def test_step_and_run_keep_the_failure_cycle_until_recovery():
    app = make_app([BAD])
    app.step()
    failure_cycle, message = app.system.cycle, app.message
    app.handle_key(pygame.K_SPACE)
    app.handle_key(pygame.K_RETURN)
    app.update()
    assert not app.running
    assert (app.system.cycle, app.message) == (failure_cycle, message)


def test_run_mode_pauses_on_the_frame_that_retires_exit():
    app = make_app(EXIT)
    app.toggle_run()
    for _ in EXIT:
        app.update()
    assert app.system.finished and not app.running


def test_window_close_ignores_later_events_in_the_same_frame(monkeypatch):
    app = make_app([SPIN])
    app.toggle_run()
    events = [
        pygame.event.Event(pygame.QUIT),
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE),
    ]
    monkeypatch.setattr(pygame.event, "get", lambda: events)
    run_window(app, "rvcoh test")
    assert app.system.cycle == 0
    assert not pygame.get_init()


def test_back_after_an_error_replays_to_before_it():
    app = make_app([*EXIT[:2], BAD])
    for _ in range(3):
        app.step()
    assert app.message and app.system.cycle == 3
    app.back()
    assert app.message == "" and app.system.cycle == 2


@pytest.mark.parametrize("cores", [3, 4])
def test_tab_and_number_keys_choose_the_detailed_hart(cores):
    app = make_app([SPIN], cores=cores)
    app.handle_key(pygame.K_TAB)
    assert app.selected == 1
    app.handle_key(pygame.K_1 + cores - 1)
    assert app.selected == cores - 1
    app.handle_key(pygame.K_TAB)
    assert app.selected == 0
    app.handle_key(pygame.K_4 if cores == 3 else pygame.K_5)  # no such Hart: ignored
    assert app.selected == 0


def test_escape_closes_the_window():
    app = make_app([SPIN])
    assert app.handle_key(pygame.K_ESCAPE) is False


def test_hart_status_words():
    app = make_app(EXIT)
    hart = app.system.harts[0]
    assert hart_status(hart) == "running"
    while not app.system.finished:
        app.step()
    assert hart_status(hart) == "EXITED"


# ---- Drawing ----------------------------------------------------------------


@pytest.mark.parametrize("cores", range(1, MAX_UI_HARTS + 1))
def test_draw_runs_for_every_supported_core_count(cores, fonts):
    app = make_app([SPIN], cores=cores)
    surface = pygame.Surface(WINDOW_SIZE)
    for _ in range(3):
        app.draw(surface, fonts)
        app.step()
    app.message = "ValueError: " + "x" * 200  # a long error is cut to fit
    app.draw(surface, fonts)
