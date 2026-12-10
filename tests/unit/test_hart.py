"""Verify register state and RV32I arithmetic/control flow through Hart stages."""

import pytest

from rvcoh.bus import Bus
from rvcoh.config import CacheConfig
from rvcoh.decoder import Instruction
from rvcoh.hart import Hart
from rvcoh.memory import DataMemory, InstructionMemory
from rvcoh.miss_classifier import MissClassifier
from rvcoh.stats import Stats


@pytest.fixture
def hart():
    core = Hart(2, InstructionMemory(256), Bus(DataMemory(256)))
    core.reset(64, core.dmem.end_address - 64, 4)
    return core


def _step(hart, word):
    hart.imem.write(hart.pc, word, 4)
    return hart.step()


def _i(funct3, imm, rd=3, rs1=1, opcode=0x13):
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | opcode


def _branch(funct3, offset):
    bits = offset & 0x1FFF
    return (
        ((bits >> 12) << 31)
        | (((bits >> 5) & 63) << 25)
        | (2 << 20)
        | (1 << 15)
        | (funct3 << 12)
        | (((bits >> 1) & 15) << 8)
        | (((bits >> 11) & 1) << 7)
        | 0x63
    )


def test_reset_initializes_registers_and_preserves_memory(hart):
    hart.write_reg(31, 99)
    hart.state, hart.exit_code = "EXITED", 1
    hart.imem.write(0, 0x13, 4)
    hart.dmem.write(hart.dmem.base_address, 42, 4)
    hart.reset(16, 0x80000080, 8)
    expected = [0] * 32
    expected[2], expected[10], expected[11] = 0x80000080, 2, 8
    assert hart.regs == expected
    assert hart.pc == 16
    assert hart.state == "IDLE" and not hart.exited and hart.exit_code is None
    assert hart.imem.read(0, 4) == 0x13
    assert hart.dmem.read(hart.dmem.base_address, 4) == 42


@pytest.mark.parametrize(("value", "expected"), [(-1, 0xFFFFFFFF), (1 << 32, 0), (0x100000005, 5)])
def test_register_writes_are_32_bit_and_x0_is_constant(hart, value, expected):
    hart.write_reg(0, value)
    hart.write_reg(31, value)
    assert hart.read_reg(0) == hart.regs[0] == 0
    assert hart.read_reg(31) == expected


def test_harts_have_independent_registers_and_pc(hart):
    other = Hart(3, hart.imem, hart.bus)
    other.reset(0, 0x80000040, 4)
    hart.write_reg(1, 7)
    assert other.read_reg(1) == 0
    assert hart.read_reg(10) == 2 and other.read_reg(10) == 3
    assert hart.pc == 64 and other.pc == 0


def test_instruction_stages_are_separate(hart):
    hart.imem.write(hart.pc, 0x00500193, 4)
    before = hart.regs.copy()
    word = hart.fetch()
    instruction = hart.decode(word)
    assert instruction == Instruction(word, "ADDI", rd=3, rs1=0, imm=5)
    assert hart.regs == before and hart.pc == 64
    result = hart.execute(instruction)
    assert result.value == 5 and result.next_pc == 68
    assert hart.regs == before and hart.pc == 64
    assert hart.memory_access(result) is result
    assert hart.regs == before and hart.pc == 64
    hart.write_back(result)
    assert hart.read_reg(3) == 5 and hart.pc == 68


@pytest.mark.parametrize(
    ("funct3", "funct7", "left", "right", "expected"),
    [
        (0, 0, 7, 5, 12),
        (0, 0, 0xFFFFFFFF, 1, 0),
        (0, 0, 0x7FFFFFFF, 1, 0x80000000),
        (0, 32, 7, 5, 2),
        (0, 32, 0, 1, 0xFFFFFFFF),
        (1, 0, 1, 31, 0x80000000),
        (1, 0, 1, 33, 2),
        (1, 0, 0x80000000, 1, 0),
        (2, 0, 0xFFFFFFFF, 0, 1),
        (2, 0, 0x7FFFFFFF, 0x80000000, 0),
        (3, 0, 0xFFFFFFFF, 0, 0),
        (3, 0, 0, 0xFFFFFFFF, 1),
        (4, 0, 0xAA, 0xFF, 0x55),
        (5, 0, 0x80000000, 1, 0x40000000),
        (5, 0, 0x80000000, 32, 0x80000000),
        (5, 32, 0x80000000, 1, 0xC0000000),
        (5, 32, 0x80000000, 63, 0xFFFFFFFF),
        (6, 0, 0xAA, 0x55, 0xFF),
        (7, 0, 0xAA, 0x0F, 0x0A),
    ],
)
def test_register_alu(hart, funct3, funct7, left, right, expected):
    hart.write_reg(1, left)
    hart.write_reg(2, right)
    word = (funct7 << 25) | (2 << 20) | (1 << 15) | (funct3 << 12) | (3 << 7) | 0x33
    _step(hart, word)
    assert hart.read_reg(3) == expected and hart.pc == 68


@pytest.mark.parametrize(
    ("funct3", "imm", "left", "expected"),
    [
        (0, -1, 0, 0xFFFFFFFF),
        (0, 1, 0xFFFFFFFF, 0),
        (0, -2048, 2048, 0),
        (2, -1, 0x80000000, 1),
        (2, -1, 0, 0),
        (3, -1, 0, 1),
        (3, -1, 0xFFFFFFFF, 0),
        (4, -1, 0x12345678, 0xEDCBA987),
        (6, -2048, 0, 0xFFFFF800),
        (7, 255, 0x12345678, 0x78),
        (1, 31, 1, 0x80000000),
        (5, 31, 0x80000000, 1),
        (5, (32 << 5) | 31, 0x80000000, 0xFFFFFFFF),
        (1, 0, 17, 17),
    ],
)
def test_immediate_alu(hart, funct3, imm, left, expected):
    hart.write_reg(1, left)
    _step(hart, _i(funct3, imm))
    assert hart.read_reg(3) == expected and hart.pc == 68


