"""Check stdout syscalls at execute, retirement and timing boundaries."""

import pytest

from rvcoh.bus import Bus
from rvcoh.hart import Hart
from rvcoh.memory import DataMemory, InstructionMemory


@pytest.fixture
def hart():
    core = Hart(2, InstructionMemory(32), Bus(DataMemory(64)))
    core.imem.write(0, 0x73, 4)
    core.imem.write(4, 0x00100293, 4)  # addi x5, x0, 1；write 後繼續執行
    core.dmem.write_bytes(core.dmem.base_address + 1, b"hello\n")
    core.write_reg(17, 64)
    core.write_reg(10, 1)
    core.write_reg(11, core.dmem.base_address + 1)
    core.write_reg(12, 6)
    return core


def test_write_captures_bytes_and_commits_only_in_write_back(hart):
    before = hart.regs.copy()
    result = hart.execute(hart.decode(hart.fetch()))
    assert result.output == b"hello\n"
    assert result.address is None and result.next_pc == 4
    hart.dmem.write_bytes(hart.read_reg(11), b"other\n")
    hart.memory_access(result)
    assert hart.regs == before and hart.pc == 0
    assert hart.console.lines == [] and hart.console.pending == {}
    hart.write_back(result)
    assert hart.console.drain_lines() == [(2, b"hello")]
    assert hart.read_reg(10) == 6 and hart.pc == 4 and not hart.exited
    assert hart.regs[:10] + hart.regs[11:] == before[:10] + before[11:]
    assert not hart.bus.pending and not hart.dmem.pending
    assert hart.step().op == "ADDI" and hart.read_reg(5) == 1


@pytest.mark.parametrize("duration", [1, 3, 5])
def test_write_waits_only_for_ecall_base_cycles(hart, duration):
    hart.instruction_cycles["ECALL"] = duration
    for cycle in range(1, duration):
        assert hart.tick(cycle) is None
        assert hart.console.lines == [] and hart.read_reg(10) == 1 and hart.pc == 0
    assert hart.tick(duration).op == "ECALL"
    assert hart.console.drain_lines() == [(2, b"hello")]
    assert hart.read_reg(10) == 6 and hart.pc == 4
    assert not hart.bus.pending and not hart.dmem.pending


@pytest.mark.parametrize("fd", [0, 2, 0xFFFFFFFF])
def test_invalid_fd_preserves_state(hart, fd):
    hart.write_reg(10, fd)
    before = hart.regs.copy()
    with pytest.raises(ValueError, match=f"Hart 2, PC=0x00000000:.*fd: {fd}"):
        hart.step()
    assert hart.regs == before and hart.pc == 0
    assert hart.console.pending == {} and hart.console.lines == []


@pytest.mark.parametrize("address,size", [(0, 1), (0x8000003F, 2), (0x80000000, 0xFFFFFFFF)])
def test_invalid_buffer_does_not_partially_output(hart, address, size):
    hart.write_reg(11, address)
    hart.write_reg(12, size)
    before = hart.regs.copy()
    with pytest.raises(IndexError, match=f"Hart 2, PC=0x00000000:.*0x{address:08x}"):
        hart.step()
    assert hart.regs == before and hart.pc == 0
    assert hart.console.pending == {} and hart.console.lines == []


def test_zero_length_ignores_pointer_and_returns_zero(hart):
    hart.write_reg(11, 0)
    hart.write_reg(12, 0)
    hart.step()
    assert hart.read_reg(10) == 0 and hart.pc == 4
    assert hart.console.lines == []


def test_write_accepts_exact_end_boundary_and_embedded_nul(hart):
    hart.dmem.write_bytes(hart.dmem.end_address - 3, b"a\x00b")
    hart.write_reg(11, hart.dmem.end_address - 3)
    hart.write_reg(12, 3)
    hart.step()
    assert hart.console.pending[2] == b"a\x00b" and hart.read_reg(10) == 3
    hart.imem.write(4, 0x73, 4)
    hart.write_reg(17, 93)
    hart.write_reg(10, 0)
    hart.step()
    assert hart.console.drain_lines() == [(2, b"a\x00b")]
    assert hart.exited and hart.exit_code == 0


def test_reset_cancels_uncommitted_output_and_own_partial_line(hart):
    hart.console.write(2, b"old")
    hart.console.write(1, b"other")
    hart.instruction_cycles["ECALL"] = 3
    hart.tick(1)
    hart.reset(4, hart.dmem.end_address, 3)
    assert hart.console.lines == [] and hart.console.pending == {1: b"other"}
    assert hart.pending_result is None
    assert hart.tick(2).op == "ADDI"
