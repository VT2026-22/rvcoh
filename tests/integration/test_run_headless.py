"""run_headless() and System.run_to_end(): run a program to the end without a UI."""

from dataclasses import replace
from pathlib import Path

from rvcoh.config import load_config
from rvcoh.elf_loader import ELFLoader
from rvcoh.system import run_headless

CASE_PATH = Path(__file__).resolve().parents[2] / "programs/scenarios/two_harts"


def load_case():
    config = load_config(CASE_PATH / "config.yaml")
    image = ELFLoader.from_file(CASE_PATH / "main.elf").parse()
    return config, image


def test_runs_until_every_hart_exits():
    config, image = load_case()
    system = run_headless(config, image)
    assert system.finished and not system.failed
    assert system.stats.finished
    assert system.stats.cycles == system.cycle
    assert system.stats.check_consistency() == []


def test_cycle_limit_gives_an_unfinished_result_instead_of_raising():
    config, image = load_case()
    limited = replace(config, system=replace(config.system, max_cycles=50))
    system = run_headless(limited, image)
    assert not system.finished
    assert system.cycle == 50
    assert system.stats.cycles == 50
    assert not system.stats.finished
