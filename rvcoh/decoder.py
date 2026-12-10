"""Decode and disassemble supported RV32IM instructions without execution."""

from dataclasses import dataclass

REGISTER_NAMES = (  # ABI names of x0-x31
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
)


@dataclass(frozen=True)
class Instruction:
    """Decoded operands; unused registers and immediates are None."""

    word: int  # raw 32-bit instruction
    op: str  # upper-case mnemonic
    rd: int | None = None  # destination register number
    rs1: int | None = None  # first source register number
    rs2: int | None = None  # second source register number
    imm: int | None = None  # signed immediate; shamt for shift instructions
    pred: int | None = None  # FENCE predecessor set (I/O, memory)
    succ: int | None = None  # FENCE successor set (I/O, memory)
    fm: int | None = None  # FENCE mode; treated as a normal fence


def _sign_extend(value: int, bits: int) -> int:
    """Interpret a bit field as a signed integer."""
    sign = 1 << (bits - 1)
    return (value ^ sign) - sign


def _unsupported(word: int) -> ValueError:
    """Describe a word outside the currently supported encodings."""
    return ValueError(f"unsupported or invalid instruction: 0x{word:08x}")


def _rd(word: int) -> int:
    """Extract the destination register index."""
    return (word >> 7) & 0x1F


def _rs1(word: int) -> int:
    """Extract the first source register index."""
    return (word >> 15) & 0x1F


def _rs2(word: int) -> int:
    """Extract the second source register index."""
    return (word >> 20) & 0x1F


def _funct3(word: int) -> int:
    """Extract the three-bit operation selector."""
    return (word >> 12) & 7


def _funct7(word: int) -> int:
    """Extract the seven-bit operation selector."""
    return word >> 25


def decode(word: int) -> Instruction:
    """Decode an unsigned 32-bit instruction word, or raise ValueError."""
    if not 0 <= word <= 0xFFFF_FFFF:
        raise ValueError("instruction word must be an unsigned 32-bit integer")

    opcode = word & 0x7F
    match opcode:
        case 0x37:  # LUI: load upper immediate
            return _decode_u(word)
        case 0x17:  # AUIPC: PC plus upper immediate
            return _decode_u(word)
        case 0x6F:  # JAL: PC-relative jump
            return _decode_jump(word)
        case 0x67:  # JALR: jump through a register
            return _decode_i(word)
        case 0x03:  # Load: read memory
            return _decode_i(word)
        case 0x13:  # OP-IMM: arithmetic and logic with an immediate
            return _decode_i(word)
        case 0x23:  # Store: write memory
            return _decode_store(word)
        case 0x63:  # Branch: conditional jump
            return _decode_branch(word)
        case 0x73:  # SYSTEM: exact encodings checked below
            return _decode_system(word)
        case 0x0F:  # MISC-MEM：FENCE memory ordering
            return _decode_fence(word)
        case 0x33:  # OP: register arithmetic and logic
            return _decode_r(word)
        case _:  # unsupported opcode
            raise _unsupported(word)


def disassemble(instruction: Instruction) -> str:
    """Format a decoded instruction; branch and JAL targets are PC-relative."""
    operands = _format_operands(instruction)
    return f"{instruction.op.lower()} {operands}".rstrip()


