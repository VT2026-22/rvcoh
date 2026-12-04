"""Stats counters, timing split and the metrics.md §3 cross-checks.

The tests play the System: they call the record_*() methods in the order
docs/cache_and_bus.md §3.1 will call them once Stats is wired in (M4.1).
"""

import pytest

from rvcoh.stats import HART_TOTALS, HartStats, Stats


def miss_round_trip(stats, hart, queued, selected, completed, bus_tx="BusRd"):
    """One miss: first access, queue, select, transaction, completion."""
    stats.record_access(hart, "miss", "cold")
    stats.record_queued(hart, queued)
    stats.record_selected(hart, selected)
    stats.record_transaction(hart, bus_tx)
    stats.record_completed(hart, completed)


def two_hart_run():
    """Hand-built MSI run (DMEM latency 20, one cycle per instruction).

    c1  hart 0 lw miss, hart 1 sw miss; bus picks hart 0's BusRd (busy to c21)
    c21 hart 0 completes its load; bus picks hart 1's BusRdX, which
        invalidates hart 0's S copy (busy to c41)
    c22 hart 0 exits
    c41 hart 1 completes its store
    c42 hart 1 exits; simulation stops
    """
    stats = Stats(num_harts=2)
    stats.record_access(0, "miss", "cold")
    stats.record_queued(0, 1)
    stats.record_access(1, "miss", "cold")
    stats.record_queued(1, 1)
    stats.record_selected(0, 1)
    stats.record_transaction(0, "BusRd")
    stats.record_completed(0, 21)
    stats.record_retire(0, "load")
    stats.record_selected(1, 21)
    stats.record_transaction(1, "BusRdX")
    stats.record_snoop(0, invalidated=True, supplied=False, wrote_back=False)
    stats.record_retire(0, "other")
    stats.record_exit(0, 22, 0)
    stats.record_completed(1, 41)
    stats.record_retire(1, "store")
    stats.record_retire(1, "other")
    stats.record_exit(1, 42, 0)
    stats.record_stop(42)
    return stats


# ---- Construction ---------------------------------------------------------


@pytest.mark.parametrize("num_harts", [1, 2, 4, 8])
def test_one_counter_set_per_hart(num_harts):
    stats = Stats(num_harts)
    assert len(stats.harts) == num_harts
    assert stats.cycles == 0
    assert stats.pending_requests == 0
    assert stats.check_consistency() == []


def test_needs_at_least_one_hart():
    with pytest.raises(ValueError):
        Stats(0)


# ---- First L1 access (§3.3, §3.9) ----------------------------------------


def test_access_results_are_counted_separately():
    stats = Stats(1)
    for result in ["hit", "hit", "upgrade"]:
        stats.record_access(0, result)
    for kind in ["cold", "cold", "capacity", "conflict", "coherence"]:
        stats.record_access(0, "miss", kind)
    h = stats.harts[0]
    assert (h.hits, h.upgrades, h.misses) == (2, 1, 5)
    assert (h.miss_cold, h.miss_capacity, h.miss_conflict, h.miss_coherence) == (2, 1, 1, 1)


@pytest.mark.parametrize(
    "result, kind",
    [
        ("hit", "cold"),
        ("upgrade", "coherence"),
        ("miss", None),
        ("miss", "sharing"),
        ("load", None),
    ],
)
def test_access_rejects_bad_combinations(result, kind):
    with pytest.raises(ValueError):
        Stats(1).record_access(0, result, kind)


# ---- Retired instructions --------------------------------------------------


def test_retire_counts_instruction_kinds():
    stats = Stats(1)
    for kind in ["load", "load", "store", "atomic", "other", "other"]:
        stats.record_retire(0, kind)
    stats.record_retire(0, "atomic", sc_failed=True)
    h = stats.harts[0]
    assert (h.instructions, h.loads, h.stores, h.atomics, h.sc_failures) == (7, 2, 1, 2, 1)


@pytest.mark.parametrize("kind, sc_failed", [("branch", False), ("store", True)])
def test_retire_rejects_bad_input(kind, sc_failed):
    with pytest.raises(ValueError):
        Stats(1).record_retire(0, kind, sc_failed=sc_failed)


def test_exit_is_recorded_once():
    stats = Stats(1)
    stats.record_exit(0, 17, 3)
    assert (stats.harts[0].exit_cycle, stats.harts[0].exit_code) == (17, 3)
    with pytest.raises(ValueError):
        stats.record_exit(0, 18, 0)


# ---- Stall split (MET-4) ---------------------------------------------------


