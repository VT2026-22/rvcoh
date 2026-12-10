"""Verify actual Hart/cache/bus events reach Stats, MissClassifier and Checker."""

from copy import deepcopy

import pytest

from rvcoh.checker import CoherenceViolation
from rvcoh.memory import DMEM_BASE

LW = 0x0000A283  # lw x5, 0(x1)
SW = 0x0050A023  # sw x5, 0(x1)
NOP = 0x13
EXIT = [0x00000513, 0x05D00893, 0x73]


def finish(system):
    system.run(1000)
    assert system.finished and not system.failed
    assert system.stats.check_consistency() == []
    for counters in system.stats.harts:
        assert counters.exit_cycle == (
            counters.instructions + counters.stall_queue_cycles + counters.stall_bus_cycles
        )


def test_first_access_counts_once_and_waits_split_correctly(monitored_system):
    system = monitored_system([[LW, SW, LW, *EXIT]])
    system.step()
    counters = system.stats.harts[0]
    assert (counters.instructions, counters.misses, counters.hits) == (0, 1, 0)
    assert system.classifiers[0].ever_filled == {DMEM_BASE}
    assert system.stats.bus.tx_BusRd == 1
    finish(system)
    assert (counters.instructions, counters.loads, counters.stores) == (6, 2, 1)
    assert (counters.hits, counters.misses, counters.upgrades, counters.miss_cold) == (1, 1, 1, 1)
    assert (counters.stall_queue_cycles, counters.stall_bus_cycles) == (0, 4)
    assert system.stats.bus.tx_BusUpgr == 1 and system.cycle == 10


@pytest.mark.parametrize(("size", "stride", "kind"), [(16, 16, "capacity"), (32, 32, "conflict")])
def test_replacement_misses_are_not_coherence_misses(monitored_system, size, stride, kind):
    system = monitored_system([[LW, LW | stride << 20, LW, *EXIT]], size=size)
    finish(system)
    counters = system.stats.harts[0]
    assert counters.misses == 3 and counters.miss_cold == 2
    assert counters.miss_capacity == (kind == "capacity")
    assert counters.miss_conflict == (kind == "conflict")
    assert counters.miss_coherence == 0
    assert system.classifiers[0].invalidated == set()


def test_dirty_eviction_counts_writeback_and_its_latency(monitored_system):
    store_16 = SW | 16 << 7
    system = monitored_system([[SW, store_16, *EXIT]], size=16)
    system.harts[0].write_reg(5, 42)
    finish(system)
    assert system.stats.bus.tx_BusRdX == 2
    assert system.stats.bus.tx_WriteBack == system.stats.harts[0].writebacks_evict == 1
    assert system.stats.bus.busy_cycles == 9
    assert system.dmem.read(DMEM_BASE, 4) == system.debug_read(DMEM_BASE + 16, 4) == 42
    assert system.classifiers[0].invalidated == set()


def test_snoops_classify_coherence_and_count_supplier_writeback(monitored_system):
    # Both loads finish by cycle 7; both stores queue at cycle 12.
    programs = [[LW, *([NOP] * 7), SW, LW, *EXIT], [LW, *([NOP] * 4), SW, *EXIT]]
    system = monitored_system(programs)
    finish(system)
    first, second = system.stats.harts
    assert (first.upgrades, second.upgrades) == (1, 1)
    # The second queued upgrade becomes BusRdX after the first invalidates it.
    assert (system.stats.bus.tx_BusUpgr, system.stats.bus.tx_BusRdX) == (1, 1)
    assert first.miss_coherence == 1 and second.miss_coherence == 0
    assert system.stats.bus.c2c_transfers == 2
    assert (first.writebacks_snoop, second.writebacks_snoop) == (0, 1)
    assert system.stats.bus.tx_WriteBack == 0
    assert system.stats.bus.invalidations_caused == 2
    assert first.invalidations_received == second.invalidations_received == 1
    assert all(classifier.invalidated == set() for classifier in system.classifiers)


def test_checker_updates_only_when_store_really_hits(monitored_system):
    system = monitored_system([[SW, *EXIT]])
    system.harts[0].write_reg(5, 0x89ABCDEF)
    system.run(3)
    assert system.checker.shadow[:4] == bytes(4)
    assert system.stats.harts[0].stores == 0
    system.step()
    assert system.checker.shadow[:4] == bytes.fromhex("efcdab89")
    assert system.stats.harts[0].stores == 1


@pytest.mark.parametrize(("word", "value"), [(0x00008283, 0xFFFFFF80), (0x00009283, 0xFFFF8080)])
def test_checker_compares_load_bytes_before_sign_extension(monitored_system, word, value):
    system = monitored_system([[word, *EXIT]], data=b"\x80\x80")
    finish(system)
    assert system.harts[0].read_reg(5) == value


