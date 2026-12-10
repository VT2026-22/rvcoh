"""Hand-encoded RV32I programs for the stress and fault-injection checks (VAL-6, VAL-7).

C programs are bad at making heavy contention on purpose, so these tests
write the instructions directly. The encoders and the random program
generator come from #40 (張毓倫), split out of one long test file.

Every Hart gets its own program in IMEM and starts with x1 = DMEM_BASE.
"""

import random

from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage, ELFSegment
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System

LOAD_FUNCT3 = {"lb": 0, "lh": 1, "lw": 2}
STORE_FUNCT3 = {"sb": 0, "sh": 1, "sw": 2}
WIDTH_BYTES = {"b": 1, "h": 2, "w": 4}
SLOT_BYTES = 16  # the "hot lines" are 16-byte slots; larger L1 lines hold several


def _mask(value: int, bits: int) -> int:
    return value & ((1 << bits) - 1)


def addi(rd: int, rs1: int, imm: int) -> int:
    return (_mask(imm, 12) << 20) | (rs1 << 15) | (rd << 7) | 0x13


def load(kind: str, rd: int, rs1: int, imm: int) -> int:
    """lb / lh / lw rd, imm(rs1)."""
    return (_mask(imm, 12) << 20) | (rs1 << 15) | (LOAD_FUNCT3[kind] << 12) | (rd << 7) | 0x03


def store(kind: str, rs2: int, rs1: int, imm: int) -> int:
    """sb / sh / sw rs2, imm(rs1)."""
    imm = _mask(imm, 12)
    funct3 = STORE_FUNCT3[kind]
    return (
        ((imm >> 5) << 25) | (rs2 << 20) | (rs1 << 15) | (funct3 << 12) | ((imm & 0x1F) << 7) | 0x23
    )


def exit_program() -> list[int]:
    """a7 = 93 (exit), a0 = 0, ecall."""
    return [addi(17, 0, 93), addi(10, 0, 0), 0x00000073]


def random_program(rng: random.Random, hart_id: int, n_ops: int, hot_slots: int) -> list[int]:
    """Random loads and stores of every width to a few shared 16-byte slots.

    Stores write values that keep changing, so a stale read always shows.
    """
    program = [
        addi(reg, 0, ((hart_id + 1) * 37 + i * 19) & 0x3FF) for i, reg in enumerate((2, 3, 4, 5))
    ]
    for step in range(n_ops):
        kind = rng.choice(("lw", "sw", "sw", "lh", "sh", "lb", "sb"))
        size = WIDTH_BYTES[kind[1]]
        offset = rng.randrange(hot_slots) * SLOT_BYTES + rng.randrange(SLOT_BYTES // size) * size
        if kind.startswith("l"):
            program.append(load(kind, 6, 1, offset))
        else:
            value_reg = rng.choice((2, 3, 4, 5))
            program.append(addi(value_reg, value_reg, step % 13 + 1))
            program.append(store(kind, value_reg, 1, offset))
    return program + exit_program()


def build_system(programs: list[list[int]], mapping: dict) -> System:
    """A System running one hand-encoded program per Hart.

    `mapping` is a config mapping; imem.size and system.num_cores are filled in.
    """
    offsets, words = [], []
    for program in programs:
        offsets.append(len(words) * 4)
        words.extend(program)
    code = b"".join(word.to_bytes(4, "little") for word in words)
    imem_size = 1 << max(10, (len(code) + 64).bit_length())
    mapping = {**mapping, "imem": {"size": f"2^{imem_size.bit_length() - 1}"}}
    mapping["system"] = {**mapping.get("system", {}), "num_cores": len(programs)}
    image = ELFImage(0, (ELFSegment(0, len(code), 5, code),), {})
    system = System(Config.from_mapping(mapping), image)
    for hart_id, hart in enumerate(system.harts):
        hart.pc = offsets[hart_id]
        hart.write_reg(1, DMEM_BASE)
    return system
