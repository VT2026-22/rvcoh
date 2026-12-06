"""EBREAK is a fatal breakpoint, not a retired instruction or a successful exit."""

from pathlib import Path

import pytest

from rvcoh.__main__ import main
from rvcoh.bus import Bus
from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage, ELFLoader, ELFSegment
from rvcoh.hart import Hart
from rvcoh.memory import DataMemory, InstructionMemory
from rvcoh.system import System

EBREAK = 0x00100073


@pytest.mark.parametrize("timed", [False, True])
def test_ebreak_raises_without_changing_architectural_state(timed):
    hart = Hart(2, InstructionMemory(256), Bus(DataMemory(256)))
    hart.reset(64, hart.dmem.end_address, 4)
    hart.imem.write(64, EBREAK, 4)
    hart.instruction_cycles["EBREAK"] = 5  # An execution error is raised without waiting.
    registers = hart.regs.copy()
    memory = hart.dmem.read_bytes(hart.dmem.base_address, hart.dmem.size)
    with pytest.raises(RuntimeError, match="Hart 2, PC=0x00000040: EBREAK: breakpoint"):
        if timed:
            hart.tick(1)
        else:
            hart.step()
    assert hart.pc == 64 and hart.regs == registers
    assert hart.dmem.read_bytes(hart.dmem.base_address, hart.dmem.size) == memory
    assert not hart.exited and hart.exit_code is None and not hart.stalled
    assert hart.pending_request is None and hart.pending_result is None
    assert hart._execution is None


@pytest.mark.parametrize("use_cache", [True, False])
@pytest.mark.parametrize("check", [True, False])
def test_system_stops_without_retiring_ebreak_or_rolling_back_other_harts(use_cache, check):
    config = Config.from_mapping({"system": {"num_cores": 2, "check_invariants": check}})
    words = [0x00700293, EBREAK, 0x06300293]  # x5 = 7; ebreak; x5 = 99
    code = b"".join(word.to_bytes(4, "little") for word in words)
    system = System(
        config, ELFImage(64, (ELFSegment(64, len(code), 5, code),), {}), use_cache=use_cache
    )
    system.step()
    system.harts[0].pc = 72  # Only Hart 1 encounters the breakpoint.
    with pytest.raises(RuntimeError, match="Hart 1, PC=0x00000044: EBREAK"):
        system.run(100)
    assert system.cycle == 2 and not system.finished
    assert [hart.read_reg(5) for hart in system.harts] == [99, 7]
    assert system.harts[1].pc == 68 and system.harts[1].exit_code is None
    assert all(not hart.exited for hart in system.harts)
    if use_cache:
        assert system.stats.cycles == 2 and not system.stats.finished
        assert [h.instructions for h in system.stats.harts] == [2, 1]
        assert all(h.exit_cycle is None for h in system.stats.harts)
        assert system.stats.check_consistency() == []


def test_cli_propagates_ebreak_instead_of_reporting_success(monkeypatch, capsys):
    code = EBREAK.to_bytes(4, "little")
    image = ELFImage(0, (ELFSegment(0, 4, 5, code),), {})
    path = Path(__file__).resolve().parents[2] / "programs/scenarios/two_harts/main.elf"
    monkeypatch.setattr(ELFLoader, "parse", lambda self: image)
    monkeypatch.setattr("sys.argv", ["rvcoh", "run", str(path), "--steps", "100"])
    with pytest.raises(RuntimeError, match="Hart 0, PC=0x00000000: EBREAK"):
        main()
    assert "Program exited" not in capsys.readouterr().out
