"""RV32M arithmetic vectors, register aliases, decode and delayed write-back."""

import pytest

from rvcoh.bus import Bus
from rvcoh.config import STUB_INSTRUCTION_CYCLES
from rvcoh.decoder import decode, disassemble
from rvcoh.hart import Hart
from rvcoh.memory import DataMemory, InstructionMemory

OPS = ("MUL", "MULH", "MULHSU", "MULHU", "DIV", "DIVU", "REM", "REMU")
MASK = 0xFFFFFFFF
# 每列依 OPS 順序列出 unsigned 32-bit 預期值，不用被測 ALU 產生答案。
VECTORS = [
    (7, 3, (21, 0, 0, 0, 2, 2, 1, 1)),
    (-7, 3, (0xFFFFFFEB, MASK, MASK, 2, 0xFFFFFFFE, 0x55555553, MASK, 0)),
    (7, -3, (0xFFFFFFEB, MASK, 6, 6, 0xFFFFFFFE, 0, 1, 7)),
    (-7, -3, (21, 0, 0xFFFFFFF9, 0xFFFFFFF6, 2, 0, MASK, 0xFFFFFFF9)),
    (-0x80000000, -1, (0x80000000, 0, 0x80000000, 0x7FFFFFFF, 0x80000000, 0, 0, 0x80000000)),
    (-0x80000000, 2, (0, MASK, MASK, 1, 0xC0000000, 0x40000000, 0, 0)),
    (-1, -1, (1, 0, MASK, 0xFFFFFFFE, 1, 1, 0, 0)),
    (0x7FFFFFFF, 2, (0xFFFFFFFE, 0, 0, 0, 0x3FFFFFFF, 0x3FFFFFFF, 1, 1)),
    (0, 0, (0, 0, 0, 0, MASK, MASK, 0, 0)),
    (-1, 0, (0, 0, 0, 0, MASK, MASK, MASK, MASK)),
    (-0x80000000, 0, (0, 0, 0, 0, MASK, MASK, 0x80000000, 0x80000000)),
]


def make_hart(funct3, left, right, rd=3, rs1=1, rs2=2):
    hart = Hart(0, InstructionMemory(32), Bus(DataMemory(32)))
    word = (1 << 25) | (rs2 << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | 0x33
    hart.imem.write(0, word, 4)
    hart.write_reg(rs1, left)
    hart.write_reg(rs2, right)
    return hart, word


@pytest.mark.parametrize("funct3,op", list(enumerate(OPS)))
@pytest.mark.parametrize("left,right,expected", VECTORS)
def test_m_arithmetic_vectors(funct3, op, left, right, expected):
    hart, word = make_hart(funct3, left, right)
    assert decode(word).op == op
    assert disassemble(decode(word)) == f"{op.lower()} gp, ra, sp"
    before = hart.regs.copy()
    result = hart.execute(hart.decode(hart.fetch()))
    assert hart.regs == before and hart.pc == 0
    assert hart.memory_access(result) is result
    hart.write_back(result)
    assert hart.read_reg(3) == expected[funct3] and hart.pc == 4
    assert hart.regs[:3] + hart.regs[4:] == before[:3] + before[4:]
    assert not hart.bus.pending and not hart.dmem.pending


@pytest.mark.parametrize("funct3,op", list(enumerate(OPS)))
@pytest.mark.parametrize("rd", [0, 1, 2])
def test_m_destination_can_alias_sources_or_zero(funct3, op, rd):
    hart, _ = make_hart(funct3, 7, 3, rd=rd)
    hart.step()
    assert hart.read_reg(rd) == (VECTORS[0][2][funct3] if rd else 0)


@pytest.mark.parametrize("funct3,op", list(enumerate(OPS)))
@pytest.mark.parametrize("duration", [1, 3, 7])
def test_m_uses_its_own_cycles_and_commits_once(funct3, op, duration):
    hart, _ = make_hart(funct3, 7, 3)
    hart.instruction_cycles[op] = duration
    for cycle in range(1, duration):
        assert hart.tick(cycle) is None
        assert hart.read_reg(3) == 0 and hart.pc == 0
    assert hart.tick(duration).op == op
    assert hart.read_reg(3) == VECTORS[0][2][funct3] and hart.pc == 4
    assert hart.pending_result is None and not hart.bus.pending
    assert STUB_INSTRUCTION_CYCLES[op] == 1


@pytest.mark.parametrize("funct3,op", list(enumerate(OPS)))
def test_m_same_source_and_zero_source(funct3, op):
    hart, _ = make_hart(funct3, 9, 9, rs2=1)
    hart.step()
    assert hart.read_reg(3) == (81, 0, 0, 0, 1, 1, 0, 0)[funct3]
    hart, _ = make_hart(funct3, 0, 9, rs1=0)
    hart.step()
    assert hart.read_reg(3) == 0