def _format_operands(instruction: Instruction) -> str:
    """Format memory and control-flow operands without inspecting CPU state."""
    rd, rs1, rs2, imm = instruction.rd, instruction.rs1, instruction.rs2, instruction.imm
    match instruction.op:
        case "ECALL" | "EBREAK":
            return ""
        case "FENCE":
            pred, succ = _fence_mask(instruction.pred), _fence_mask(instruction.succ)
            mode = f" # fm=0x{instruction.fm:x}" if instruction.fm else ""
            return f"{pred}, {succ}{mode}"
        case "LUI" | "AUIPC":
            return f"{REGISTER_NAMES[rd]}, 0x{(imm >> 12) & 0xFFFFF:x}"
        case "JAL":
            return f"{REGISTER_NAMES[rd]}, .{imm:+d}"
        case "JALR" | "LB" | "LH" | "LW" | "LBU" | "LHU":
            return f"{REGISTER_NAMES[rd]}, {imm}({REGISTER_NAMES[rs1]})"
        case "SB" | "SH" | "SW":
            return f"{REGISTER_NAMES[rs2]}, {imm}({REGISTER_NAMES[rs1]})"
        case "BEQ" | "BNE" | "BLT" | "BGE" | "BLTU" | "BGEU":
            return f"{REGISTER_NAMES[rs1]}, {REGISTER_NAMES[rs2]}, .{imm:+d}"
        case _:
            return _format_alu_operands(instruction)


def _format_alu_operands(instruction: Instruction) -> str:
    """Keep register arithmetic separate from immediate arithmetic."""
    match instruction.op:
        case "ADD" | "SUB" | "SLL" | "SLT" | "SLTU" | "XOR" | "SRL" | "SRA" | "OR" | "AND":
            right = REGISTER_NAMES[instruction.rs2]
        case "MUL" | "MULH" | "MULHSU" | "MULHU" | "DIV" | "DIVU" | "REM" | "REMU":
            right = REGISTER_NAMES[instruction.rs2]
        case "ADDI" | "SLTI" | "SLTIU" | "XORI" | "ORI" | "ANDI" | "SLLI" | "SRLI" | "SRAI":
            right = str(instruction.imm)
        case _:
            raise _unsupported(instruction.word)
    return f"{REGISTER_NAMES[instruction.rd]}, {REGISTER_NAMES[instruction.rs1]}, {right}"


def _decode_system(word: int) -> Instruction:
    """Decode supported SYSTEM instructions, rejecting all other encodings."""
    match word:
        case 0x00000073:  # ECALL: decode only; the Hart handles the syscall
            return Instruction(word, "ECALL")
        case 0x00100073:  # EBREAK: breakpoint; the Hart decides what to do
            return Instruction(word, "EBREAK")
        case _:  # unsupported or invalid SYSTEM encoding
            raise _unsupported(word)


def _decode_u(word: int) -> Instruction:
    """Decode LUI and AUIPC with the shifted upper immediate."""
    op = "LUI" if word & 0x7F == 0x37 else "AUIPC"
    return Instruction(word, op, rd=_rd(word), imm=_sign_extend(word & 0xFFFF_F000, 32))


def _decode_r(word: int) -> Instruction:
    """Decode register arithmetic and its three register operands."""
    return Instruction(word, _register_op(word), rd=_rd(word), rs1=_rs1(word), rs2=_rs2(word))


def _decode_i(word: int) -> Instruction:
    """Decode loads, immediate arithmetic and JALR."""
    opcode = word & 0x7F
    funct3 = _funct3(word)
    imm = _sign_extend(word >> 20, 12)
    if opcode == 0x03:
        op = _load_op(word)
    elif opcode == 0x13:
        op = _immediate_op(word)
        if funct3 in (1, 5):
            imm = (word >> 20) & 0x1F  # RV32 shifts use a 5-bit shamt
    else:
        if funct3 != 0:
            raise _unsupported(word)
        op = "JALR"
    return Instruction(word, op, rd=_rd(word), rs1=_rs1(word), imm=imm)


def _load_op(word: int) -> str:
    """Check the load width and signedness encoding."""
    match _funct3(word):
        case 0:
            return "LB"
        case 1:
            return "LH"
        case 2:
            return "LW"
        case 4:
            return "LBU"
        case 5:
            return "LHU"
        case _:
            raise _unsupported(word)


