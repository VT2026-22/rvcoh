"""Run MOESI inside System: the O state, the write-back it saves, and whole programs.

Hand-encoded programs put each Hart's code at hart_id * 128 in IMEM; x1
holds DMEM_BASE.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from rvcoh.config import Config, load_config
from rvcoh.elf_loader import ELFImage, ELFLoader, ELFSegment
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System

ADDI_X5_7 = 0x00700293  # addi x5, x0, 7
ADDI_X5_9 = 0x00900293  # addi x5, x0, 9
SW_X5 = 0x0050A023  # sw   x5, 0(x1)
LW_X6 = 0x0000A303  # lw   x6, 0(x1)
SPIN = 0x0000006F  # jal zero, 0: loop here forever
NOP = 0x00000013
CODE_SLOT = 128  # IMEM bytes per Hart (32 instructions)
SCENARIOS = Path(__file__).resolve().parents[2] / "programs" / "scenarios"


def make_system(protocol, programs, *, size="2^6", assoc=1):
    config = Config.from_mapping(
        {
            "system": {"num_cores": len(programs), "protocol": protocol},
            "imem": {"size": "2^9"},
            "dmem": {"size": "1KiB", "stack_size": "2^4", "latency": 5},
            "l1d": {"size": size, "line_size": "2^4", "assoc": assoc},
        }
    )
    segments = []
    for hart_id, words in enumerate(programs):
        code = b"".join(word.to_bytes(4, "little") for word in words)
        segments.append(ELFSegment(hart_id * CODE_SLOT, len(code), 5, code))
    system = System(config, ELFImage(0, tuple(segments), {}))
    for hart in system.harts:
        hart.pc = hart.hart_id * CODE_SLOT
        hart.write_reg(1, DMEM_BASE)
    return system


PRODUCER = [ADDI_X5_7, SW_X5, SPIN]
CONSUMER = [NOP] * 12 + [LW_X6, SPIN]  # reads after the producer's store finished


@pytest.mark.parametrize(
    ("protocol", "owner_state", "dmem_value", "snoop_writebacks"),
    [("MESI", "S", 7, 1), ("MOESI", "O", 0, 0)],
)
def test_reading_a_modified_line(protocol, owner_state, dmem_value, snoop_writebacks):
    """MESI writes M back when another core reads it; MOESI keeps it dirty in O."""
    system = make_system(protocol, [PRODUCER, CONSUMER])
    system.run(80)
    assert system.harts[1].read_reg(6) == 7  # the consumer sees the new value
    assert system.caches[0].state_of(DMEM_BASE) == owner_state
    assert system.caches[1].state_of(DMEM_BASE) == "S"
    assert system.dmem.read(DMEM_BASE, 4) == dmem_value  # MOESI: DMEM is still stale
    assert system.debug_read(DMEM_BASE, 4) == 7  # but the program's view is right
    assert system.stats.bus.c2c_transfers == 1
    assert system.stats.total("writebacks_snoop") == snoop_writebacks


def test_evicting_an_owned_line_writes_it_back():
    """O is dirty: replacing it sends a WriteBack, and DMEM catches up."""
    lw_other_line = 0x0400A383  # lw x7, 64(x1): same set in a 1-set cache
    owner = [ADDI_X5_7, SW_X5] + [NOP] * 20 + [lw_other_line, SPIN]
    system = make_system("MOESI", [owner, CONSUMER], size="2^4")
    system.run(200)
    assert system.caches[0].state_of(DMEM_BASE) == "I"  # O was evicted
    assert system.caches[1].state_of(DMEM_BASE) == "S"
    assert system.dmem.read(DMEM_BASE, 4) == 7
    assert system.stats.total("writebacks_evict") == 1
    assert system.stats.check_consistency() == []


@pytest.mark.parametrize("writer", [0, 1], ids=["owner", "sharer"])
def test_upgrade_of_an_owned_line_transfers_write_permission(writer):
    """An owner or sharer can acquire M without writing the old value to DMEM."""
    programs = [PRODUCER, CONSUMER]
    delay = 24 if writer == 0 else 10  # both writers wait until the first read finishes
    programs[writer] = programs[writer][:-1] + [NOP] * delay + [ADDI_X5_9, SW_X5, SPIN]
    system = make_system("MOESI", programs)
    system.run(100)

    assert system.harts[1].read_reg(6) == 7
    assert system.caches[writer].state_of(DMEM_BASE) == "M"
    assert system.caches[1 - writer].state_of(DMEM_BASE) == "I"
    assert system.stats.bus.tx_BusUpgr == 1
    assert system.stats.bus.c2c_transfers == 1
    assert system.stats.total("writebacks_snoop") == 0
    assert system.dmem.read(DMEM_BASE, 4) == 0
    assert system.debug_read(DMEM_BASE, 4) == 9
    assert system.stats.check_consistency() == []


@pytest.mark.parametrize("geometry", [(64, 16, 1), (256, 16, 2), (1024, 32, 4)])
@pytest.mark.parametrize("case", ["two_harts", "hello_harts", "matmul"])
def test_programs_finish_under_moesi_with_coherent_states(case, geometry):
    """Whole programs give the golden model's result; states stay coherent every cycle."""
    directory = SCENARIOS / case
    config = load_config(directory / "config.yaml")
    size, line_size, assoc = geometry
    config = replace(
        config,
        system=replace(config.system, protocol="MOESI", check_invariants=True),
        l1d=replace(config.l1d, size=size, line_size=line_size, assoc=assoc),
    )
    image = ELFLoader.from_file(directory / "main.elf").parse()
    golden = System(config, image, use_cache=False)
    system = System(config, image)
    for model in (golden, system):
        model.run(100_000)
        assert model.finished and not model.failed
    assert [h.regs for h in system.harts] == [h.regs for h in golden.harts]
    assert system.debug_read(DMEM_BASE, system.dmem.size) == golden.debug_read(
        DMEM_BASE, golden.dmem.size
    )
    assert system.stats.total("writebacks_snoop") == 0
    assert system.stats.check_consistency() == []