def test_alu_can_write_its_source_or_x0(hart):
    hart.write_reg(1, 7)
    _step(hart, _i(0, 5, rd=1))
    assert hart.read_reg(1) == 12
    _step(hart, _i(0, 5, rd=0))
    assert hart.read_reg(0) == hart.regs[0] == 0 and hart.pc == 72


@pytest.mark.parametrize(("word", "expected"), [(0x800001B7, 0x80000000), (0xFFFFF197, 0xFFFFF040)])
def test_lui_and_auipc(hart, word, expected):
    _step(hart, word)
    assert hart.read_reg(3) == expected and hart.pc == 68


@pytest.mark.parametrize(
    ("funct3", "left", "right", "taken"),
    [
        (0, 5, 5, True),
        (0, 5, 6, False),
        (1, 5, 6, True),
        (1, 5, 5, False),
        (4, 0xFFFFFFFF, 0, True),
        (4, 0, 0xFFFFFFFF, False),
        (5, 0, 0xFFFFFFFF, True),
        (5, 0xFFFFFFFF, 0, False),
        (5, 5, 5, True),
        (6, 0, 0xFFFFFFFF, True),
        (6, 0xFFFFFFFF, 0, False),
        (7, 0xFFFFFFFF, 0, True),
        (7, 0, 0xFFFFFFFF, False),
        (7, 5, 5, True),
    ],
)
@pytest.mark.parametrize("offset", [-16, 16])
def test_branches(hart, funct3, left, right, taken, offset):
    hart.write_reg(1, left)
    hart.write_reg(2, right)
    before = hart.regs.copy()
    _step(hart, _branch(funct3, offset))
    assert hart.pc == (64 + offset if taken else 68)
    assert hart.regs == before


def test_jal_writes_link_and_uses_old_pc(hart):
    _step(hart, 0x008001EF)
    assert hart.read_reg(3) == 68 and hart.pc == 72
    _step(hart, 0xFFDFF06F)
    assert hart.read_reg(0) == 0 and hart.pc == 68


def test_jalr_uses_old_source_and_clears_bit_zero(hart):
    hart.write_reg(1, 83)
    _step(hart, _i(0, -2, rd=1, rs1=1, opcode=0x67))
    assert hart.read_reg(1) == 68 and hart.pc == 80


@pytest.mark.parametrize("word", [0x002000EF, 0x002080E7, _branch(0, 2)])
def test_misaligned_taken_target_does_not_write_link_or_pc(hart, word):
    hart.write_reg(1, 8)
    hart.write_reg(2, 8)
    before = hart.regs.copy()
    with pytest.raises(ValueError, match=r"Hart 2, PC=0x00000040: misaligned address"):
        _step(hart, word)
    assert hart.regs == before and hart.pc == 64


def test_untaken_branch_does_not_check_target_alignment(hart):
    hart.write_reg(1, 1)
    hart.write_reg(2, 2)
    _step(hart, _branch(0, 2))
    assert hart.pc == 68


@pytest.mark.parametrize("word", [0, 0xF3, 0x00200073, 0x04000033, 0x1000202F])
def test_decode_error_keeps_state_and_reports_context(hart, word):
    before = hart.regs.copy()
    with pytest.raises(ValueError, match=f"Hart 2, PC=0x00000040:.*0x{word:08x}"):
        _step(hart, word)
    assert hart.regs == before and hart.pc == 64


def test_execute_rejects_an_unsupported_operation(hart):
    with pytest.raises(ValueError, match="unsupported operation: LR.W"):
        hart.execute(Instruction(0x1000202F, "LR.W"))
    assert hart.pc == 64


def test_exited_hart_does_not_fetch(hart):
    hart.state = "EXITED"
    before = hart.regs.copy()
    assert hart.step() is None and hart.tick(1) is None
    assert hart.regs == before and hart.pc == 64


@pytest.mark.parametrize("state", ["EXECUTE", "WAIT_BUS"])
def test_functional_step_refuses_a_timed_instruction_in_flight(hart, state):
    hart.state = state
    with pytest.raises(ValueError, match="functional step during a timed instruction"):
        hart.step()
    assert hart.pc == 64


def test_pc_and_link_wrap_to_32_bits(hart):
    hart.pc = 0xFFFFFFFC
    result = hart.memory_access(hart.execute(hart.decode(0x13)))
    assert hart.pc == 0xFFFFFFFC
    hart.write_back(result)
    assert hart.pc == 0
    hart.pc = 0xFFFFFFFC
    result = hart.memory_access(hart.execute(hart.decode(0x008000EF)))
    assert hart.pc == 0xFFFFFFFC
    hart.write_back(result)
    assert hart.pc == 4 and hart.read_reg(1) == 0


@pytest.mark.parametrize("given", ["stats", "classifier"])
def test_stats_and_classifier_must_be_given_together(given):
    """Every miss is counted together with its kind, so one without the other is an error."""
    classifier = MissClassifier(CacheConfig(size=64, line_size=16, assoc=1))
    observers = {"stats": {"stats": Stats(1)}, "classifier": {"classifier": classifier}}
    with pytest.raises(ValueError, match="stats and classifier must be given together"):
        Hart(0, InstructionMemory(16), Bus(DataMemory(64)), **observers[given])
