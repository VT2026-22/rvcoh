"""FENCE encodings, disassembly and ordering on the blocking Hart model."""

import pytest

from rvcoh.bus import Bus
from rvcoh.decoder import decode, disassemble
from rvcoh.hart import Hart
from rvcoh.memory import DataMemory, InstructionMemory


@pytest.mark.parametrize("pred", range(16))
@pytest.mark.parametrize("succ", range(16))
def test_fence_ordering_masks(pred, succ):
    instruction = decode((pred << 24) | (succ << 20) | 0x0F)
    assert instruction.op == "FENCE" and instruction.fm == 0
    assert instruction.pred == pred and instruction.succ == succ
    assert instruction.rd is None and instruction.rs1 is None


@pytest.mark.parametrize("fm", range(16))
def test_fence_ignores_reserved_registers_and_mode_for_execution(fm):
    hart = Hart(0, InstructionMemory(16), Bus(DataMemory(16)))
    word = (fm << 28) | 0x033F8F8F  # pred=rw、succ=rw、rd/rs1 非零
    hart.imem.write(0, word, 4)
    before = hart.regs.copy()
    assert hart.step().op == "FENCE"
    assert hart.regs == before and hart.pc == 4 and not hart.bus.pending
    assert decode(word).fm == fm


@pytest.mark.parametrize(
    "word,expected",
    [
        (0x0FF0000F, "fence iorw, iorw"),
        (0x0330000F, "fence rw, rw"),
        (0x0000000F, "fence 0, 0"),
        (0x8330000F, "fence rw, rw # fm=0x8"),
    ],
)
def test_fence_disassembly(word, expected):
    assert disassemble(decode(word)) == expected


@pytest.mark.parametrize("duration", [1, 4])
def test_fence_waits_for_prior_store_then_obeys_base_cycles(duration):
    memory = DataMemory(16, latency=3)
    bus = Bus(memory)
    hart = Hart(0, InstructionMemory(16), bus)
    for index, word in enumerate([0x0020A023, 0x0FF0000F, 0x0000A183]):
        hart.imem.write(index * 4, word, 4)  # sw x2,0(x1); fence; lw x3,0(x1)
    hart.write_reg(1, memory.base_address)
    hart.write_reg(2, 42)
    hart.instruction_cycles["FENCE"] = duration
    for cycle in range(1, 5):
        memory.tick(cycle)
        bus.tick(cycle)
        hart.tick(cycle)
    assert memory.read(memory.base_address, 4) == 42 and hart.pc == 4
    for cycle in range(5, 4 + duration):
        assert hart.tick(cycle) is None and hart.pc == 4
    assert hart.tick(4 + duration).op == "FENCE" and hart.pc == 8
    assert not bus.pending
    hart.tick(5 + duration)
    assert hart.pending_request.address == memory.base_address
