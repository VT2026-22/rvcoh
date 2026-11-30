"""Verify when memory, registers and PC change across the five Hart stages."""

import pytest

from rvcoh.bus import Bus
from rvcoh.hart import Hart
from rvcoh.memory import DMEM_BASE, DataMemory, InstructionMemory


@pytest.fixture
def hart():
    core = Hart(0, InstructionMemory(64), Bus(DataMemory(64)))
    core.reset(16, core.dmem.end_address, 1)
    return core


@pytest.mark.parametrize(
    ("funct3", "size", "value", "expected"),
    [
        (0, 1, 0x80, 0xFFFFFF80),
        (1, 2, 0x8000, 0xFFFF8000),
        (2, 4, 0x80000000, 0x80000000),
        (4, 1, 0x80, 0x80),
        (5, 2, 0x8000, 0x8000),
    ],
)
def test_load_reads_in_memory_stage_and_writes_in_write_back(hart, funct3, size, value, expected):
    hart.write_reg(1, DMEM_BASE)
    before = hart.regs.copy()
    word = (1 << 15) | (funct3 << 12) | (1 << 7) | 0x03
    result = hart.execute(hart.decode(word))
    assert result.address == DMEM_BASE and result.value is None
    assert hart.regs == before and hart.pc == 16

    hart.dmem.write(DMEM_BASE, value, size)
    assert hart.memory_access(result) is result
    assert result.value & 0xFFFFFFFF == expected
    assert hart.regs == before and hart.pc == 16

    hart.dmem.write(DMEM_BASE, 0, size)
    hart.write_back(result)
    assert hart.read_reg(1) == expected and hart.pc == 20


@pytest.mark.parametrize(("funct3", "size"), [(0, 1), (1, 2), (2, 4)])
def test_store_captures_operands_in_execute_but_writes_in_memory_stage(hart, funct3, size):
    hart.write_reg(1, DMEM_BASE)
    hart.write_reg(2, 0x12345678)
    word = (2 << 20) | (1 << 15) | (funct3 << 12) | 0x23
    result = hart.execute(hart.decode(word))
    assert result.address == DMEM_BASE and result.value == 0x12345678
    assert hart.dmem.read(DMEM_BASE, 4) == 0 and hart.pc == 16

    hart.write_reg(1, DMEM_BASE + 4)
    hart.write_reg(2, 0xFFFFFFFF)
    before = hart.regs.copy()
    hart.memory_access(result)
    assert hart.dmem.read(DMEM_BASE, size) == 0x12345678 & ((1 << (size * 8)) - 1)
    assert hart.dmem.read(DMEM_BASE + 4, 4) == 0
    assert hart.regs == before and hart.pc == 16
    hart.write_back(result)
    assert hart.regs == before and hart.pc == 20


def test_alu_bypasses_memory_and_wraps_only_at_register_write(hart, monkeypatch):
    def unexpected_memory_access(*args):
        pytest.fail("ALU instruction must not access DMEM")

    monkeypatch.setattr(hart.dmem, "read", unexpected_memory_access)
    monkeypatch.setattr(hart.dmem, "write", unexpected_memory_access)
    hart.write_reg(1, 0xFFFFFFFF)
    result = hart.execute(hart.decode(0x00108093))
    assert result.value == 0x100000000
    assert hart.read_reg(1) == 0xFFFFFFFF and hart.pc == 16
    hart.memory_access(result)
    assert hart.read_reg(1) == 0xFFFFFFFF and hart.pc == 16
    hart.write_back(result)
    assert hart.read_reg(1) == 0 and hart.pc == 20


@pytest.mark.parametrize("taken", [True, False])
def test_branch_updates_only_pc_at_write_back(hart, taken):
    hart.write_reg(1, 7)
    hart.write_reg(2, 7 if taken else 8)
    before = hart.regs.copy()
    result = hart.execute(hart.decode(0x00208463))
    assert result.next_pc == (24 if taken else 20)
    assert result.instruction.rd is None and result.value is None
    assert hart.regs == before and hart.pc == 16
    hart.memory_access(result)
    assert hart.regs == before and hart.pc == 16
    hart.write_back(result)
    assert hart.regs == before and hart.pc == (24 if taken else 20)


