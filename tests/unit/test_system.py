"""Check component ownership, cycle stepping and resumable System execution."""

import pytest

from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage, ELFSegment
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System


@pytest.fixture(params=[("2^6", "2^6"), ("1KiB", "2KiB")])
def system(request):
    imem_size, dmem_size = request.param
    config = Config.from_mapping(
        {
            "system": {"num_cores": 2},
            "imem": {"size": imem_size},
            "dmem": {"size": dmem_size, "stack_size": "2^4"},
        }
    )
    words = [0x00128293, 0x00000513, 0x05D00893, 0x00000073]
    code = b"".join(word.to_bytes(4, "little") for word in words)
    image = ELFImage(
        16,
        (
            ELFSegment(16, len(code), 5, code),
            ELFSegment(DMEM_BASE, 8, 6, b"\x07\0\0\0"),
        ),
        {},
    )
    return System(config, image)


def test_system_owns_loaded_memories_and_initialized_harts(system, capsys):
    assert system.imem.size == system.config.imem.size
    assert system.dmem.size == system.config.dmem.size
    assert system.dmem.read(DMEM_BASE, 4) == 7
    assert system.dmem.read(DMEM_BASE + 4, 4) == 0
    for index, hart in enumerate(system.harts):
        assert hart.bus is system.bus and system.bus.memory is system.dmem
        assert hart.imem is system.imem and hart.dmem is system.dmem
        assert hart.pc == system.image.entry_point
        assert hart.read_reg(10) == index and hart.read_reg(11) == 2
        assert hart.read_reg(2) == system.dmem.end_address - index * 16
    assert not system.finished and not system.failed
    assert capsys.readouterr().out == ""


def test_step_advances_each_hart_once_in_id_order(system, monkeypatch):
    order = []
    first_step, second_step = system.harts[0].tick, system.harts[1].tick

    def first(cycle):
        order.append(0)
        first_step(cycle)

    def second(cycle):
        order.append(1)
        second_step(cycle)

    monkeypatch.setattr(system.harts[0], "tick", first)
    monkeypatch.setattr(system.harts[1], "tick", second)
    system.step()
    assert order == [0, 1]
    assert system.cycle == 1
    assert [hart.pc for hart in system.harts] == [20, 20]
    assert [hart.read_reg(5) for hart in system.harts] == [1, 1]


def test_run_zero_and_resume_without_resetting(system, capsys):
    assert system.run(0) == 0
    assert system.harts[0].pc == 16
    assert system.run(2) == 2
    assert not system.finished
    system.dmem.write(DMEM_BASE + 4, 99, 4)
    assert system.run(64) == 2
    assert system.finished and not system.failed
    assert system.dmem.read(DMEM_BASE + 4, 4) == 99
    assert system.run(64) == 0
    assert system.harts[0].read_reg(5) == 1
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("state", ["exited", "stalled"])
def test_step_skips_inactive_hart(system, monkeypatch, state):
    def unexpected_step(cycle):
        pytest.fail("inactive Hart must not be stepped")

    setattr(system.harts[0], state, True)
    monkeypatch.setattr(system.harts[0], "tick", unexpected_step)
    system.step()
    assert system.harts[0].pc == 16
    assert system.harts[1].pc == 20


def test_failed_does_not_stop_other_harts(system):
    system.harts[0].exited = True
    system.harts[0].exit_code = 7
    assert system.failed and not system.finished
    assert system.run(64) == 4
    assert system.finished and system.failed
    assert system.harts[1].exit_code == 0


def test_run_propagates_instruction_error(system):
    system.imem.write(16, 0xFFFFFFFF, 4)
    with pytest.raises(ValueError, match="Hart 0, PC=0x00000010"):
        system.run(64)
    assert not system.finished
    assert [hart.pc for hart in system.harts] == [16, 16]


def test_negative_budget_is_rejected(system):
    with pytest.raises(ValueError, match="steps must be non-negative"):
        system.run(-1)
    assert system.harts[0].pc == 16
