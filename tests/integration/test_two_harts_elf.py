"""Run two hardware threads from one ELF through the shared data bus."""

from dataclasses import replace
from pathlib import Path

import pytest

from rvcoh.config import load_config
from rvcoh.elf_loader import ELFLoader
from rvcoh.system import System

CASE_PATH = Path(__file__).resolve().parents[2] / "programs/scenarios/two_harts"
FINISH_CYCLES = {False: 122, True: 293}  # golden model rounds vs. MSI L1s, dmem.latency 20


def waiting_harts(system):
    """Harts whose data access is in flight on the bus in this cycle."""
    if not system.use_cache:
        return set()  # the golden model's direct bus finishes every access at once
    harts = {request.hart_id for request in system.bus.queue if request is not None}
    if system.bus.active is not None:
        harts.add(system.bus.active.hart_id)
    return harts


@pytest.mark.parametrize("latency", [1, 3, 20])
@pytest.mark.parametrize("use_cache", [True, False])
def test_two_harts_compute_independent_results(latency, use_cache):
    config = load_config(CASE_PATH / "config.yaml")
    config = replace(config, dmem=replace(config.dmem, latency=latency))
    image = ELFLoader.from_file(CASE_PATH / "main.elf").parse()
    system = System(config, image, use_cache=use_cache)
    inputs, results = image.symbols["inputs"], image.symbols["results"]
    assert len(system.harts) == 2
    assert [system.dmem.read(inputs + i * 4, 4) for i in range(2)] == [7, 11]
    assert [system.dmem.read(results + i * 4, 4) for i in range(2)] == [0, 0]
    assert [hart.read_reg(10) for hart in system.harts] == [0, 1]
    assert all(hart.bus is system.bus for hart in system.harts)

    overlapping_sources = set()
    for _ in range(4096):
        system.step()
        if len(waiting_harts(system)) == 2:
            overlapping_sources.update(waiting_harts(system))
        if system.finished:
            break

    assert system.finished and not system.failed
    if latency == 20:
        assert system.cycle == FINISH_CYCLES[use_cache]
    assert system.console.drain_lines() == [(0, b"My Hart ID: 0"), (1, b"My Hart ID: 1")]
    assert overlapping_sources == ({0, 1} if use_cache else set())
    assert [hart.exit_code for hart in system.harts] == [0, 0]
    assert [system.debug_read(results + i * 4, 4) for i in range(2)] == [12, 16]
    assert [system.debug_read(inputs + i * 4, 4) for i in range(2)] == [7, 11]
    assert not waiting_harts(system)
    assert system.run(10) == 0


@pytest.mark.parametrize("num_cores", [1, 3])
def test_two_harts_example_rejects_wrong_core_count(num_cores):
    config = load_config(CASE_PATH / "config.yaml")
    config = replace(config, system=replace(config.system, num_cores=num_cores))
    image = ELFLoader.from_file(CASE_PATH / "main.elf").parse()
    system = System(config, image)
    system.run(512)
    assert system.finished and system.failed
    assert [hart.exit_code for hart in system.harts] == [1] * num_cores
    assert system.dmem.read(image.symbols["results"], 8) == 0
