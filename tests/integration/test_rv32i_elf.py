"""Run every RV32I instruction from a real ELF, with and without the L1 caches."""

from dataclasses import replace
from pathlib import Path

import pytest

from rvcoh.config import load_config
from rvcoh.decoder import decode
from rvcoh.elf_loader import PF_X, ELFLoader
from rvcoh.system import System

CASE_PATH = Path(__file__).resolve().parents[2] / "programs/isa_tests/rv32i"
RV32I_OPS = set(
    "LUI AUIPC JAL JALR BEQ BNE BLT BGE BLTU BGEU LB LH LW LBU LHU SB SH SW "
    "ADDI SLTI SLTIU XORI ORI ANDI SLLI SRLI SRAI "
    "ADD SUB SLL SLT SLTU XOR SRL SRA OR AND ECALL".split()
)


def _image():
    return ELFLoader.from_file(CASE_PATH / "main.elf").parse()


def test_elf_contains_every_rv32i_instruction():
    ops = {
        decode(int.from_bytes(segment.data[offset : offset + 4], "little")).op
        for segment in _image().segments
        if segment.flags & PF_X
        for offset in range(0, len(segment.data), 4)
    }
    assert RV32I_OPS <= ops


@pytest.mark.parametrize("latency", [1, 3, 20])
@pytest.mark.parametrize("use_cache", [True, False])
def test_every_check_passes(latency, use_cache):
    """Exit code 0 means every check passed; N means check N failed (main.c)."""
    config = load_config(CASE_PATH / "config.yaml")
    config = replace(config, dmem=replace(config.dmem, latency=latency))
    system = System(config, _image(), use_cache=use_cache)
    system.run(20000)
    assert system.finished
    assert system.harts[0].exit_code == 0
