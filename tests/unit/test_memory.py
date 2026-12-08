"""Unit tests for the separate instruction and data memories."""

import pytest

from rvcoh.memory import DMEM_BASE, IMEM_BASE, DataMemory, InstructionMemory, Memory


def test_instruction_and_data_memory_share_memory_operations():
    imem = InstructionMemory(16)
    dmem = DataMemory(16)

    assert isinstance(imem, Memory)
    assert isinstance(dmem, Memory)
    assert imem.base_address == IMEM_BASE
    assert dmem.base_address == DMEM_BASE


def test_read_and_write_are_little_endian():
    memory = DataMemory(16)

    memory.write(DMEM_BASE, 0x1234_5678, 4)

    assert memory.read(DMEM_BASE, 4) == 0x1234_5678
    assert memory.read(DMEM_BASE, 1) == 0x78
    assert memory.read(DMEM_BASE + 1, 1) == 0x56


def test_read_and_write_byte_blocks():
    memory = InstructionMemory(16)
    instruction = bytes.fromhex("9300a000")

    memory.write_bytes(IMEM_BASE, instruction)

    assert memory.read_bytes(IMEM_BASE, 4) == instruction
    assert memory.read(IMEM_BASE, 4) == 0x00A0_0093


@pytest.mark.parametrize(
    ("memory", "address"),
    [
        (InstructionMemory(16), DMEM_BASE),
        (DataMemory(16), IMEM_BASE),
        (InstructionMemory(16), IMEM_BASE + 14),
    ],
)
def test_access_outside_memory_raises_index_error(memory, address):
    with pytest.raises(IndexError):
        memory.read(address, 4)


@pytest.mark.parametrize("latency", [0, -1])
def test_dmem_latency_must_be_positive(latency):
    with pytest.raises(ValueError, match="latency must be positive"):
        DataMemory(64, latency)
