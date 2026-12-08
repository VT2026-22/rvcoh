"""A live statistics snapshot must not double-count a partially completed bus request."""

from rvcoh.stats import Stats


def test_repeated_stop_and_resumed_completion_count_each_busy_cycle_once():
    stats = Stats(1)
    stats.record_queued(0, 1)
    stats.record_selected(0, 2)
    for cycle, busy in [(2, 0), (4, 2), (4, 2), (6, 4)]:
        stats.record_stop(cycle)
        assert stats.bus.busy_cycles == busy
        assert stats.harts[0].stall_bus_cycles == 0
    stats.record_completed(0, 7)
    stats.record_stop(7)
    assert stats.bus.busy_cycles == stats.harts[0].stall_bus_cycles == 5
    stats.record_queued(0, 8)
    stats.record_selected(0, 8)
    stats.record_stop(9)
    assert stats.bus.busy_cycles == 6
    stats.record_completed(0, 11)
    stats.record_stop(11)
    assert stats.bus.busy_cycles == stats.harts[0].stall_bus_cycles == 8
