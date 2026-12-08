"""Load a real ELF and check memory sizing, startup and independent Hart exit."""

from pathlib import Path

import pytest

from rvcoh.config import Config
from rvcoh.elf_loader import ELFLoader
from rvcoh.system import System

ELF_PATH = Path(__file__).resolve().parents[2] / "programs/scenarios/two_harts/main.elf"
FINISH_CYCLES = {False: 124, True: 242}  # golden rounds; cached: Hart 0 alone after Hart 1 fails
EARLY_STOP = {False: 60, True: 100}  # Hart 1 has exited but Hart 0 has not


@pytest.mark.parametrize(("imem_size", "dmem_size"), [("1KiB", "2^9"), ("2KiB", "2KiB")])
@pytest.mark.parametrize("latency", [1, 3, 20])
@pytest.mark.parametrize("use_cache", [True, False])
def test_real_elf_exits_successfully(imem_size, dmem_size, latency, use_cache):
    config = Config.from_mapping(
        {
            "system": {"num_cores": 2},
            "imem": {"size": imem_size},
            "dmem": {"size": dmem_size, "stack_size": "2^7", "latency": latency},
        }
    )
    image = ELFLoader.from_file(ELF_PATH).parse()
    system = System(config, image, use_cache=use_cache)
    inputs, results = image.symbols["inputs"], image.symbols["results"]
    assert image.entry_point == image.symbols["_start"] == system.harts[0].pc
    assert [system.dmem.read(inputs + i * 4, 4) for i in range(2)] == [7, 11]
    assert system.dmem.read(results, 8) == 0
    assert system.run(4096) < 4096
    assert system.finished and not system.failed
    assert [system.debug_read(results + i * 4, 4) for i in range(2)] == [12, 16]
    assert [hart.exit_code for hart in system.harts] == [0, 0]
    assert all(hart.step() is None for hart in system.harts)


def test_harts_share_loaded_memory_but_have_separate_registers_and_stacks():
    config = Config.from_mapping({"system": {"num_cores": 2}})
    image = ELFLoader.from_file(ELF_PATH).parse()
    system = System(config, image)
    harts = system.harts
    for index, hart in enumerate(harts):
        assert hart.imem is harts[0].imem and hart.dmem is harts[0].dmem
        assert hart.pc == image.entry_point
        assert hart.read_reg(10) == index and hart.read_reg(11) == len(harts)
        assert hart.read_reg(2) == hart.dmem.end_address - index * config.dmem.stack_size
    harts[0].write_reg(5, 99)
    assert harts[1].read_reg(5) == 0


@pytest.mark.parametrize("stop_early", [True, False])
@pytest.mark.parametrize("use_cache", [True, False])
def test_runner_waits_for_all_harts_and_skips_exited_harts(stop_early, use_cache, image_with_word):
    config = Config.from_mapping({"system": {"num_cores": 2}})
    image = ELFLoader.from_file(ELF_PATH).parse()
    image = image_with_word(image, image.symbols["results"] + 4, 9)
    system = System(config, image, use_cache=use_cache)
    steps = EARLY_STOP[use_cache] if stop_early else 4096
    cycles = system.run(steps)
    harts = system.harts
    assert harts[1].exited and harts[1].exit_code == 1 and harts[1].pc == 12
    if stop_early:
        assert not harts[0].exited
        assert not system.finished and cycles == steps
    else:
        assert harts[0].exited and harts[0].exit_code == 0
        assert system.debug_read(image.symbols["results"], 4) == 12
        assert system.finished and cycles == FINISH_CYCLES[use_cache]


@pytest.mark.parametrize("num_cores", [3, 4, 5])
def test_system_reserves_every_harts_stack(num_cores):
    config = Config.from_mapping(
        {
            "system": {"num_cores": num_cores},
            "dmem": {"size": "2^8", "stack_size": "2^6"},
        }
    )
    image = ELFLoader.from_file(ELF_PATH).parse()
    if num_cores == 3:
        harts = System(config, image).harts
        assert [hart.read_reg(2) for hart in harts] == [0x80000100, 0x800000C0, 0x80000080]
    else:
        message = "overlaps reserved stacks" if num_cores == 4 else "reserved stacks require"
        with pytest.raises(ValueError, match=message):
            System(config, image)
