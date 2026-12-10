"""Check ECALL decoding and the Hart's exit syscall through all five stages."""

import pytest

from rvcoh.bus import Bus
from rvcoh.decoder import Instruction, decode
from rvcoh.hart import Hart
from rvcoh.memory import DataMemory, InstructionMemory


def test_decode_ecall_has_no_explicit_operands():
    assert decode(0x00000073) == Instruction(0x00000073, "ECALL")


@pytest.mark.parametrize("bit", [bit for bit in range(7, 32) if bit != 20])
def test_ecall_requires_exact_encoding(bit):
    with pytest.raises(ValueError, match="unsupported or invalid"):
        decode(0x00000073 | (1 << bit))


@pytest.fixture
def hart():
    core = Hart(2, InstructionMemory(32), Bus(DataMemory(64)))
    core.reset(16, core.dmem.end_address, 3)
    core.imem.write(16, 0x00000073, 4)
    core.imem.write(20, 0x00100293, 4)  # addi x5, x0, 1; must not run after exit
    return core


@pytest.mark.parametrize("code", [0, 1, 256, 0xFFFFFFFF])
def test_exit_commits_only_in_write_back(hart, code):
    hart.write_reg(17, 93)
    hart.write_reg(10, code)
    before = hart.regs.copy()
    memory = hart.dmem.read_bytes(hart.dmem.base_address, hart.dmem.size)
    result = hart.execute(hart.decode(hart.fetch()))
    assert result.exit_code == code and result.next_pc == 16
    assert not hart.exited and hart.exit_code is None and hart.pc == 16
    assert hart.memory_access(result) is result
    assert not hart.exited and hart.exit_code is None
    hart.write_back(result)
    assert hart.exited and hart.exit_code == code and hart.pc == 16
    assert hart.regs == before
    assert hart.dmem.read_bytes(hart.dmem.base_address, hart.dmem.size) == memory
    assert hart.step() is None and hart.read_reg(5) == 0


def test_exit_captures_a0_in_execute(hart):
    hart.write_reg(17, 93)
    hart.write_reg(10, 7)
    result = hart.execute(hart.decode(hart.fetch()))
    hart.write_reg(10, 8)
    hart.memory_access(result)
    hart.write_back(result)
    assert hart.exit_code == 7


@pytest.mark.parametrize("number", [0, 65, 94, 0xFFFFFFFF])
def test_unsupported_syscall_preserves_state(hart, number):
    hart.write_reg(17, number)
    before = hart.regs.copy()
    with pytest.raises(ValueError, match=f"Hart 2, PC=0x00000010:.*a7={number}"):
        hart.step()
    assert hart.regs == before and hart.pc == 16
    assert not hart.exited and hart.exit_code is None


def test_reset_allows_execution_after_exit(hart):
    hart.write_reg(17, 93)
    hart.step()
    assert hart.exited
    hart.reset(20, hart.dmem.end_address, 3)
    assert not hart.exited and hart.exit_code is None
    assert hart.step().op == "ADDI"
    assert hart.read_reg(5) == 1
