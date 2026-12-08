"""Event counters for one simulation run (docs/metrics.md).

This is NOT hardware. Like the miss classifier, it is a measuring tool: the
System tells it what happened, and it only adds numbers. It never changes a
cache, the bus or the timing.

The System calls the record_*() methods at the time points of
docs/cache_and_bus.md §3.1:

- Hart step:  record_access(), record_retire(), record_exit(), marks;
- bus select: record_selected(), record_transaction(), record_snoop();
- bus done:   record_completed();
- stop:       record_stop().

A request's stall is split in two (MET-4): queued -> selected is time spent
waiting for the bus, selected -> completed is the bus doing the work.
"""

from dataclasses import asdict, dataclass, field

ACCESS_RESULTS = ("hit", "miss", "upgrade")
MISS_KINDS = ("cold", "capacity", "conflict", "coherence")
INSTRUCTION_KINDS = ("load", "store", "atomic", "other")


@dataclass
class Mark:
    """One finished mark_begin(id) / mark_end(id) pair of a Hart."""

    id: int
    begin_cycle: int
    end_cycle: int


@dataclass
class HartStats:
    """Counters of one Hart and its L1 (metrics.md §1, level "hart")."""

    exit_cycle: int | None = None
    exit_code: int | None = None
    instructions: int = 0
    loads: int = 0
    stores: int = 0
    atomics: int = 0
    sc_failures: int = 0
    hits: int = 0
    misses: int = 0
    upgrades: int = 0
    miss_cold: int = 0
    miss_capacity: int = 0
    miss_conflict: int = 0
    miss_coherence: int = 0
    invalidations_received: int = 0
    writebacks_evict: int = 0
    writebacks_snoop: int = 0
    stall_queue_cycles: int = 0
    stall_bus_cycles: int = 0
    marks: list[Mark] = field(default_factory=list)


@dataclass
class BusStats:
    """Counters of the shared bus (metrics.md §1, level "bus")."""

    tx_BusRd: int = 0
    tx_BusRdX: int = 0
    tx_BusUpgr: int = 0
    tx_WriteBack: int = 0
    c2c_transfers: int = 0
    invalidations_caused: int = 0
    busy_cycles: int = 0


# HartStats fields that are summed into runs.csv as total.<name> (MET-6).
HART_TOTALS = (
    "instructions", "loads", "stores", "atomics", "sc_failures",
    "hits", "misses", "upgrades",
    "miss_cold", "miss_capacity", "miss_conflict", "miss_coherence",
    "invalidations_received", "writebacks_evict", "writebacks_snoop",
    "stall_queue_cycles", "stall_bus_cycles",
)  # fmt: skip


