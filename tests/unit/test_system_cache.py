"""Check Harts with L1 caches inside System: cycle counts of §3.1-§3.3 and PF-8.

Programs are a few hand-encoded instructions (each takes 1 base cycle). x1
holds DMEM_BASE. Expected cycle counts are worked out by hand in each test.
"""

import pytest

from rvcoh.bus import Bus
from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage, ELFSegment
from rvcoh.memory import DMEM_BASE
from rvcoh.snoop_bus import SnoopBus
from rvcoh.system import System, make_protocol

LW_X5 = 0x0000A283  # lw   x5, 0(x1)
LW_X6 = 0x0040A303  # lw   x6, 4(x1)
SW_X5 = 0x0050A023  # sw   x5, 0(x1)
SB_X5 = 0x00508023  # sb   x5, 0(x1)
LI_X5_7 = 0x00700293  # addi x5, zero, 7
NOP = 0x00000013
SPIN = 0x0000006F  # jal zero, 0: loop here forever
EXIT = [0x00000513, 0x05D00893, 0x00000073]  # a0 = 0; a7 = 93; ecall


def make_system(words, latency=20, cores=1, use_cache=True, data=b""):
    config = Config.from_mapping(
        {
            "system": {"num_cores": cores},
            "imem": {"size": "2^7"},
            "dmem": {"size": "1KiB", "stack_size": "2^4", "latency": latency},
        }
    )
    code = b"".join(word.to_bytes(4, "little") for word in words)
    segments = (ELFSegment(0, len(code), 5, code), ELFSegment(DMEM_BASE, len(data), 6, data))
    image = ELFImage(0, segments, {})
    system = System(config, image, use_cache=use_cache)
    for hart in system.harts:
        hart.write_reg(1, DMEM_BASE)
    return system


def run_until_retired(system, hart_id, count):
    """Step until the hart has retired `count` instructions; return each retire cycle."""
    hart = system.harts[hart_id]
    retired = []
    last_pc = hart.pc
    while len(retired) < count:
        system.step()
        if hart.pc != last_pc:
            retired.append(system.cycle)
            last_pc = hart.pc
    return retired


# ---- Construction --------------------------------------------------------


def test_cached_system_gives_every_hart_its_own_l1_on_one_snooping_bus():
    system = make_system([NOP], cores=3)
    assert isinstance(system.bus, SnoopBus)
    assert [hart.l1 for hart in system.harts] == system.caches
    assert len({id(cache) for cache in system.caches}) == 3
    assert all(hart.bus is system.bus for hart in system.harts)


def test_golden_model_keeps_the_direct_bus():
    system = make_system([NOP], cores=2, use_cache=False)
    assert isinstance(system.bus, Bus) and system.caches == []
    assert all(hart.l1 is None for hart in system.harts)


def test_default_protocol_is_msi_until_mesi_exists():
    assert Config().system.protocol == "MSI"
    assert type(make_protocol("MSI")).__name__ == "MSI"


def test_mesi_is_available():
    assert type(make_protocol("MESI")).__name__ == "MESI"


def test_moesi_is_available():
    assert type(make_protocol("MOESI")).__name__ == "MOESI"


def test_unknown_protocol_is_reported():
    with pytest.raises(ValueError, match="unknown protocol"):
        make_protocol("MOSI")


def test_functional_step_is_refused_with_an_l1():
    system = make_system([LW_X5])
    with pytest.raises(ValueError, match="bypass the L1"):
        system.harts[0].step()


# ---- Timing (§3.2, §3.3) -------------------------------------------------


@pytest.mark.parametrize("latency", [1, 3, 20])
def test_miss_takes_base_plus_latency_and_the_next_hit_one_cycle(latency):
    data = (0x55).to_bytes(4, "little") + (0x66).to_bytes(4, "little")
    system = make_system([LW_X5, LW_X6, NOP], latency, data=data)
    assert run_until_retired(system, 0, 3) == [1 + latency, 2 + latency, 3 + latency]
    hart = system.harts[0]
    assert (hart.read_reg(5), hart.read_reg(6)) == (0x55, 0x66)


def test_stalled_hart_keeps_its_instruction_until_the_bus_is_done():
    system = make_system([LW_X5], latency=5)
    system.step()
    hart = system.harts[0]
    request = hart.pending_request
    assert hart.stalled and request.selected_cycle == 1 and request.ready_cycle == 6
    for _ in range(4):
        system.step()
        assert hart.pc == 0 and hart.stalled
    system.step()
    assert hart.pc == 4 and not hart.stalled and hart.pending_request is None


@pytest.mark.parametrize("latency", [3, 20])
def test_two_misses_are_served_one_after_the_other(latency):
    system = make_system([LW_X5, SPIN], latency, cores=2)
    retire_0 = run_until_retired(system, 0, 1)
    assert retire_0 == [1 + latency]
    retire_1 = run_until_retired(system, 1, 1)
    assert retire_1 == [1 + 2 * latency]  # selected when hart 0's transaction completed


def test_store_reaches_the_other_hart_through_the_bus():
    words = [LI_X5_7, SW_X5, NOP, NOP, *EXIT]
    system = make_system(words, latency=20, cores=2)
    system.harts[1].write_reg(1, DMEM_BASE + 64)  # hart 1 stays off this line
    system.run(500)
    assert system.finished and not system.failed
    assert system.dmem.read(DMEM_BASE, 4) == 0  # the value is still only in hart 0's L1
    assert system.debug_read(DMEM_BASE, 4) == 7
    assert system.caches[0].state_of(DMEM_BASE) == "M"


# ---- Errors ---------------------------------------------------------------


def test_out_of_range_access_reports_hart_and_pc():
    system = make_system([LW_X5])
    system.harts[0].write_reg(1, DMEM_BASE + 1024)
    with pytest.raises(IndexError, match="Hart 0, PC=0x00000000: memory access out of range"):
        system.step()


def test_misaligned_access_is_rejected_before_the_l1():
    system = make_system([LW_X5])
    system.harts[0].write_reg(1, DMEM_BASE + 2)
    with pytest.raises(ValueError, match="misaligned"):
        system.step()
    assert system.bus.queue == [None]


# ---- ECALL write reads through the L1 (platform.md PF-8) -------------------


def test_ecall_write_prints_bytes_still_in_a_dirty_line():
    words = [
        0x04100293,  # addi x5, zero, 'A'
        SB_X5,
        0x00100513,  # a0 = 1 (stdout)
        0x00008593,  # a1 = x1
        0x00100613,  # a2 = 1
        0x04000893,  # a7 = 64 (write)
        0x00000073,  # ecall
        *EXIT,
    ]
    system = make_system(words, cores=1)
    system.run(500)
    assert system.finished and not system.failed
    assert system.dmem.read(DMEM_BASE, 1) == 0  # 'A' never left the L1
    assert system.console.drain_lines() == [(0, b"A")]  # the open line is flushed at exit