@pytest.mark.parametrize("selected, queue_stall", [(10, 0), (15, 5)])
def test_stall_split_matches_met4_example(selected, queue_stall):
    """metrics.md MET-4: queued c10, done 20 cycles after being selected."""
    stats = Stats(1)
    miss_round_trip(stats, 0, queued=10, selected=selected, completed=selected + 20)
    assert stats.harts[0].stall_queue_cycles == queue_stall
    assert stats.harts[0].stall_bus_cycles == 20
    assert stats.bus.busy_cycles == 20


def test_writeback_and_fill_are_two_transactions_in_one_selection():
    """§3.4: a dirty victim adds a WriteBack but the bus is busy once."""
    stats = Stats(1)
    stats.record_access(0, "miss", "capacity")
    stats.record_queued(0, 5)
    stats.record_selected(0, 5)
    stats.record_transaction(0, "WriteBack")
    stats.record_transaction(0, "BusRd")
    stats.record_completed(0, 45)
    assert (stats.bus.tx_WriteBack, stats.bus.tx_BusRd) == (1, 1)
    assert stats.harts[0].writebacks_evict == 1
    assert stats.bus.busy_cycles == stats.harts[0].stall_bus_cycles == 40


def test_upgrade_that_becomes_busrdx_counts_on_both_levels():
    """§3.5: an upgrade at the cache level, a BusRdX at the bus level."""
    stats = Stats(1)
    stats.record_access(0, "upgrade")
    stats.record_queued(0, 3)
    stats.record_selected(0, 9)
    stats.record_transaction(0, "BusRdX")
    stats.record_completed(0, 29)
    stats.record_stop(29)
    assert (stats.harts[0].upgrades, stats.harts[0].misses) == (1, 0)
    assert (stats.bus.tx_BusUpgr, stats.bus.tx_BusRdX) == (0, 1)
    assert stats.check_consistency() == []


@pytest.mark.parametrize(
    "steps",
    [
        ["select"],
        ["complete"],
        ["queue", "queue"],
        ["queue", "select", "select"],
        ["queue", "complete"],
    ],
)
def test_request_steps_must_come_in_order(steps):
    stats = Stats(1)
    actions = {
        "queue": lambda: stats.record_queued(0, 1),
        "select": lambda: stats.record_selected(0, 1),
        "complete": lambda: stats.record_completed(0, 2),
    }
    with pytest.raises(ValueError):
        for step in steps:
            actions[step]()


def test_unknown_transaction_is_rejected():
    with pytest.raises(ValueError):
        Stats(1).record_transaction(0, "BusRdOwn")


# ---- Snoops (MET-2, MET-3) -------------------------------------------------


def test_snoop_counts_invalidation_supply_and_write_back():
    stats = Stats(3)
    stats.record_snoop(1, invalidated=True, supplied=True, wrote_back=True)
    stats.record_snoop(2, invalidated=True, supplied=False, wrote_back=False)
    assert [h.invalidations_received for h in stats.harts] == [0, 1, 1]
    assert stats.bus.invalidations_caused == 2
    assert stats.bus.c2c_transfers == 1
    assert [h.writebacks_snoop for h in stats.harts] == [0, 1, 0]


def test_supply_without_write_back_is_not_a_snoop_write_back():
    stats = Stats(2)
    stats.record_snoop(1, invalidated=True, supplied=True, wrote_back=False)
    assert stats.bus.c2c_transfers == 1
    assert stats.harts[1].writebacks_snoop == 0


def test_write_back_without_supply_is_rejected():
    with pytest.raises(ValueError):
        Stats(2).record_snoop(1, invalidated=False, supplied=False, wrote_back=True)


# ---- Stopping (MET-9) ------------------------------------------------------


def test_stop_counts_only_elapsed_part_of_transaction_on_the_bus():
    stats = Stats(2)
    stats.record_access(0, "miss", "cold")
    stats.record_queued(0, 4)
    stats.record_selected(0, 4)
    stats.record_transaction(0, "BusRd")
    stats.record_access(1, "miss", "cold")
    stats.record_queued(1, 6)
    stats.record_stop(10)  # the BusRd would finish at c24
    assert stats.bus.busy_cycles == 6
    assert stats.harts[0].stall_bus_cycles == 0
    assert stats.pending_requests == 1  # hart 1 was never selected
    assert not stats.finished
    assert stats.check_consistency() == []


@pytest.mark.parametrize(
    "codes, finished",
    [([0, 0], True), ([0, 1], False), ([0, None], False), ([None, None], False)],
)
def test_finished_needs_every_hart_to_exit_with_zero(codes, finished):
    stats = Stats(2)
    for hart, code in enumerate(codes):
        if code is not None:
            stats.record_exit(hart, 10, code)
    assert stats.finished == finished


# ---- Derived metrics and rows (MET-5, MET-6) --------------------------------


