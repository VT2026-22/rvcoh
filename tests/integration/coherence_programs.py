"""RV32I instruction encoders and synthetic IMEM programs for coherence tests."""

from __future__ import annotations

import rvcoh.system as system_module
from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage, ELFSegment
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System

# ---- Minimal RV32I encoders (self-contained, no external GCC required) -------


def _mask(value: int, bits: int) -> int:
    return value & ((1 << bits) - 1)


def _enc_i(imm: int, rs1: int, funct3: int, rd: int, opcode: int) -> int:
    return (_mask(imm, 12) << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | opcode


def _enc_s(imm: int, rs2: int, rs1: int, funct3: int) -> int:
    im = _mask(imm, 12)
    return (
        ((im >> 5) << 25) | (rs2 << 20) | (rs1 << 15) | (funct3 << 12) | ((im & 0x1F) << 7) | 0x23
    )


def _enc_b(imm: int, rs2: int, rs1: int, funct3: int) -> int:
    im = _mask(imm, 13)
    b12 = (im >> 12) & 1
    b11 = (im >> 11) & 1
    b10_5 = (im >> 5) & 0x3F
    b4_1 = (im >> 1) & 0xF
    return (
        (b12 << 31)
        | (b10_5 << 25)
        | (rs2 << 20)
        | (rs1 << 15)
        | (funct3 << 12)
        | (b4_1 << 8)
        | (b11 << 7)
        | 0x63
    )


def _enc_j(imm: int, rd: int) -> int:
    im = _mask(imm, 21)
    b20 = (im >> 20) & 1
    b10_1 = (im >> 1) & 0x3FF
    b11 = (im >> 11) & 1
    b19_12 = (im >> 12) & 0xFF
    return (b20 << 31) | (b10_1 << 21) | (b11 << 20) | (b19_12 << 12) | (rd << 7) | 0x6F


def _addi(rd: int, rs1: int, imm: int) -> int:
    return _enc_i(imm, rs1, 0x0, rd, 0x13)


def _lb(rd: int, rs1: int, imm: int) -> int:
    return _enc_i(imm, rs1, 0x0, rd, 0x03)


def _lh(rd: int, rs1: int, imm: int) -> int:
    return _enc_i(imm, rs1, 0x1, rd, 0x03)


def _lw(rd: int, rs1: int, imm: int) -> int:
    return _enc_i(imm, rs1, 0x2, rd, 0x03)


def _sb(rs2: int, rs1: int, imm: int) -> int:
    return _enc_s(imm, rs2, rs1, 0x0)


def _sh(rs2: int, rs1: int, imm: int) -> int:
    return _enc_s(imm, rs2, rs1, 0x1)


def _sw(rs2: int, rs1: int, imm: int) -> int:
    return _enc_s(imm, rs2, rs1, 0x2)


def _beq(rs1: int, rs2: int, offset: int) -> int:
    return _enc_b(offset, rs2, rs1, 0x0)


def _blt(rs1: int, rs2: int, offset: int) -> int:
    return _enc_b(offset, rs2, rs1, 0x4)


def _jal(rd: int, offset: int) -> int:
    return _enc_j(offset, rd)


def _exit_seq() -> list[int]:
    return [_addi(17, 0, 93), _addi(10, 0, 0), 0x00000073]


def _pow2_str(size_bytes: int) -> str:
    return f"2^{size_bytes.bit_length() - 1}"


def _system_config(
    protocol: str,
    num_cores: int,
    imem_size: int,
    l1_size: int,
    line_size: int,
    assoc: int,
    jitter: int,
    seed: int,
    dmem_latency: int,
    c2c_latency: int,
    upgrade_latency: int,
    max_cycles: int,
) -> Config:
    """Configure the synthetic workload with the requested cache geometry."""
    return Config.from_mapping(
        {
            "system": {
                "num_cores": num_cores,
                "protocol": protocol,
                "check_invariants": True,
                "seed": seed,
                "max_cycles": max_cycles,
            },
            "imem": {"size": _pow2_str(imem_size)},
            "dmem": {"size": "4KiB", "stack_size": "2^8", "latency": dmem_latency},
            "l1d": {
                "size": _pow2_str(l1_size),
                "line_size": _pow2_str(line_size),
                "assoc": assoc,
            },
            "bus": {
                "c2c_latency": c2c_latency,
                "upgrade_latency": upgrade_latency,
                "latency_jitter": jitter,
            },
        }
    )


def _build_system(
    protocol: str,
    hart_programs: list[list[int]],
    l1_size: int,
    line_size: int,
    assoc: int,
    jitter: int,
    seed: int,
    *,
    dmem_latency: int = 6,
    c2c_latency: int = 3,
    upgrade_latency: int = 1,
    max_cycles: int = 80_000,
    custom_protocol: object | None = None,
) -> System:
    """Pack per-Hart RV32I programs into IMEM and point each Hart's x1 at DMEM_BASE."""
    offsets: list[int] = []
    words: list[int] = []
    for prog in hart_programs:
        offsets.append(len(words) * 4)
        words.extend(prog)
    code = b"".join(word.to_bytes(4, "little") for word in words)
    imem_size = 1 << max(10, (len(code) + 64).bit_length())

    config = _system_config(
        protocol,
        len(hart_programs),
        imem_size,
        l1_size,
        line_size,
        assoc,
        jitter,
        seed,
        dmem_latency,
        c2c_latency,
        upgrade_latency,
        max_cycles,
    )
    image = ELFImage(0, (ELFSegment(0, len(code), 5, code),), {})

    if custom_protocol is not None:
        orig_make_protocol = system_module.make_protocol
        system_module.make_protocol = lambda _name: custom_protocol
        try:
            system = System(config, image, use_cache=True)
        finally:
            system_module.make_protocol = orig_make_protocol
    else:
        system = System(config, image, use_cache=True)

    for hart_id, hart in enumerate(system.harts):
        hart.pc = offsets[hart_id]
        hart.write_reg(1, DMEM_BASE)
    return system
