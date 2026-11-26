"""Load the committed ELF into real memories and execute it with a Hart."""

from pathlib import Path

import pytest

from rvcoh.__main__ import load_program, run
from rvcoh.config import Config

ELF_PATH = Path(__file__).resolve().parents[2] / "programs/scenarios/simple_memory/main.elf"


@pytest.mark.parametrize(("imem_size", "dmem_size"), [("2^7", "2^6"), ("1KiB", "2KiB")])
def test_real_elf_exits_successfully(imem_size, dmem_size):
    config = Config.from_mapping(
        {
            "system": {"num_cores": 1},
            "imem": {"size": imem_size},
            "dmem": {"size": dmem_size, "stack_size": "2^4"},
        }
    )
    image, (hart,) = load_program(ELF_PATH, config)
    assert image.entry_point == image.symbols["_start"] == hart.pc
    assert hart.dmem.read(image.symbols["input"], 4) == 7
    assert hart.dmem.read(image.symbols["result"], 4) == 0
    assert hart.read_reg(2) == hart.dmem.end_address
    assert hart.read_reg(10) == 0 and hart.read_reg(11) == 1

    for _ in range(64):
        if hart.exited:
            break
        hart.step()
    else:
        pytest.fail("ELF program did not exit within 64 instructions")
    assert hart.dmem.read(image.symbols["input"], 4) == 7
    assert hart.dmem.read(image.symbols["result"], 4) == 12
    assert hart.read_reg(10) == 0 and hart.read_reg(17) == 93
    assert hart.exited and hart.exit_code == 0
    assert hart.step() is None


def test_harts_share_loaded_memory_but_have_separate_registers_and_stacks():
    config = Config.from_mapping({"system": {"num_cores": 2}})
    image, harts = load_program(ELF_PATH, config)
    for index, hart in enumerate(harts):
        assert hart.imem is harts[0].imem and hart.dmem is harts[0].dmem
        assert hart.pc == image.entry_point
        assert hart.read_reg(10) == index and hart.read_reg(11) == len(harts)
        assert hart.read_reg(2) == hart.dmem.end_address - index * config.dmem.stack_size
    harts[0].write_reg(5, 99)
    assert harts[1].read_reg(5) == 0


@pytest.mark.parametrize("steps", [8, 64])
def test_runner_waits_for_all_harts_and_skips_exited_harts(steps, capsys):
    config = Config.from_mapping({"system": {"num_cores": 2}})
    harts = run(ELF_PATH, config, steps)
    assert harts[1].exited and harts[1].exit_code == 0
    assert harts[1].pc == 12
    if steps == 8:
        assert not harts[0].exited
        assert "Program exited" not in capsys.readouterr().out
    else:
        assert harts[0].exited and harts[0].exit_code == 0
        assert harts[0].dmem.read(0x80000004, 4) == 12
        assert "Program exited" in capsys.readouterr().out


@pytest.mark.parametrize("num_cores", [3, 4, 5])
def test_cli_loading_reserves_every_harts_stack(num_cores):
    config = Config.from_mapping(
        {
            "system": {"num_cores": num_cores},
            "dmem": {"size": "2^6", "stack_size": "2^4"},
        }
    )
    if num_cores == 3:
        _, harts = load_program(ELF_PATH, config)
        assert [hart.read_reg(2) for hart in harts] == [0x80000040, 0x80000030, 0x80000020]
    else:
        message = "overlaps reserved stacks" if num_cores == 4 else "reserved stacks require"
        with pytest.raises(ValueError, match=message):
            load_program(ELF_PATH, config)
