"""Checker is observational; only interleaving-independent programs are golden cases."""

from copy import deepcopy
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from rvcoh.config import load_config
from rvcoh.elf_loader import ELFLoader
from rvcoh.system import System

PROGRAMS = Path(__file__).resolve().parents[2] / "programs"
CASES = ["scenarios/two_harts", "isa_tests/rv32im"]


def load_case(case, *, check=True, use_cache=True, geometry=(64, 16, 1), jitter=3, seed=7):
    directory = PROGRAMS / case
    config = load_config(directory / "config.yaml")
    size, line, assoc = geometry
    config = replace(
        config,
        system=replace(config.system, check_invariants=check, seed=seed),
        dmem=replace(config.dmem, size=4096, stack_size=512, latency=3),
        l1d=replace(config.l1d, size=size, line_size=line, assoc=assoc),
        bus=replace(config.bus, latency_jitter=jitter),
    )
    return System(config, ELFLoader.from_file(directory / "main.elf").parse(), use_cache=use_cache)


def hardware_snapshot(system):
    return deepcopy(
        {
            "cycle": system.cycle,
            "harts": [
                (
                    h.regs,
                    h.pc,
                    h.exited,
                    h.exit_code,
                    h.stalled,
                    h.remaining_cycles,
                    h.pending_result,
                )
                for h in system.harts
            ],
            "caches": [(cache.sets, cache.lru) for cache in system.caches],
            "memory": system.dmem.read_bytes(system.dmem.base_address, system.dmem.size),
            "bus": [asdict(r) if r else None for r in [*system.bus.queue, system.bus.active]],
            "last_selected": system.bus.last_selected,
            "rng": system.bus.jitter_source.getstate(),
            "console": vars(system.console),
        }
    )


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("geometry", [(16, 4, 1), (64, 16, 2), (128, 32, 1)])
@pytest.mark.parametrize(("jitter", "seed"), [(0, 0), (4, 7)])
def test_checker_toggle_preserves_every_cycle_and_all_statistics(case, geometry, jitter, seed):
    checked = load_case(case, geometry=geometry, jitter=jitter, seed=seed)
    unchecked = load_case(case, check=False, geometry=geometry, jitter=jitter, seed=seed)
    assert checked.checker is not None and unchecked.checker is None
    for _ in range(4000):
        checked.step()
        unchecked.step()
        assert hardware_snapshot(checked) == hardware_snapshot(unchecked)
        assert checked.stats.to_dict() == unchecked.stats.to_dict()
        assert checked.stats.hart_rows() == unchecked.stats.hart_rows()
        if checked.finished:
            break
    assert checked.finished and not checked.failed
    assert checked.stats.check_consistency() == unchecked.stats.check_consistency() == []
    for counters in checked.stats.harts:
        assert counters.exit_cycle == (
            counters.instructions + counters.stall_queue_cycles + counters.stall_bus_cycles
        )


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("geometry", [(16, 4, 1), (64, 16, 2), (128, 32, 1)])
@pytest.mark.parametrize("seed", [0, 7])
def test_cached_result_matches_uncached_golden_memory_and_registers(case, geometry, seed):
    cached = load_case(case, geometry=geometry, seed=seed)
    direct = load_case(case, use_cache=False, geometry=geometry, seed=seed)
    for system in (cached, direct):
        system.run(4000)
        assert system.finished and not system.failed
    assert [(h.regs, h.pc, h.exit_code) for h in cached.harts] == [
        (h.regs, h.pc, h.exit_code) for h in direct.harts
    ]
    # The raw DMEM may be stale; debug_read includes dirty cache lines without flushing.
    for offset in range(0, cached.dmem.size, 4):
        address = cached.dmem.base_address + offset
        assert cached.debug_read(address, 4) == direct.debug_read(address, 4)
    assert sorted(cached.console.drain_lines()) == sorted(direct.console.drain_lines())
    assert cached.stats.check_consistency() == []
    assert direct.stats is None and direct.checker is None and direct.classifiers == []