def _immediate_op(word: int) -> str:
    """Check immediate operations, including the upper bits of RV32 shifts."""
    match _funct3(word), _funct7(word):
        case 0, _:
            return "ADDI"
        case 2, _:
            return "SLTI"
        case 3, _:
            return "SLTIU"
        case 4, _:
            return "XORI"
        case 6, _:
            return "ORI"
        case 7, _:
            return "ANDI"
        case 1, 0:
            return "SLLI"
        case 5, 0:
            return "SRLI"
        case 5, 0x20:
            return "SRAI"
        case _:
            raise _unsupported(word)


def _register_op(word: int) -> str:
    """Check both funct3 and funct7 for register arithmetic."""
    if _funct7(word) == 1:
        return _multiply_op(word)
    match _funct3(word), _funct7(word):
        case 0, 0:
            return "ADD"
        case 0, 0x20:
            return "SUB"
        case 1, 0:
            return "SLL"
        case 2, 0:
            return "SLT"
        case 3, 0:
            return "SLTU"
        case 4, 0:
            return "XOR"
        case 5, 0:
            return "SRL"
        case 5, 0x20:
            return "SRA"
        case 6, 0:
            return "OR"
        case 7, 0:
            return "AND"
        case _:
            raise _unsupported(word)


def _multiply_op(word: int) -> str:
    """Decode the M extension's funct3 after validating funct7."""
    match _funct3(word):
        case 0:
            return "MUL"
        case 1:
            return "MULH"
        case 2:
            return "MULHSU"
        case 3:
            return "MULHU"
        case 4:
            return "DIV"
        case 5:
            return "DIVU"
        case 6:
            return "REM"
        case 7:
            return "REMU"


def _decode_fence(word: int) -> Instruction:
    """Ignore reserved rd/rs1 fields as required by the base ISA."""
    if _funct3(word) != 0:
        raise _unsupported(word)
    return Instruction(word, "FENCE", pred=(word >> 24) & 15, succ=(word >> 20) & 15, fm=word >> 28)


def _fence_mask(mask: int) -> str:
    """Render an ordering set in standard I/O/read/write order."""
    return (
        "".join(name for bit, name in ((8, "i"), (4, "o"), (2, "r"), (1, "w")) if mask & bit) or "0"
    )


def _decode_store(word: int) -> Instruction:
    """Decode the split S-type immediate and store operands."""
    match _funct3(word):
        case 0:
            op = "SB"
        case 1:
            op = "SH"
        case 2:
            op = "SW"
        case _:
            raise _unsupported(word)
    imm = ((word >> 25) << 5) | ((word >> 7) & 0x1F)
    return Instruction(
        word,
        op,
        rs1=_rs1(word),
        rs2=_rs2(word),
        imm=_sign_extend(imm, 12),
    )


def _decode_branch(word: int) -> Instruction:
    """Decode the B-type immediate as a signed byte offset, not a target PC."""
    match _funct3(word):
        case 0:
            op = "BEQ"
        case 1:
            op = "BNE"
        case 4:
            op = "BLT"
        case 5:
            op = "BGE"
        case 6:
            op = "BLTU"
        case 7:
            op = "BGEU"
        case _:
            raise _unsupported(word)
    imm = (
        ((word >> 31) << 12)
        | (((word >> 7) & 1) << 11)
        | (((word >> 25) & 0x3F) << 5)
        | (((word >> 8) & 0xF) << 1)
    )
    return Instruction(
        word,
        op,
        rs1=_rs1(word),
        rs2=_rs2(word),
        imm=_sign_extend(imm, 13),
    )


def _decode_jump(word: int) -> Instruction:
    """Decode the J-type immediate as a signed byte offset."""
    imm = (
        ((word >> 31) << 20)
        | (((word >> 12) & 0xFF) << 12)
        | (((word >> 20) & 1) << 11)
        | (((word >> 21) & 0x3FF) << 1)
    )
    return Instruction(word, "JAL", rd=_rd(word), imm=_sign_extend(imm, 21))
