"""Check assembly formatting for every currently decoded instruction."""

import pytest

from rvcoh.decoder import Instruction, decode, disassemble


@pytest.mark.parametrize(
    ("funct3", "funct7", "op"),
    [
        (0, 0, "add"),
        (0, 32, "sub"),
        (1, 0, "sll"),
        (2, 0, "slt"),
        (3, 0, "sltu"),
        (4, 0, "xor"),
        (5, 0, "srl"),
        (5, 32, "sra"),
        (6, 0, "or"),
        (7, 0, "and"),
    ],
)
def test_register_operations(funct3, funct7, op):
    word = (funct7 << 25) | (10 << 20) | (17 << 15) | (funct3 << 12) | (31 << 7) | 0x33
    assert disassemble(decode(word)) == f"{op} t6, a7, a0"


@pytest.mark.parametrize(
    ("funct3", "encoded", "imm", "op"),
    [
        (0, 0xFFF, -1, "addi"),
        (2, 0xFFF, -1, "slti"),
        (3, 0xFFF, -1, "sltiu"),
        (4, 0xFFF, -1, "xori"),
        (6, 0xFFF, -1, "ori"),
        (7, 0xFFF, -1, "andi"),
        (1, 31, 31, "slli"),
        (5, 31, 31, "srli"),
        (5, 0x41F, 31, "srai"),
    ],
)
def test_immediate_operations(funct3, encoded, imm, op):
    word = (encoded << 20) | (2 << 15) | (funct3 << 12) | (10 << 7) | 0x13
    assert disassemble(decode(word)) == f"{op} a0, sp, {imm}"


@pytest.mark.parametrize(
    ("funct3", "op"), [(0, "lb"), (1, "lh"), (2, "lw"), (4, "lbu"), (5, "lhu")]
)
def test_loads(funct3, op):
    word = (0xFF0 << 20) | (2 << 15) | (funct3 << 12) | (10 << 7) | 0x03
    assert disassemble(decode(word)) == f"{op} a0, -16(sp)"


@pytest.mark.parametrize(("funct3", "op"), [(0, "sb"), (1, "sh"), (2, "sw")])
def test_stores(funct3, op):
    word = (0x7F << 25) | (10 << 20) | (2 << 15) | (funct3 << 12) | (16 << 7) | 0x23
    assert disassemble(decode(word)) == f"{op} a0, -16(sp)"


@pytest.mark.parametrize(
    ("funct3", "op"),
    [
        (0, "beq"),
        (1, "bne"),
        (4, "blt"),
        (5, "bge"),
        (6, "bltu"),
        (7, "bgeu"),
    ],
)
def test_branches_use_relative_target_not_absolute_address(funct3, op):
    word = (11 << 20) | (10 << 15) | (funct3 << 12) | (4 << 7) | 0x63
    assert disassemble(decode(word)) == f"{op} a0, a1, .+4"


@pytest.mark.parametrize(("opcode", "op"), [(0x37, "lui"), (0x17, "auipc")])
@pytest.mark.parametrize("upper", [0, 0x7FFFF, 0x80000, 0xFFFFF])
def test_upper_immediate_uses_original_20_bits(opcode, op, upper):
    word = (upper << 12) | (10 << 7) | opcode
    assert disassemble(decode(word)) == f"{op} a0, 0x{upper:x}"


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        (0x008000EF, "jal ra, .+8"),
        (0xFFDFF06F, "jal zero, .-4"),
        (0x0000006F, "jal zero, .+0"),
        (0x00008067, "jalr zero, 0(ra)"),
        (0xFFC080E7, "jalr ra, -4(ra)"),
        (0xFE009CE3, "bne ra, zero, .-8"),
        (0x00000013, "addi zero, zero, 0"),
        (0x00000073, "ecall"),
        (0x00100073, "ebreak"),
    ],
)
def test_jumps_ecall_and_no_pseudo_instructions(word, expected):
    instruction = decode(word)
    assert disassemble(instruction) == expected
    assert instruction == decode(word)


@pytest.mark.parametrize(
    "index,name",
    list(
        enumerate(
            [
                "zero",
                "ra",
                "sp",
                "gp",
                "tp",
                "t0",
                "t1",
                "t2",
                "s0",
                "s1",
                "a0",
                "a1",
                "a2",
                "a3",
                "a4",
                "a5",
                "a6",
                "a7",
                "s2",
                "s3",
                "s4",
                "s5",
                "s6",
                "s7",
                "s8",
                "s9",
                "s10",
                "s11",
                "t3",
                "t4",
                "t5",
                "t6",
            ]
        )
    ),
)
def test_all_abi_register_names(index, name):
    word = (index << 15) | (index << 7) | 0x13
    assert disassemble(decode(word)) == f"addi {name}, {name}, 0"


def test_unsupported_operation_is_not_formatted_as_valid_assembly():
    with pytest.raises(ValueError, match="0x1000202f"):
        disassemble(Instruction(0x1000202F, "LR.W"))