class Stats:
    """All counters of one run: one HartStats per Hart plus the bus."""

    def __init__(self, num_harts: int):
        if num_harts < 1:
            raise ValueError("Stats needs at least one Hart")
        self.cycles = 0
        self.harts = [HartStats() for _ in range(num_harts)]
        self.bus = BusStats()
        # Bookkeeping, not metrics: when each Hart's current request was
        # queued / selected (None = no such request), and open marks.
        self.queued_at: list[int | None] = [None] * num_harts
        self.selected_at: list[int | None] = [None] * num_harts
        self.open_marks: list[dict[int, int]] = [{} for _ in range(num_harts)]

    # ---- Hart step (cache_and_bus.md §3.1 step 2) -------------------------

    def record_access(self, hart: int, result: str, miss_kind: str | None = None) -> None:
        """The Hart's FIRST L1 access of an instruction (§3.3).

        `result` is "hit", "miss" or "upgrade" (Cache.access().kind); a miss
        also needs the MissClassifier's answer. The re-access after a bus
        transaction completes is not reported.
        """
        if result not in ACCESS_RESULTS:
            raise ValueError(f"unknown access result {result!r}")
        if (result == "miss") != (miss_kind is not None):
            raise ValueError("a miss needs a miss kind; a hit or upgrade must not have one")
        if miss_kind is not None and miss_kind not in MISS_KINDS:
            raise ValueError(f"unknown miss kind {miss_kind!r}")
        counters = self.harts[hart]
        if result == "hit":
            counters.hits += 1
        elif result == "upgrade":
            counters.upgrades += 1
        else:
            counters.misses += 1
            if miss_kind == "cold":
                counters.miss_cold += 1
            elif miss_kind == "capacity":
                counters.miss_capacity += 1
            elif miss_kind == "conflict":
                counters.miss_conflict += 1
            else:
                counters.miss_coherence += 1

    def record_retire(self, hart: int, kind: str, sc_failed: bool = False) -> None:
        """An instruction completed (write-back); kind = load/store/atomic/other."""
        if kind not in INSTRUCTION_KINDS:
            raise ValueError(f"unknown instruction kind {kind!r}")
        if sc_failed and kind != "atomic":
            raise ValueError("only an atomic instruction (SC) can fail")
        counters = self.harts[hart]
        counters.instructions += 1
        if kind == "load":
            counters.loads += 1
        elif kind == "store":
            counters.stores += 1
        elif kind == "atomic":
            counters.atomics += 1
        if sc_failed:
            counters.sc_failures += 1

    def record_exit(self, hart: int, cycle: int, code: int) -> None:
        """The Hart's ECALL exit completed in `cycle` (MET-9)."""
        counters = self.harts[hart]
        if counters.exit_cycle is not None:
            raise ValueError(f"hart {hart} exited twice")
        counters.exit_cycle = cycle
        counters.exit_code = code

    def record_mark_begin(self, hart: int, mark_id: int, cycle: int) -> None:
        """mark_begin(id): start timing a region, e.g. acquiring a lock."""
        if mark_id in self.open_marks[hart]:
            raise ValueError(f"hart {hart}: mark {mark_id} begun twice without an end")
        self.open_marks[hart][mark_id] = cycle

    def record_mark_end(self, hart: int, mark_id: int, cycle: int) -> None:
        """mark_end(id): close the matching mark_begin(id)."""
        if mark_id not in self.open_marks[hart]:
            raise ValueError(f"hart {hart}: mark {mark_id} ended without a begin")
        begin = self.open_marks[hart].pop(mark_id)
        self.harts[hart].marks.append(Mark(mark_id, begin, cycle))

    # ---- Bus (§3.1 steps 1 and 3) -----------------------------------------

    def record_queued(self, hart: int, cycle: int) -> None:
        """A miss or upgrade joined the bus queue and the Hart stalls."""
        if self.queued_at[hart] is not None:
            raise ValueError(f"hart {hart} already has a request in the queue")
        self.queued_at[hart] = cycle

    def record_selected(self, hart: int, cycle: int) -> None:
        """The bus picked this Hart's request; queue waiting ends (MET-4)."""
        if self.queued_at[hart] is None or self.selected_at[hart] is not None:
            raise ValueError(f"hart {hart} has no waiting request to select")
        self.harts[hart].stall_queue_cycles += cycle - self.queued_at[hart]
        self.selected_at[hart] = cycle

    def record_transaction(self, hart: int, bus_tx: str) -> None:
        """One transaction was sent for `hart` in this selection.

        A miss that evicts a dirty victim sends two: WriteBack, then the
        BusRd / BusRdX (cache_and_bus.md §3.4).
        """
        if bus_tx == "BusRd":
            self.bus.tx_BusRd += 1
        elif bus_tx == "BusRdX":
            self.bus.tx_BusRdX += 1
        elif bus_tx == "BusUpgr":
            self.bus.tx_BusUpgr += 1
        elif bus_tx == "WriteBack":
            self.bus.tx_WriteBack += 1
            self.harts[hart].writebacks_evict += 1
        else:
            raise ValueError(f"unknown bus transaction {bus_tx!r}")

    def record_snoop(self, hart: int, invalidated: bool, supplied: bool, wrote_back: bool) -> None:
        """Another Hart's transaction snooped this Hart's L1.

        `invalidated`: the line went from non-INVALID to INVALID (MET-2).
        `supplied` / `wrote_back`: the SnoopReply flags (§3.6, MET-3).
        """
        if wrote_back and not supplied:
            raise ValueError("a snoop write-back must also supply the data (§3.6)")
        if invalidated:
            self.harts[hart].invalidations_received += 1
            self.bus.invalidations_caused += 1
        if supplied:
            self.bus.c2c_transfers += 1
        if wrote_back:
            self.harts[hart].writebacks_snoop += 1

    def record_completed(self, hart: int, cycle: int) -> None:
        """The Hart's transaction finished; the bus becomes free (MET-4)."""
        if self.selected_at[hart] is None:
            raise ValueError(f"hart {hart} has no transaction on the bus")
        busy = cycle - self.selected_at[hart]
        self.harts[hart].stall_bus_cycles += busy
        self.bus.busy_cycles = sum(h.stall_bus_cycles for h in self.harts)
        self.queued_at[hart] = None
        self.selected_at[hart] = None

    def record_stop(self, cycle: int) -> None:
        """Snapshot the run at `cycle`; repeated calls and later resumption are safe.

        A transaction still on the bus counts only the cycles that have
        passed, so busy_cycles <= cycles (MET-9). It is not added to the
        Hart's stall_bus_cycles, which counts completed transactions only.
        """
        self.cycles = cycle
        self.bus.busy_cycles = sum(h.stall_bus_cycles for h in self.harts)
        for selected in self.selected_at:
            if selected is not None:
                self.bus.busy_cycles += cycle - selected
                break  # the bus runs one transaction at a time

    # ---- Results -----------------------------------------------------------

    @property
    def finished(self) -> bool:
        """Every Hart exited with code 0 (MET-9)."""
        return all(h.exit_code == 0 for h in self.harts)

    @property
    def pending_requests(self) -> int:
        """Requests still queued and not yet selected (cross-check 5 only)."""
        count = 0
        for hart in range(len(self.harts)):
            if self.queued_at[hart] is not None and self.selected_at[hart] is None:
                count += 1
        return count

    def total(self, name: str) -> int:
        """Sum one HartStats counter (e.g. "misses") over all Harts."""
        return sum(asdict(h)[name] for h in self.harts)

    @property
    def bus_utilization(self) -> float | None:
        """busy_cycles / cycles; None (empty in CSV) when cycles is 0."""
        return self.bus.busy_cycles / self.cycles if self.cycles else None

    @property
    def tx_per_instruction_all(self) -> float | None:
        """All bus transactions per instruction (MET-5); None if none retired."""
        instructions = self.total("instructions")
        if instructions == 0:
            return None
        return (self._coherence_transactions() + self.bus.tx_WriteBack) / instructions

    @property
    def tx_per_instruction_coherence(self) -> float | None:
        """BusRd + BusRdX + BusUpgr per instruction (MET-5)."""
        instructions = self.total("instructions")
        if instructions == 0:
            return None
        return self._coherence_transactions() / instructions

    def _coherence_transactions(self) -> int:
        return self.bus.tx_BusRd + self.bus.tx_BusRdX + self.bus.tx_BusUpgr

    def to_dict(self) -> dict:
        """The metric columns of one runs.csv row (MET-6), without the config.

        None means "leave the cell empty".
        """
        row = {"cycles": self.cycles, "finished": self.finished}
        row.update(asdict(self.bus))
        row["bus_utilization"] = self.bus_utilization
        row["tx_per_instruction_all"] = self.tx_per_instruction_all
        row["tx_per_instruction_coherence"] = self.tx_per_instruction_coherence
        for name in HART_TOTALS:
            row["total." + name] = self.total(name)
        return row

    def hart_rows(self) -> list[dict]:
        """One harts.csv row per Hart (MET-6), without run_id."""
        rows = []
        for hart_id, counters in enumerate(self.harts):
            row = {"hart": hart_id}
            row.update(asdict(counters))
            del row["marks"]  # marks go to marks.csv
            rows.append(row)
        return rows

    def mark_rows(self) -> list[dict]:
        """One marks.csv row per finished mark (MET-6), without run_id."""
        return [
            {"hart": hart_id, "id": m.id, "begin_cycle": m.begin_cycle, "end_cycle": m.end_cycle}
            for hart_id, counters in enumerate(self.harts)
            for m in counters.marks
        ]

    # ---- Cross-checks (metrics.md §3) --------------------------------------

    def check_consistency(self) -> list[str]:
        """Return the metrics.md §3 cross-checks that fail (empty = all hold).

        Call it after record_stop(), when `cycles` is final.

        Checks 8 (needs each instruction's base cycles) and 10 (needs two
        runs) are left to integration tests.
        """
        errors = []
        for hart_id, counters in enumerate(self.harts):
            errors += self._hart_errors(hart_id, counters)
        errors += self._bus_errors()
        return errors

    def _hart_errors(self, hart_id: int, h: HartStats) -> list[str]:
        errors = []
        accesses = h.hits + h.misses + h.upgrades
        # 1: only after exit (a stalled access is counted but not retired);
        # atomics wait for ISA-4 to say how many L1 accesses they make.
        if h.exit_cycle is not None and h.atomics == 0 and accesses != h.loads + h.stores:
            errors.append(f"1: hart {hart_id} hits + misses + upgrades != loads + stores")
        kinds = h.miss_cold + h.miss_capacity + h.miss_conflict + h.miss_coherence
        if kinds != h.misses:
            errors.append(f"2: hart {hart_id} miss kinds do not add up to misses")
        return errors

    def _bus_errors(self) -> list[str]:
        bus = self.bus
        errors = []
        if self.total("invalidations_received") != bus.invalidations_caused:
            errors.append("3: invalidations_received total != invalidations_caused")
        if self.total("writebacks_evict") != bus.tx_WriteBack:
            errors.append("4: writebacks_evict total != tx_WriteBack")
        requests = self.total("misses") + self.total("upgrades")
        if self._coherence_transactions() + self.pending_requests != requests:
            errors.append("5: BusRd + BusRdX + BusUpgr + pending != misses + upgrades")
        if bus.c2c_transfers > bus.tx_BusRd + bus.tx_BusRdX:
            errors.append("6: c2c_transfers > BusRd + BusRdX")
        if self.total("writebacks_snoop") > bus.c2c_transfers:
            errors.append("6: writebacks_snoop total > c2c_transfers")
        if bus.busy_cycles > self.cycles:
            errors.append("7: busy_cycles > cycles")
        if self.finished and self.total("stall_bus_cycles") != bus.busy_cycles:
            errors.append("9: finished but stall_bus_cycles total != busy_cycles")
        return errors
