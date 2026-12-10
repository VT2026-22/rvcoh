"""FENCE encodings, disassembly and ordering on the blocking Hart model."""

import pytest

from rvcoh.bus import Bus
from rvcoh.config import Config
from rvcoh.decoder import decode, disassemble
from rvcoh.elf_loader import ELFImage, ELFSegment
from rvcoh.hart import Hart
from rvcoh.memory import DMEM_BASE, DataMemory, InstructionMemory
from rvcoh.system import System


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
    word = (fm << 28) | 0x033F8F8F  # pred=rw, succ=rw, non-zero rd/rs1
    hart.imem.write(0, word, 4)
    before = hart.regs.copy()
    assert hart.step().op == "FENCE"
    assert hart.regs == before and hart.pc == 4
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


@pytest.mark.parametrize("latency", [3, 20])
@pytest.mark.parametrize("duration", [1, 4])
def test_fence_waits_for_prior_store_then_obeys_base_cycles(latency, duration):
    config = Config.from_mapping(
        {"imem": {"size": "2^6"}, "dmem": {"size": "2^8", "stack_size": "2^4", "latency": latency}}
    )
    words = [0x0020A023, 0x0FF0000F, 0x0000A183]  # sw x2,0(x1); fence; lw x3,0(x1)
    code = b"".join(word.to_bytes(4, "little") for word in words)
    system = System(config, ELFImage(0, (ELFSegment(0, len(code), 5, code),), {}))
    hart = system.harts[0]
    hart.write_reg(1, DMEM_BASE)
    hart.write_reg(2, 42)
    hart.instruction_cycles["FENCE"] = duration
    system.run(latency)  # the store misses in cycle 1 and waits for the bus
    assert hart.state == "WAIT_BUS" and hart.pc == 0
    system.step()  # cycle 1 + latency: the line is filled, the store hits and retires
    assert hart.pc == 4 and system.debug_read(DMEM_BASE, 4) == 42
    system.run(duration - 1)
    assert hart.pc == 4
    system.step()  # FENCE retires after its own base cycles
    assert hart.pc == 8 and system.cycle == 1 + latency + duration
    system.step()  # the load hits the line the store brought in
    assert hart.pc == 12 and hart.read_reg(3) == 42
