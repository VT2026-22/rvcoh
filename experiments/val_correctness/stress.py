"""4-core random stress with transition coverage (VAL-7, PLAN §1.4 A).

Four Harts hammer a few shared 16-byte slots with random loads and stores
of every width, on tiny L1s, with bus latency jitter. The checker runs every
cycle; any stale read or broken invariant raises CoherenceViolation. Each
run also counts which protocol table rows were used (coverage.py).

The checker only compares values that a load really reads. Stale bytes that
sit in a cache and are never read slip past it (found with a mutant, D079).
So these runs add a stricter check of their own, outside rvcoh/: every
cycle, every valid line in every cache must equal the checker's shadow copy
of memory. With a correct protocol this always holds, because a fill copies
the latest data and every write updates the line and the shadow together.

Based on the random stress test of #40 (張毓倫).
"""

import random

from experiments.common import size_text
from experiments.val_correctness.coverage import build_recorded
from experiments.val_correctness.handwritten import build_system, random_program
from rvcoh.checker import CoherenceViolation

PROTOCOLS = ("MSI", "MESI", "MOESI")
# (l1d.size, line size, assoc): tiny L1s so lines are evicted all the time;
# 32- and 64-byte lines put several 16-byte slots in one line (false sharing).
GEOMETRIES = ((32, 16, 1), (64, 16, 2), (128, 16, 4), (128, 32, 2), (256, 64, 2))
SEEDS = tuple(range(40))
CORES = 4
OPS_PER_HART = 150
HOT_SLOTS = 6
JITTER = 4
MAX_CYCLES = 200_000


def stress_mapping(protocol: str, geometry: tuple[int, int, int], seed: int) -> dict:
    l1_size, line_size, assoc = geometry
    return {
        "system": {"protocol": protocol, "seed": seed, "max_cycles": MAX_CYCLES},
        "dmem": {"size": "4KiB", "stack_size": "2^8", "latency": 6},
        "l1d": {"size": size_text(l1_size), "line_size": size_text(line_size), "assoc": assoc},
        "bus": {"c2c_latency": 3, "upgrade_latency": 1, "latency_jitter": JITTER},
    }


def stress_programs(geometry: tuple[int, int, int], seed: int) -> list[list[int]]:
    """The same random programs for every protocol, so protocols can be compared."""
    rng = random.Random(7919 * seed + 31 * geometry[0] + geometry[1])
    return [random_program(rng, hart, OPS_PER_HART, HOT_SLOTS) for hart in range(CORES)]


def owner_with_sharers(system) -> bool:
    """Some line is dirty-but-shared: O in one cache and S in two or more others."""
    holders: dict[int, list[str]] = {}
    for cache in system.caches:
        for index, cache_set in enumerate(cache.sets):
            for line in cache_set:
                if line.state != cache.protocol.INVALID:
                    address = cache.line_address(line.tag, index)
                    holders.setdefault(address, []).append(line.state)
    return any(s.count("O") == 1 and s.count("S") >= 2 for s in holders.values())


def stale_lines(system) -> int:
    """How many valid cache lines differ from the shadow memory right now."""
    shadow = system.checker.shadow
    count = 0
    for cache in system.caches:
        for index, cache_set in enumerate(cache.sets):
            for line in cache_set:
                if line.state != cache.protocol.INVALID:
                    offset = cache.line_address(line.tag, index) - system.dmem.base_address
                    count += bytes(line.data) != bytes(shadow[offset : offset + cache.line_size])
    return count


def run_stress(job: tuple[str, tuple[int, int, int], int]) -> tuple[dict, dict]:
    """One stress run; returns (result row, coverage counts)."""
    protocol, geometry, seed = job
    programs = stress_programs(geometry, seed)
    system, recorder = build_recorded(
        protocol, lambda: build_system(programs, stress_mapping(protocol, geometry, seed))
    )
    row = {"protocol": protocol, "geometry": "/".join(map(str, geometry)), "seed": seed}
    row["violation"] = ""
    row["owner_with_sharers_cycles"] = 0
    row["stale_line_cycles"] = 0  # the stricter check: should stay 0
    try:
        while not system.finished:
            system.step()
            row["stale_line_cycles"] += stale_lines(system)
            if protocol == "MOESI":
                row["owner_with_sharers_cycles"] += owner_with_sharers(system)
    except (CoherenceViolation, TimeoutError) as error:
        row["violation"] = str(error)
    row["finished"] = system.finished and not system.failed
    row["cycles"] = system.cycle
    row["cross_check_errors"] = "; ".join(system.stats.check_consistency())
    row["c2c_transfers"] = system.stats.bus.c2c_transfers
    row["writebacks_snoop"] = system.stats.total("writebacks_snoop")
    return row, dict(recorder.counts)


def stress_jobs() -> list[tuple[str, tuple[int, int, int], int]]:
    return [(p, g, s) for p in PROTOCOLS for g in GEOMETRIES for s in SEEDS]