def test_derived_metrics_are_empty_without_a_denominator():
    stats = Stats(2)
    assert stats.bus_utilization is None
    assert stats.tx_per_instruction_all is None
    assert stats.tx_per_instruction_coherence is None


def test_derived_metrics():
    stats = Stats(1)
    stats.record_access(0, "miss", "capacity")
    stats.record_queued(0, 0)
    stats.record_selected(0, 0)
    stats.record_transaction(0, "WriteBack")
    stats.record_transaction(0, "BusRd")
    stats.record_completed(0, 40)
    for _ in range(4):
        stats.record_retire(0, "other")
    stats.record_stop(80)
    assert stats.bus_utilization == 0.5
    assert stats.tx_per_instruction_all == 0.5
    assert stats.tx_per_instruction_coherence == 0.25


def test_to_dict_has_system_bus_derived_and_total_columns():
    row = two_hart_run().to_dict()
    assert row["cycles"] == 42
    assert row["finished"] is True
    assert (row["tx_BusRd"], row["tx_BusRdX"], row["busy_cycles"]) == (1, 1, 40)
    assert row["bus_utilization"] == 40 / 42
    assert row["total.instructions"] == 4
    assert row["total.stall_queue_cycles"] == 20
    assert {"total." + name for name in HART_TOTALS} <= row.keys()


def test_hart_totals_name_every_counter():
    counters = set(HartStats.__dataclass_fields__) - {"exit_cycle", "exit_code", "marks"}
    assert set(HART_TOTALS) == counters


def test_hart_rows_have_one_row_per_hart_without_marks():
    rows = two_hart_run().hart_rows()
    assert [row["hart"] for row in rows] == [0, 1]
    assert "marks" not in rows[0]
    assert (rows[0]["exit_cycle"], rows[1]["exit_cycle"]) == (22, 42)
    assert (rows[1]["stall_queue_cycles"], rows[1]["stall_bus_cycles"]) == (20, 20)


def test_marks_pair_begin_with_end():
    stats = Stats(2)
    stats.record_mark_begin(1, 7, 100)
    stats.record_mark_begin(1, 8, 105)
    stats.record_mark_end(1, 7, 130)
    stats.record_mark_end(1, 8, 131)
    assert stats.mark_rows() == [
        {"hart": 1, "id": 7, "begin_cycle": 100, "end_cycle": 130},
        {"hart": 1, "id": 8, "begin_cycle": 105, "end_cycle": 131},
    ]


def test_unmatched_marks_are_rejected():
    stats = Stats(1)
    with pytest.raises(ValueError):
        stats.record_mark_end(0, 1, 5)
    stats.record_mark_begin(0, 1, 5)
    with pytest.raises(ValueError):
        stats.record_mark_begin(0, 1, 6)


# ---- Cross-checks (metrics.md §3) ------------------------------------------


def test_hand_built_run_passes_every_cross_check():
    stats = two_hart_run()
    assert stats.check_consistency() == []
    assert stats.total("stall_bus_cycles") == stats.bus.busy_cycles  # check 9


def break_access_count(stats):
    stats.harts[0].hits += 1


def break_miss_kinds(stats):
    stats.harts[1].miss_cold += 1


def break_invalidations(stats):
    stats.bus.invalidations_caused += 1


def break_writebacks(stats):
    stats.bus.tx_WriteBack += 1


def break_requests(stats):
    stats.bus.tx_BusUpgr += 1


def break_c2c(stats):
    stats.bus.c2c_transfers = 5


def break_snoop_writebacks(stats):
    stats.harts[0].writebacks_snoop += 1


def break_busy_cycles(stats):
    stats.bus.busy_cycles = stats.cycles + 1


def break_stall_bus(stats):
    stats.harts[0].stall_bus_cycles += 1


@pytest.mark.parametrize(
    "corrupt, check",
    [
        (break_access_count, "1:"),
        (break_miss_kinds, "2:"),
        (break_invalidations, "3:"),
        (break_writebacks, "4:"),
        (break_requests, "5:"),
        (break_c2c, "6:"),
        (break_snoop_writebacks, "6:"),
        (break_busy_cycles, "7:"),
        (break_stall_bus, "9:"),
    ],
)
def test_each_cross_check_catches_a_broken_counter(corrupt, check):
    stats = two_hart_run()
    corrupt(stats)
    errors = stats.check_consistency()
    assert any(error.startswith(check) for error in errors), errors


def test_access_count_check_waits_for_exit():
    """A stalled access is counted at once but retires only later."""
    stats = Stats(1)
    stats.record_access(0, "miss", "cold")
    stats.record_queued(0, 1)
    stats.record_stop(5)
    assert stats.check_consistency() == []
