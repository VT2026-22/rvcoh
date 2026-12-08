"""Run MESI inside System: the E state, its saved BusUpgr, and whole programs.

Hand-encoded programs keep every instruction at 1 base cycle; x1 holds
DMEM_BASE. Expected cycle counts are worked out in each test.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from rvcoh.checker import Checker
from rvcoh.config import Config, load_config
from rvcoh.elf_loader import ELFImage, ELFLoader, ELFSegment
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System

LW_X5 = 0x0000A283  # lw   x5, 0(x1)
SW_X5 = 0x0050A023  # sw   x5, 0(x1)
SPIN = 0x0000006F  # jal zero, 0: loop here forever
NOP = 0x00000013
SCENARIOS = Path(__file__).resolve().parents[2] / "programs" / "scenarios"


def make_system(protocol, words, cores=1, latency=20, upgrade=1):
    config = Config.from_mapping(
        {
            "system": {"num_cores": cores, "protocol": protocol},
            "imem": {"size": "2^7"},
            "dmem": {"size": "1KiB", "stack_size": "2^4", "latency": latency},
            "bus": {"upgrade_latency": upgrade},
        }
    )
    code = b"".join(word.to_bytes(4, "little") for word in words)
    system = System(config, ELFImage(0, (ELFSegment(0, len(code), 5, code),), {}))
    for hart in system.harts:
        hart.write_reg(1, DMEM_BASE)
    return system


def run_until_pc(system, hart_id, pc):
    while system.harts[hart_id].pc != pc:
        system.step()
    return system.cycle


@pytest.mark.parametrize("latency", [3, 20])
@pytest.mark.parametrize("upgrade", [1, 4])
def test_private_read_then_write_saves_the_busupgr(latency, upgrade):
    """S4: MESI reads into E and writes without the bus; MSI needs a BusUpgr."""
    cycles = {}
    for protocol in ("MSI", "MESI"):
        system = make_system(protocol, [LW_X5, SW_X5, SPIN], latency=latency, upgrade=upgrade)
        cache = system.caches[0]
        assert run_until_pc(system, 0, 4) == 1 + latency  # the read miss is the same
        assert cache.state_of(DMEM_BASE) == ("E" if protocol == "MESI" else "S")
        cycles[protocol] = run_until_pc(system, 0, 8)
        assert cache.state_of(DMEM_BASE) == "M"
        assert system.bus.active is None and system.bus.queue == [None]
    assert cycles["MESI"] == 2 + latency  # the store hits in its own cycle
    assert cycles["MSI"] == 2 + latency + upgrade  # BusUpgr is selected at once, then waits


def test_second_reader_turns_e_into_s_and_dmem_supplies_the_data():
    # hart 0 at 0: lw; spin. hart 1 at 8: 8 nops, then lw; spin.
    system = make_system("MESI", [LW_X5, SPIN] + [NOP] * 8 + [LW_X5, SPIN], cores=2, latency=5)
    first, second = system.caches
    system.harts[1].pc = 8
    system.dmem.write(DMEM_BASE, 42, 4)
    assert run_until_pc(system, 0, 4) == 1 + 5
    assert first.state_of(DMEM_BASE) == "E" and second.state_of(DMEM_BASE) == "I"
    assert run_until_pc(system, 1, 44) == 9 + 5  # lw starts in cycle 9; E does not supply
    assert first.state_of(DMEM_BASE) == second.state_of(DMEM_BASE) == "S"
    assert system.harts[1].read_reg(5) == 42


def test_write_to_e_line_is_seen_by_the_next_reader():
    """E -> M happens silently; the next BusRd must still get the new value from M."""
    hart_0 = [LW_X5, 0x00128293, SW_X5, SPIN]  # lw x5; addi x5, x5, 1; sw x5; spin
    hart_1 = [NOP] * 8 + [LW_X5, SPIN]  # reads after hart 0 has written
    system = make_system("MESI", hart_0 + hart_1, cores=2, latency=4)
    system.harts[1].pc = 16
    run_until_pc(system, 0, 12)
    assert system.caches[0].state_of(DMEM_BASE) == "M" and system.bus.queue == [None, None]
    run_until_pc(system, 1, 52)
    assert system.harts[1].read_reg(5) == 1
    assert [cache.state_of(DMEM_BASE) for cache in system.caches] == ["S", "S"]
    assert system.dmem.read(DMEM_BASE, 4) == 1  # M wrote back when it supplied


@pytest.mark.parametrize("latency", [1, 3, 20])
@pytest.mark.parametrize("geometry", [(64, 16, 1), (256, 16, 2), (1024, 32, 4)])
@pytest.mark.parametrize("case", ["two_harts", "hello_harts"])
def test_programs_finish_under_mesi_with_coherent_states(case, geometry, latency):
    """Whole programs give the golden model's result; states stay coherent every cycle."""
    directory = SCENARIOS / case
    config = load_config(directory / "config.yaml")
    size, line_size, assoc = geometry
    config = replace(
        config,
        system=replace(config.system, protocol="MESI"),
        dmem=replace(config.dmem, latency=latency),
        l1d=replace(config.l1d, size=size, line_size=line_size, assoc=assoc),
    )
    image = ELFLoader.from_file(directory / "main.elf").parse()
    golden = System(config, image, use_cache=False)
    golden.run(100_000)
    system = System(config, image)
    checker = Checker(system.protocol, system.caches, system.dmem)
    while not system.finished:
        system.step()
        checker.check_states(system.cycle)
    assert not system.failed and golden.finished and not golden.failed
    assert [h.exit_code for h in system.harts] == [h.exit_code for h in golden.harts]
    assert [h.regs for h in system.harts] == [h.regs for h in golden.harts]
    whole = system.bus.debug_read_bytes(None, DMEM_BASE, system.dmem.size)  # dirty L1 wins
    assert whole == golden.dmem.read_bytes(DMEM_BASE, golden.dmem.size)
