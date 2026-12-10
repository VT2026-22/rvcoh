"""Fault injection (VAL-6): does the checker catch a broken protocol?

Each mutant is a copy of a correct protocol with exactly ONE table row
changed to a classic coherence bug. It replaces the real protocol everywhere,
including inside the checker, just as a real bug in the protocol file would.
That matters: a mutant that changes on_evict() or on_cpu() also changes what
the checker thinks "dirty" or "writable" means, so the state checks may go
blind and only the value check is left. The table records which check
caught each mutant.

The first three mutants come from #40 (張毓倫). These test-only classes
inherit one level from the real protocol (AGENTS.md allows one level).
"""

from collections import Counter
from unittest import mock

from experiments.val_correctness.handwritten import build_system
from experiments.val_correctness.stress import GEOMETRIES, stress_mapping, stress_programs
from rvcoh.checker import CoherenceViolation
from rvcoh.protocols.mesi import MESI
from rvcoh.protocols.moesi import MOESI
from rvcoh.protocols.msi import MSI

SEEDS_PER_GEOMETRY = 10


class MsiUpgradeKeepsShared(MSI):
    """S ignores BusUpgr: two caches end up writable/readable at once (#40)."""

    def on_snoop(self, state, bus_tx):
        if state == "S" and bus_tx == "BusUpgr":
            return "S", False, False
        return super().on_snoop(state, bus_tx)


class MsiModifiedIgnoresRead(MSI):
    """M stays M when another cache reads (#40)."""

    def on_snoop(self, state, bus_tx):
        if state == "M" and bus_tx == "BusRd":
            return "M", True, True
        return super().on_snoop(state, bus_tx)


class MesiEvictDropsDirty(MESI):
    """Evicting M forgets the write-back: the newest data is lost (#40)."""

    def on_evict(self, state):
        if state == "M":
            return False
        return super().on_evict(state)


class MsiReadForgetsWriteBack(MSI):
    """M supplies a reader and becomes S, but DMEM is not updated."""

    def on_snoop(self, state, bus_tx):
        if state == "M" and bus_tx == "BusRd":
            return "S", True, False
        return super().on_snoop(state, bus_tx)


class MsiReadExclusiveNoSupply(MSI):
    """M is invalidated by BusRdX without supplying: the writer gets stale DMEM."""

    def on_snoop(self, state, bus_tx):
        if state == "M" and bus_tx == "BusRdX":
            return "I", False, False
        return super().on_snoop(state, bus_tx)


class MesiExclusiveIgnoresRead(MESI):
    """E stays E when another cache reads it."""

    def on_snoop(self, state, bus_tx):
        if state == "E" and bus_tx == "BusRd":
            return "E", False, False
        return super().on_snoop(state, bus_tx)


class MesiFillIgnoresShared(MESI):
    """A read miss always gets E, even when other caches hold the line."""

    def on_fill(self, bus_tx, shared):
        if bus_tx == "BusRd":
            return "E"
        return super().on_fill(bus_tx, shared)


class MoesiOwnedNoSupply(MOESI):
    """O does not supply a reader: the reader gets stale DMEM."""

    def on_snoop(self, state, bus_tx):
        if state == "O" and bus_tx == "BusRd":
            return "O", False, False
        return super().on_snoop(state, bus_tx)


class MoesiOwnedIgnoresUpgrade(MOESI):
    """O ignores BusUpgr: it stays dirty next to the new M."""

    def on_snoop(self, state, bus_tx):
        if state == "O" and bus_tx == "BusUpgr":
            return "O", False, False
        return super().on_snoop(state, bus_tx)


class MoesiEvictDropsOwned(MOESI):
    """Evicting O forgets the write-back: the shared dirty data is lost."""

    def on_evict(self, state):
        if state == "O":
            return False
        return super().on_evict(state)


# (protocol name the workload runs under, mutant class, the one changed row)
MUTANTS = (
    ("MSI", MsiUpgradeKeepsShared, "snoop S BusUpgr -> S"),
    ("MSI", MsiModifiedIgnoresRead, "snoop M BusRd -> M"),
    ("MESI", MesiEvictDropsDirty, "evict M -> no write-back"),
    ("MSI", MsiReadForgetsWriteBack, "snoop M BusRd -> S without write-back"),
    ("MSI", MsiReadExclusiveNoSupply, "snoop M BusRdX -> I without supplying"),
    ("MESI", MesiExclusiveIgnoresRead, "snoop E BusRd -> E"),
    ("MESI", MesiFillIgnoresShared, "fill BusRd shared -> E"),
    ("MOESI", MoesiOwnedNoSupply, "snoop O BusRd -> O without supplying"),
    ("MOESI", MoesiOwnedIgnoresUpgrade, "snoop O BusUpgr -> O"),
    ("MOESI", MoesiEvictDropsOwned, "evict O -> no write-back"),
)


def which_check(error: Exception) -> str:
    """Name the check that stopped the run."""
    message = str(error)
    if isinstance(error, CoherenceViolation) and "last write was" in message:
        return "value check (stale load)"
    if isinstance(error, CoherenceViolation) and "Single-Writer" in message:
        return "state check: Single-Writer"
    if isinstance(error, CoherenceViolation) and "single owner" in message:
        return "state check: single owner"
    return f"other: {type(error).__name__}: {message[:60]}"


def run_mutant_job(job: tuple[int, tuple[int, int, int], int]) -> dict:
    """Run the stress workload once with one mutant; report what caught it, if anything."""
    index, geometry, seed = job
    protocol, mutant_class, changed_row = MUTANTS[index]
    programs = stress_programs(geometry, seed)
    with mock.patch("rvcoh.system.make_protocol", lambda _name: mutant_class()):
        system = build_system(programs, stress_mapping(protocol, geometry, seed))
    caught_by = ""
    try:
        system.run_to_end()
    except Exception as error:  # noqa: BLE001 - any stop counts as caught
        caught_by = which_check(error)
    if not caught_by and not system.finished:
        caught_by = "did not finish (cycle limit)"
    if not caught_by and system.stats.check_consistency():
        caught_by = "stats cross-check"
    return {
        "mutant": mutant_class.__name__,
        "protocol": protocol,
        "changed_row": changed_row,
        "geometry": "/".join(map(str, geometry)),
        "seed": seed,
        "caught_by": caught_by,  # empty = the bug went unnoticed in this run
        "cycle": system.cycle,
    }


def mutant_jobs() -> list[tuple[int, tuple[int, int, int], int]]:
    """Every mutant x every stress geometry x SEEDS_PER_GEOMETRY seeds."""
    return [
        (index, geometry, seed)
        for index in range(len(MUTANTS))
        for geometry in GEOMETRIES
        for seed in range(SEEDS_PER_GEOMETRY)
    ]


def summarize_mutants(rows: list[dict]) -> list[dict]:
    """One line per mutant: how many runs caught it, and by which check."""
    table = []
    for protocol, mutant_class, changed_row in MUTANTS:
        mine = [r for r in rows if r["mutant"] == mutant_class.__name__]
        checks = Counter(r["caught_by"] for r in mine if r["caught_by"])
        table.append(
            {
                "item": "VAL-6",
                "program": f"{mutant_class.__name__} ({protocol}: {changed_row})",
                "runs": len(mine),
                "caught_runs": sum(checks.values()),
                "caught_by": "; ".join(f"{name} x{n}" for name, n in checks.most_common()),
            }
        )
    return table
