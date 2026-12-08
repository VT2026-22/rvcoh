"""Check D068: hex / decimal display, MISS / UPGRADE status and lost-update detection."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from pathlib import Path  # noqa: E402

import pygame  # noqa: E402
import pytest  # noqa: E402

from rvcoh.config import Config  # noqa: E402
from rvcoh.elf_loader import ELFImage, ELFSegment  # noqa: E402
from rvcoh.memory import DMEM_BASE  # noqa: E402
from ui.app import App  # noqa: E402
from ui.core_panel import hart_status  # noqa: E402
from ui.race_watch import Before, RaceWatch  # noqa: E402
from ui.theme import WINDOW_SIZE, Fonts, format_word  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LUI_S0 = 0x80000437  # lui  s0, 0x80000: s0 = DMEM_BASE (the counter)
LW = 0x00042283  # lw   t0, 0(s0)
INC = 0x00128293  # addi t0, t0, 1
SW = 0x00542023  # sw   t0, 0(s0)
NOP = 0x00000013
SPIN = 0x0000006F  # jal  zero, 0
COUNTER_PLUS_PLUS = [LUI_S0, LW, INC, SW, SPIN]


@pytest.fixture(scope="module")
def fonts():
    pygame.font.init()
    yield Fonts()
    pygame.font.quit()


def two_hart_app(hart_0, hart_1):
    """Hart 0 runs from address 0, Hart 1 from 0x100; `counter` is at DMEM_BASE."""
    code_0 = b"".join(word.to_bytes(4, "little") for word in hart_0)
    code_1 = b"".join(word.to_bytes(4, "little") for word in hart_1)
    segments = (ELFSegment(0, len(code_0), 5, code_0), ELFSegment(0x100, len(code_1), 5, code_1))
    image = ELFImage(0, segments, {"counter": DMEM_BASE})
    config = Config.from_mapping({"system": {"num_cores": 2}, "dmem": {"latency": 3}})
    app = App(config, image, source_root=ROOT)
    app.system.harts[1].pc = 0x100
    return app


def run(app, cycles=80):
    for _ in range(cycles):
        app.step()


# ---- Hex / decimal ------------------------------------------------------------


@pytest.mark.parametrize(
    "value, decimal, expected",
    [
        (0x2A, False, ("0000002a", False)),
        (0x2A, True, ("      42", False)),
        (0xFFFFFFFF, True, ("      -1", False)),  # signed, like a C int
        (99999999, True, ("99999999", False)),
        (100000000, True, ("0x05f5e100", True)),  # 9 digits: too long, kept hex
        (0x8000FBD0, True, ("0x8000fbd0", True)),  # an address
        (0xFFFFFFFF - 9999998, True, ("-9999999", False)),
    ],
)
def test_format_word(value, decimal, expected):
    assert format_word(value, decimal) == expected


def test_h_switches_between_hex_and_decimal(fonts):
    app = two_hart_app(COUNTER_PLUS_PLUS, [SPIN])
    assert not app.display.decimal
    app.handle_key(pygame.K_h)
    assert app.display.decimal
    run(app, 10)
    app.draw(pygame.Surface(WINDOW_SIZE), fonts)
    app.handle_key(pygame.K_h)
    assert not app.display.decimal


# ---- MISS / UPGRADE ------------------------------------------------------------


def test_status_names_a_miss_then_an_upgrade():
    # Hart 1 reads the line first (S), so Hart 0's later store needs an upgrade.
    app = two_hart_app([LUI_S0, LW, NOP, NOP, SW, SPIN], [SPIN])
    hart = app.system.harts[0]
    seen = []
    for _ in range(40):
        app.step()
        status = hart_status(hart)
        if not seen or seen[-1] != status:
            seen.append(status)
    assert seen == ["running", "MISS", "running", "UPGRADE", "running"]


def test_waiting_line_is_named_in_the_title(fonts):
    app = two_hart_app([LUI_S0, LW, SPIN], [SPIN])
    run(app, 2)
    assert hart_status(app.system.harts[0]) == "MISS"
    app.draw(pygame.Surface(WINDOW_SIZE), fonts)


# ---- Lost updates ---------------------------------------------------------------


def test_two_unlocked_increments_lose_one_update():
    app = two_hart_app(COUNTER_PLUS_PLUS, COUNTER_PLUS_PLUS)
    run(app)
    assert app.system.debug_read(DMEM_BASE, 4) == 1  # one increment was lost
    races = app.race_watch.races
    assert len(races) == 1 and races[0].word == DMEM_BASE and races[0].number == 1
    assert {races[0].winner, races[0].loser} == {0, 1}
    assert app.display.race_words == {DMEM_BASE}
    assert "overwrote" in app.race_text(races[0]) and "counter" in app.race_text(races[0])


def test_increments_one_after_the_other_are_not_a_race():
    late = [LUI_S0, *[NOP] * 30, LW, INC, SW, SPIN]  # starts after Hart 0 has stored
    app = two_hart_app(COUNTER_PLUS_PLUS, late)
    run(app, 120)
    assert app.system.debug_read(DMEM_BASE, 4) == 2
    assert app.race_watch.races == [] and app.display.race_words == set()


def test_back_and_reset_keep_races_consistent():
    app = two_hart_app(COUNTER_PLUS_PLUS, COUNTER_PLUS_PLUS)
    run(app)
    race = app.race_watch.races[0]
    app.back()  # replays everything: the same race is found again
    assert app.race_watch.races == [race]
    app.reset()
    assert app.race_watch.races == [] and app.display.race_words == set()


class Hart:
    """Just enough of a Hart for RaceWatch: its id, its pc after the cycle and IMEM."""

    def __init__(self, hart_id, word, pc=4):
        self.hart_id, self.word, self.pc = hart_id, word, pc
        self.imem = self  # IMEM.read() returns the one instruction word

    def read(self, address, size):
        return self.word


def access(watch, cycle, hart_id, op):
    """Make one Hart retire a memory instruction at DMEM_BASE in `cycle`."""
    byte_store = SW & ~0x7000
    hart = Hart(hart_id, {"LW": LW, "SW": SW, "SB": byte_store}[op])
    regs = [0] * 32
    regs[8] = DMEM_BASE  # s0
    return watch.observe(cycle, [Before(0, tuple(regs))], [hart])


@pytest.mark.parametrize(
    "sequence, races",
    [
        ([(0, "LW"), (1, "SW"), (0, "SW")], 1),  # the classic lost update
        ([(0, "LW"), (0, "SW"), (1, "SW")], 0),  # Hart 1 never read the old value
        ([(0, "SW"), (0, "LW"), (0, "SW")], 0),  # one Hart alone
        ([(1, "SW"), (0, "LW"), (0, "SW")], 0),  # Hart 0 read Hart 1's value first
        ([(0, "LW"), (1, "SW"), (0, "SW"), (0, "SW")], 1),  # reported once, not again
        ([(0, "LW"), (1, "LW"), (0, "SW"), (1, "SW")], 1),  # both read, both write
        ([(0, "LW"), (0, "SW"), (1, "SW"), (0, "SW")], 0),  # earlier load was consumed
        ([(0, "LW"), (1, "SB"), (0, "SB")], 0),  # subword stores are outside this heuristic
    ],
)
def test_lost_update_rule(sequence, races):
    watch = RaceWatch()
    for cycle, (hart_id, op) in enumerate(sequence, start=1):
        access(watch, cycle, hart_id, op)
    assert len(watch.races) == races


def test_a_later_store_clears_the_red_mark():
    watch = RaceWatch()
    for cycle, (hart_id, op) in enumerate([(0, "LW"), (1, "SW"), (0, "SW")], start=1):
        access(watch, cycle, hart_id, op)
    assert watch.marked_words == {DMEM_BASE}
    access(watch, 9, 1, "SW")
    assert watch.marked_words == set()


def test_a_hart_that_did_not_move_on_did_not_retire():
    watch = RaceWatch()
    hart = Hart(0, SW, pc=0)  # same pc as before: still waiting for the bus
    assert watch.observe(1, [Before(0, tuple([0] * 32))], [hart]) == []
    assert watch.last_store == {}