@pytest.mark.parametrize("check", [True, False])
def test_corrupted_line_is_checked_only_when_enabled(monitored_system, check):
    system = monitored_system([[LW, *EXIT]], check=check)
    system.step()  # The line has filled, but the Hart has not consumed it yet.
    system.caches[0].sets[0][0].data[0] = 99
    if check:
        # The per-cycle line-contents check (D080) sees it before any load does.
        with pytest.raises(CoherenceViolation, match="line contents violated: hart 0.*0x63"):
            system.run(10)
        assert system.stats.harts[0].instructions == 0
        assert system.stats.cycles == system.cycle == 2
    else:
        assert system.checker is None and system.harts[0].checker is None
        finish(system)
        assert system.harts[0].read_reg(5) == 99


def test_corrupted_load_is_caught_on_the_hit_path(monitored_system, monkeypatch):
    """Without the line-contents check, the load's own value check still catches it."""
    system = monitored_system([[LW, *EXIT]])
    monkeypatch.setattr(system.checker, "_check_line_contents", lambda cycle: None)
    system.step()
    system.caches[0].sets[0][0].data[0] = 99
    with pytest.raises(CoherenceViolation, match="hart 0 pc=0x00000000.*0x80000000"):
        system.run(10)
    assert system.stats.harts[0].instructions == 0
    assert system.stats.cycles == system.cycle == 4


@pytest.mark.parametrize("check", [True, False])
def test_state_checker_runs_after_bus_selection(monitored_system, monkeypatch, check):
    system = monitored_system([[SW, *EXIT], [NOP, *EXIT]], check=check)
    select = system.bus.select

    def corrupt_selection(cycle):
        request = select(cycle)
        system.caches[1].fill(DMEM_BASE, 0, "S", bytes(16), cycle=cycle)
        return request

    monkeypatch.setattr(system.bus, "select", corrupt_selection)
    if check:
        with pytest.raises(CoherenceViolation, match="cycle 1: Single-Writer"):
            system.step()
    else:
        system.step()


def test_debug_reads_and_ecall_output_do_not_count_as_loads(monitored_system):
    output = [0x00100513, 0x00008593, 0x00100613, 0x04000893, 0x73]
    system = monitored_system([[SW, *output, *EXIT]])
    system.harts[0].write_reg(5, ord("A"))
    finish(system)
    before = deepcopy(system.stats.to_dict()), deepcopy(vars(system.classifiers[0]))
    assert system.debug_read(DMEM_BASE, 4) == ord("A")
    assert system.stats.to_dict() == before[0]
    classifier = system.classifiers[0]
    assert classifier.shadow.lines == before[1]["shadow"].lines
    assert classifier.ever_filled == before[1]["ever_filled"]
    assert (system.stats.harts[0].loads, system.stats.harts[0].stores) == (0, 1)
    assert system.console.drain_lines() == [(0, b"A")]


def test_chunked_runs_and_steps_preserve_statistics(monitored_system):
    programs = [[LW, SW, LW, *EXIT]] * 2
    whole = monitored_system(programs, jitter=4)
    chunks = monitored_system(programs, jitter=4)
    finish(whole)
    for _ in range(100):
        chunks.run(2)
        before = deepcopy(chunks.stats.to_dict())
        assert chunks.run(0) == 0 and chunks.stats.to_dict() == before
        if chunks.finished:
            break
        chunks.step()
    assert chunks.finished
    assert chunks.stats.to_dict() == whole.stats.to_dict()
    assert chunks.stats.hart_rows() == whole.stats.hart_rows()
    assert chunks.stats.check_consistency() == []


def test_instruction_base_cycles_are_not_counted_as_bus_stall(monitored_system):
    system = monitored_system([[LW, SW, *EXIT]])
    system.harts[0].instruction_cycles.update(LW=4, SW=2, ADDI=3, ECALL=2)
    system.run(100)
    counters = system.stats.harts[0]
    assert system.finished and counters.instructions == 5
    assert counters.exit_cycle == 4 + 2 + 3 + 3 + 2 + counters.stall_bus_cycles
    assert counters.stall_bus_cycles == 4 and counters.stall_queue_cycles == 0
    assert system.stats.check_consistency() == []


def test_nonzero_exit_is_recorded_without_success(monitored_system):
    system = monitored_system([[0x00100513, 0x05D00893, 0x73]])
    system.run(100)
    counters = system.stats.harts[0]
    assert system.finished and system.failed and not system.stats.finished
    assert (counters.exit_code, counters.exit_cycle, counters.instructions) == (1, 3, 3)
    assert system.stats.check_consistency() == []
