"""Two Harts race on an unprotected counter; bus jitter and seed pick the timing.

Each Hart runs ``counter++`` (lw / addi / sw) INCREMENTS times without a lock.
Without jitter both Harts stay in lockstep, so every increment of one Hart is
lost and the counter ends at exactly INCREMENTS. The same seed always
reproduces the same run.

Without caches (direct Bus, no arbitration) the jitter reorders the loads and
stores, so different seeds give different counters.

With MSI caches the tight loop (RACE_WORDS) never lets the bus rest: every
lw misses, every sw upgrades, and the other Hart is always already waiting
when the bus becomes free. Round-robin then strictly alternates the Harts
(read 0, read 1, write 0, write 1), so one increment is lost in every round
whatever the seed: the jitter only moves the timing.

Real programs do other work between shared accesses. DELAYED_RACE_WORDS adds
a short delay loop after each increment, so the bus has idle gaps and the
jitter decides which Hart gets there first: different seeds give different
counters again. Scenarios that show a race should do the same.
"""

import pytest

from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage, ELFSegment
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System

INCREMENTS = 20  # loop count per Hart, matches the addi below
ENTRY_POINT = 16
MAX_CYCLES = 40_000

RACE_WORDS = [
    0x80000437,  # lui  s0, 0x80000      counter address
    0x01400493,  # addi s1, zero, 20     loop count
    0x00042283,  # loop: lw t0, 0(s0)
    0x00128293,  # addi t0, t0, 1
    0x00542023,  # sw   t0, 0(s0)
    0xFFF48493,  # addi s1, s1, -1
    0xFE0498E3,  # bne  s1, zero, loop
    0x00000513,  # addi a0, zero, 0
    0x05D00893,  # addi a7, zero, 93     exit
    0x00000073,  # ecall
]


DELAYED_RACE_WORDS = [
    0x80000437,  # lui  s0, 0x80000      counter address
    0x01400493,  # addi s1, zero, 20     loop count
    0x00042283,  # loop: lw t0, 0(s0)
    0x00128293,  # addi t0, t0, 1
    0x00542023,  # sw   t0, 0(s0)
    0x00A00313,  # addi t1, zero, 10     delay: work that does not touch memory
    0xFFF30313,  # wait: addi t1, t1, -1
    0xFE031EE3,  # bne  t1, zero, wait
    0xFFF48493,  # addi s1, s1, -1
    0xFE0492E3,  # bne  s1, zero, loop
    0x00000513,  # addi a0, zero, 0
    0x05D00893,  # addi a7, zero, 93     exit
    0x00000073,  # ecall
]


def _run_race(latency_jitter, seed, dmem_size="1KiB", use_cache=True, words=RACE_WORDS):
    config = Config.from_mapping(
        {
            "system": {"num_cores": 2, "seed": seed},
            "imem": {"size": "2^7"},
            "dmem": {"size": dmem_size, "stack_size": "2^4"},
            "bus": {"latency_jitter": latency_jitter},
        }
    )
    code = b"".join(word.to_bytes(4, "little") for word in words)
    image = ELFImage(
        ENTRY_POINT,
        (ELFSegment(ENTRY_POINT, len(code), 5, code), ELFSegment(DMEM_BASE, 4, 6, b"")),
        {},
    )
    system = System(config, image, use_cache=use_cache)
    system.run(MAX_CYCLES)
    assert system.finished and not system.failed
    return system.debug_read(DMEM_BASE, 4), system.cycle


@pytest.mark.parametrize("use_cache", [True, False])
@pytest.mark.parametrize("dmem_size", ["2^7", "1KiB"])
def test_without_jitter_lockstep_loses_every_other_increment(dmem_size, use_cache):
    counter, _ = _run_race(0, seed=0, dmem_size=dmem_size, use_cache=use_cache)
    assert counter == INCREMENTS
    with_seed = _run_race(0, seed=12345, dmem_size=dmem_size, use_cache=use_cache)
    assert with_seed == _run_race(0, 0, dmem_size, use_cache)


@pytest.mark.parametrize("use_cache", [True, False])
def test_same_seed_reproduces_counter_and_cycle_count(use_cache):
    assert _run_race(10, 3, use_cache=use_cache) == _run_race(10, 3, use_cache=use_cache)


def test_different_seeds_change_the_race_outcome_without_caches():
    counters = {_run_race(10, seed, use_cache=False)[0] for seed in range(10)}
    assert len(counters) > 1
    assert all(1 <= counter <= 2 * INCREMENTS for counter in counters)


def test_round_robin_fixes_the_outcome_of_a_tight_loop_with_caches():
    runs = [_run_race(10, seed) for seed in range(10)]
    assert {counter for counter, _ in runs} == {INCREMENTS}
    assert len({cycles for _, cycles in runs}) > 1  # the seed still changes the timing


def test_delayed_loop_is_lockstep_without_jitter_with_caches():
    counter, _ = _run_race(0, seed=0, words=DELAYED_RACE_WORDS)
    assert counter == INCREMENTS
    assert _run_race(0, 7, words=DELAYED_RACE_WORDS) == _run_race(0, 0, words=DELAYED_RACE_WORDS)


def test_different_seeds_change_the_race_outcome_with_caches():
    runs = [_run_race(10, seed, words=DELAYED_RACE_WORDS) for seed in range(10)]
    counters = {counter for counter, _ in runs}
    assert len(counters) > 1
    assert all(INCREMENTS <= counter <= 2 * INCREMENTS for counter in counters)
    assert _run_race(10, 3, words=DELAYED_RACE_WORDS) == runs[3]  # same seed, same run
