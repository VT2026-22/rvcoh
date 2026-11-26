"""Load the committed ELF into real memories and execute it with a Hart."""

from pathlib import Path

import pytest

from rvcoh.config import Config
from rvcoh.elf_loader import ELFLoader
from rvcoh.system import System

ELF_PATH = Path(__file__).resolve().parents[2] / "programs/scenarios/simple_memory/main.elf"


@pytest.mark.parametrize(("imem_size", "dmem_size"), [("2^7", "2^6"), ("1KiB", "2KiB")])
@pytest.mark.parametrize("latency", [1, 3, 20])
def test_real_elf_exits_successfully(imem_size, dmem_size, latency):
    config = Config.from_mapping(
        {
            "system": {"num_cores": 1},
            "imem": {"size": imem_size},
            "dmem": {"size": dmem_size, "stack_size": "2^4", "latency": latency},
        }
    )
    image = ELFLoader.from_file(ELF_PATH).parse()
    system = System(config, image)
    (hart,) = system.harts
    assert image.entry_point == image.symbols["_start"] == hart.pc
    assert hart.dmem.read(image.symbols["input"], 4) == 7
    assert hart.dmem.read(image.symbols["result"], 4) == 0
    assert hart.read_reg(2) == hart.dmem.end_address
    assert hart.read_reg(10) == 0 and hart.read_reg(11) == 1

    assert system.run(256) == 18 + 4 * latency
    assert system.cycle == 18 + 4 * latency
    assert system.finished and not system.failed
    assert hart.dmem.read(image.symbols["input"], 4) == 7
    assert hart.dmem.read(image.symbols["result"], 4) == 12
    assert hart.read_reg(10) == 0 and hart.read_reg(17) == 93
    assert hart.exited and hart.exit_code == 0
    assert hart.step() is None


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


@pytest.mark.parametrize("steps", [8, 256])
def test_runner_waits_for_all_harts_and_skips_exited_harts(steps):
    config = Config.from_mapping({"system": {"num_cores": 2}})
    system = System(config, ELFLoader.from_file(ELF_PATH).parse())
    cycles = system.run(steps)
    harts = system.harts
    assert harts[1].exited and harts[1].exit_code == 0
    assert harts[1].pc == 12
    if steps == 8:
        assert not harts[0].exited
        assert not system.finished and cycles == 8
    else:
        assert harts[0].exited and harts[0].exit_code == 0
        assert harts[0].dmem.read(0x80000004, 4) == 12
        assert system.finished and cycles == 98


@pytest.mark.parametrize("num_cores", [3, 4, 5])
def test_system_reserves_every_harts_stack(num_cores):
    config = Config.from_mapping(
        {
            "system": {"num_cores": num_cores},
            "dmem": {"size": "2^6", "stack_size": "2^4"},
        }
    )
    image = ELFLoader.from_file(ELF_PATH).parse()
    if num_cores == 3:
        harts = System(config, image).harts
        assert [hart.read_reg(2) for hart in harts] == [0x80000040, 0x80000030, 0x80000020]
    else:
        message = "overlaps reserved stacks" if num_cores == 4 else "reserved stacks require"
        with pytest.raises(ValueError, match=message):
            System(config, image)
