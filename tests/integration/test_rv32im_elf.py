"""Run real M/FENCE instructions and the runtime decimal printer from ELF."""

from dataclasses import replace
from pathlib import Path

import pytest

from rvcoh.config import load_config
from rvcoh.decoder import decode
from rvcoh.elf_loader import PF_X, ELFLoader
from rvcoh.system import System

CASE_PATH = Path(__file__).resolve().parents[2] / "programs/isa_tests/rv32im"


@pytest.mark.parametrize("latency", [1, 3, 20])
def test_rv32im_elf_and_print_int(latency):
    config = load_config(CASE_PATH / "config.yaml")
    config = replace(config, dmem=replace(config.dmem, latency=latency))
    image = ELFLoader.from_file(CASE_PATH / "main.elf").parse()
    ops = {
        decode(int.from_bytes(segment.data[offset : offset + 4], "little")).op
        for segment in image.segments
        if segment.flags & PF_X
        for offset in range(0, len(segment.data), 4)
    }
    assert {"MUL", "MULH", "MULHSU", "MULHU", "DIV", "DIVU", "REM", "REMU", "FENCE"} <= ops
    system = System(config, image)
    system.run(20000)
    assert system.finished and not system.failed
    assert system.harts[0].exit_code == 0
    assert system.console.drain_lines() == [
        (0, b"-2147483648"),
        (0, b"2147483647"),
        (0, b"0"),
        (0, b"-123"),
    ]
