"""Verify the golden model's direct bus: every access reaches DMEM at once."""

import pytest

from rvcoh.bus import Bus
from rvcoh.hart import Hart
from rvcoh.memory import DMEM_BASE, DataMemory, InstructionMemory

SW_X5 = 0x0050A023  # sw x5, 0(x1)
LW_X6 = 0x0000A303  # lw x6, 0(x1)


@pytest.mark.parametrize("size", [64, 1024])
def test_bus_reads_and_writes_dmem_immediately(size):
    memory = DataMemory(size)
    bus = Bus(memory)
    bus.write(DMEM_BASE + size - 4, 0xAABBCCDD, 4)
    assert memory.read(DMEM_BASE + size - 4, 4) == 0xAABBCCDD
    assert bus.read(DMEM_BASE + size - 4, 2) == 0xCCDD
    assert bus.debug_read_bytes(0, DMEM_BASE + size - 4, 4) == bytes.fromhex("ddccbbaa")
    with pytest.raises(IndexError):
        bus.read(DMEM_BASE + size, 4)


def test_functional_step_sends_loads_and_stores_through_the_bus(monkeypatch):
    bus = Bus(DataMemory(64))
    hart = Hart(0, InstructionMemory(16), bus)
    hart.write_reg(1, DMEM_BASE)
    hart.write_reg(5, 42)
    hart.imem.write(0, SW_X5, 4)
    hart.imem.write(4, LW_X6, 4)
    calls = []
    read, write = bus.read, bus.write
    monkeypatch.setattr(bus, "read", lambda *args: calls.append("read") or read(*args))
    monkeypatch.setattr(bus, "write", lambda *args: calls.append("write") or write(*args))
    assert hart.step().op == "SW" and hart.step().op == "LW"
    assert calls == ["write", "read"] and hart.read_reg(6) == 42


def test_fetch_does_not_use_the_bus(monkeypatch):
    bus = Bus(DataMemory(64))
    hart = Hart(0, InstructionMemory(16), bus)
    for address in (0, 4):
        hart.imem.write(address, 0x00100293, 4)  # addi x5, zero, 1
    monkeypatch.setattr(bus, "read", lambda *args: pytest.fail("fetch used the data bus"))
    assert hart.step().op == "ADDI" and hart.tick(1).op == "ADDI"


@pytest.mark.parametrize("word", [SW_X5, LW_X6])
def test_timed_load_or_store_without_an_l1_is_refused(word):
    hart = Hart(0, InstructionMemory(16), Bus(DataMemory(64)))
    hart.write_reg(1, DMEM_BASE)
    hart.imem.write(0, word, 4)
    with pytest.raises(ValueError, match="Hart 0, PC=0x00000000: a timed load/store needs an L1"):
        hart.tick(1)
    assert hart.pc == 0 and hart.dmem.read(DMEM_BASE, 4) == 0