@pytest.mark.parametrize("word", [0x008000EF, 0x000080E7])
def test_jump_writes_link_and_pc_together_at_write_back(hart, word):
    hart.write_reg(1, 25)
    result = hart.execute(hart.decode(word))
    assert result.next_pc == 24 and result.value == 20
    assert hart.read_reg(1) == 25 and hart.pc == 16
    hart.memory_access(result)
    assert hart.read_reg(1) == 25 and hart.pc == 16
    hart.write_back(result)
    assert hart.read_reg(1) == 20 and hart.pc == 24


@pytest.mark.parametrize(("word", "expected_pc"), [(0x00100013, 20), (0x0080006F, 24)])
def test_write_back_ignores_x0_but_still_updates_pc(hart, word, expected_pc):
    result = hart.memory_access(hart.execute(hart.decode(word)))
    assert hart.pc == 16
    hart.write_back(result)
    assert hart.regs[0] == hart.read_reg(0) == 0 and hart.pc == expected_pc


@pytest.mark.parametrize("word", [0x0000A003, 0x0020A023])
@pytest.mark.parametrize(("address", "error_type"), [(DMEM_BASE + 1, ValueError), (0, IndexError)])
def test_data_access_error_occurs_in_memory_stage_before_write_back(
    hart, word, address, error_type
):
    hart.write_reg(1, address)
    before = hart.regs.copy()
    memory = hart.dmem.read_bytes(DMEM_BASE, hart.dmem.size)
    result = hart.execute(hart.decode(word))
    assert result.address == address
    assert hart.regs == before and hart.pc == 16
    with pytest.raises(error_type, match=f"Hart 0, PC=0x00000010:.*0x{address:08x}"):
        hart.memory_access(result)
    assert hart.regs == before and hart.pc == 16
    assert hart.dmem.read_bytes(DMEM_BASE, hart.dmem.size) == memory


def test_step_calls_all_five_stages_in_order(hart, monkeypatch):
    calls = []
    fetch, decode, execute = hart.fetch, hart.decode, hart.execute
    memory_access, write_back = hart.memory_access, hart.write_back

    def tracked_fetch():
        calls.append("fetch")
        return fetch()

    def tracked_decode(word):
        calls.append("decode")
        return decode(word)

    def tracked_execute(instruction):
        calls.append("execute")
        return execute(instruction)

    def tracked_memory(result):
        calls.append("memory_access")
        return memory_access(result)

    def tracked_write_back(result):
        calls.append("write_back")
        write_back(result)

    monkeypatch.setattr(hart, "fetch", tracked_fetch)
    monkeypatch.setattr(hart, "decode", tracked_decode)
    monkeypatch.setattr(hart, "execute", tracked_execute)
    monkeypatch.setattr(hart, "memory_access", tracked_memory)
    monkeypatch.setattr(hart, "write_back", tracked_write_back)
    hart.imem.write(16, 0x00500093, 4)
    assert hart.step().op == "ADDI"
    assert calls == ["fetch", "decode", "execute", "memory_access", "write_back"]
    assert hart.read_reg(1) == 5 and hart.pc == 20


def test_step_does_not_write_back_after_memory_error(hart, monkeypatch):
    def unexpected_write_back(result):
        pytest.fail("write-back must not run after a failed memory access")

    monkeypatch.setattr(hart, "write_back", unexpected_write_back)
    hart.write_reg(1, DMEM_BASE + 1)
    hart.imem.write(16, 0x0000A183, 4)
    before = hart.regs.copy()
    with pytest.raises(ValueError, match="misaligned address"):
        hart.step()
    assert hart.regs == before and hart.pc == 16
