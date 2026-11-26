"""Decode RV32I arithmetic, memory and control-flow instructions without execution."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Instruction:
    """Decoded operands; unused registers and immediates are None."""

    word: int  # 原始 32-bit instruction
    op: str  # 指令名稱，使用大寫 mnemonic
    rd: int | None = None  # 目的 register 編號
    rs1: int | None = None  # 第一個來源 register 編號
    rs2: int | None = None  # 第二個來源 register 編號
    imm: int | None = None  # signed immediate；shift 指令則為 shamt


def _sign_extend(value: int, bits: int) -> int:
    """Interpret a bit field as a signed integer."""
    sign = 1 << (bits - 1)
    return (value ^ sign) - sign


def _unsupported(word: int) -> ValueError:
    """Describe a word outside the currently supported encodings."""
    return ValueError(f"unsupported or invalid instruction: 0x{word:08x}")


def decode(word: int) -> Instruction:
    """Decode an unsigned 32-bit instruction word, or raise ValueError."""
    if not 0 <= word <= 0xFFFF_FFFF:
        raise ValueError("instruction word must be an unsigned 32-bit integer")

    opcode = word & 0x7F
    match opcode:
        case 0x37 | 0x17:
            op = "LUI" if opcode == 0x37 else "AUIPC"
            return Instruction(
                word, op, rd=(word >> 7) & 0x1F, imm=_sign_extend(word & 0xFFFF_F000, 32)
            )
        case 0x6F:
            return _decode_jump(word)
        case 0x67 | 0x03 | 0x13:
            return _decode_i(word)
        case 0x23:
            return _decode_store(word)
        case 0x63:
            return _decode_branch(word)
        case 0x33:
            return Instruction(
                word,
                _register_op(word),
                rd=(word >> 7) & 0x1F,
                rs1=(word >> 15) & 0x1F,
                rs2=(word >> 20) & 0x1F,
            )
        case _:
            raise _unsupported(word)


def _decode_i(word: int) -> Instruction:
    """Decode loads, immediate arithmetic and JALR."""
    opcode = word & 0x7F
    funct3 = (word >> 12) & 7
    imm = _sign_extend(word >> 20, 12)
    if opcode == 0x03:
        op = _load_op(word)
    elif opcode == 0x13:
        op = _immediate_op(word)
        if funct3 in (1, 5):
            imm = (word >> 20) & 0x1F  # RV32 shift 只使用 5-bit shamt
    else:
        if funct3 != 0:
            raise _unsupported(word)
        op = "JALR"
    return Instruction(word, op, rd=(word >> 7) & 0x1F, rs1=(word >> 15) & 0x1F, imm=imm)


def _load_op(word: int) -> str:
    """Check the load width and signedness encoding."""
    match (word >> 12) & 7:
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
    match (word >> 12) & 7, word >> 25:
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
    match (word >> 12) & 7, word >> 25:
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


def _decode_store(word: int) -> Instruction:
    """Decode the split S-type immediate and store operands."""
    match (word >> 12) & 7:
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
        rs1=(word >> 15) & 0x1F,
        rs2=(word >> 20) & 0x1F,
        imm=_sign_extend(imm, 12),
    )


def _decode_branch(word: int) -> Instruction:
    """Decode the B-type immediate as a signed byte offset, not a target PC."""
    match (word >> 12) & 7:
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
        rs1=(word >> 15) & 0x1F,
        rs2=(word >> 20) & 0x1F,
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
    return Instruction(word, "JAL", rd=(word >> 7) & 0x1F, imm=_sign_extend(imm, 21))
