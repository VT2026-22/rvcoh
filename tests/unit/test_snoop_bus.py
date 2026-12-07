"""Check the snooping bus: transactions, latencies, round-robin and snoop rules.

The tests play the Harts: they access an L1, queue the request, and call
select() / complete() in the order System.step() uses (docs/cache_and_bus.md
§3.1). MSI is the protocol; a few hand-written protocols break §3.6 on purpose.
"""

import copy

import pytest

from rvcoh.cache import HIT, Cache
from rvcoh.config import BusConfig, CacheConfig
from rvcoh.memory import DMEM_BASE, DataMemory
from rvcoh.protocols.msi import MSI
from rvcoh.snoop_bus import SnoopBus

GEOMETRIES = [(64, 16, 1), (256, 16, 2), (1024, 16, 2), (1024, 32, 4), (2048, 64, 8)]
DMEM_LATENCY = 20
C2C, UPGRADE = 5, 2


def make_bus(cores=2, geometry=(1024, 16, 2), protocol=None, jitter=0, seed=0):
    protocol = protocol or MSI()
    size, line_size, assoc = geometry
    config = CacheConfig(size=size, line_size=line_size, assoc=assoc)
    caches = [Cache(config, protocol) for _ in range(cores)]
    dmem = DataMemory(4096, DMEM_LATENCY)
    bus_config = BusConfig(c2c_latency=C2C, upgrade_latency=UPGRADE, latency_jitter=jitter)
    return SnoopBus(caches, dmem, protocol, bus_config, seed)


def serve(bus, hart, address, op, cycle, value=None):
    """One Hart access that needs the bus: queue, select, complete, access again."""
    cache = bus.caches[hart]
    assert cache.access(address, op, 4, value).kind != HIT
    request = bus.enqueue(hart, address, op)
    assert bus.select(cycle) is request
    assert bus.complete(request.ready_cycle - 1) is None  # every transaction takes >= 1 cycle
    assert bus.complete(request.ready_cycle) is request and request.done
    access = cache.access(address, op, 4, value)
    assert access.kind == HIT
    return request, access.value


# ---- Transactions and latencies (§3.4, §3.6, §3.7) ------------------------


@pytest.mark.parametrize("geometry", GEOMETRIES)
def test_read_miss_fills_from_dmem(geometry):
    bus = make_bus(geometry=geometry)
    bus.memory.write(DMEM_BASE + 4, 0x1234, 4)
    request, value = serve(bus, 0, DMEM_BASE + 4, "read", cycle=10)
    assert request.bus_tx == "BusRd" and request.supplier is None
    assert request.ready_cycle == 10 + DMEM_LATENCY
    assert value == 0x1234 and bus.caches[0].state_of(DMEM_BASE) == "S"


def test_bus_is_busy_until_the_latency_is_over():
    bus = make_bus()
    bus.caches[0].access(DMEM_BASE, "read", 4)
    request = bus.enqueue(0, DMEM_BASE, "read")
    bus.select(1)
    bus.caches[1].access(DMEM_BASE + 64, "read", 4)
    waiting = bus.enqueue(1, DMEM_BASE + 64, "read")
    for cycle in range(2, 1 + DMEM_LATENCY):
        assert bus.complete(cycle) is None and bus.select(cycle) is None
    assert bus.complete(1 + DMEM_LATENCY) is request
    assert bus.select(1 + DMEM_LATENCY) is waiting  # same cycle: no idle gap


def test_write_miss_takes_the_line_in_m():
    bus = make_bus()
    request, _ = serve(bus, 1, DMEM_BASE, "write", cycle=0, value=5)
    assert request.bus_tx == "BusRdX" and bus.caches[1].state_of(DMEM_BASE) == "M"
    assert bus.memory.read(DMEM_BASE, 4) == 0  # write-back cache: DMEM is stale


def test_write_to_shared_line_upgrades_and_invalidates_the_other_copy():
    bus = make_bus()
    bus.memory.write(DMEM_BASE, 7, 4)
    serve(bus, 0, DMEM_BASE, "read", cycle=0)
    serve(bus, 1, DMEM_BASE, "read", cycle=30)
    request, _ = serve(bus, 0, DMEM_BASE, "write", cycle=60, value=8)
    assert request.bus_tx == "BusUpgr" and request.ready_cycle == 60 + UPGRADE
    assert [cache.state_of(DMEM_BASE) for cache in bus.caches] == ["M", "I"]
    assert bus.caches[0].line_data(DMEM_BASE)[:4] == (8).to_bytes(4, "little")


def test_dirty_line_is_supplied_cache_to_cache_and_written_back_on_busrd():
    bus = make_bus()
    serve(bus, 0, DMEM_BASE + 8, "write", cycle=0, value=0xABCD)
    request, value = serve(bus, 1, DMEM_BASE + 8, "read", cycle=30)
    assert request.supplier == 0 and request.ready_cycle == 30 + C2C
    assert value == 0xABCD
    assert [cache.state_of(DMEM_BASE) for cache in bus.caches] == ["S", "S"]
    assert bus.memory.read(DMEM_BASE + 8, 4) == 0xABCD  # MSI: M -> S writes back


def test_busrdx_takes_a_dirty_line_without_updating_dmem():
    bus = make_bus()
    serve(bus, 0, DMEM_BASE, "write", cycle=0, value=3)
    request, value = serve(bus, 1, DMEM_BASE, "read", cycle=30)
    assert value == 3
    serve(bus, 0, DMEM_BASE, "write", cycle=40, value=4)  # 0: S -> M, 1: S -> I
    request, _ = serve(bus, 1, DMEM_BASE, "write", cycle=50, value=9)
    assert request.bus_tx == "BusRdX" and request.supplier == 0
    assert [cache.state_of(DMEM_BASE) for cache in bus.caches] == ["I", "M"]
    assert bus.memory.read(DMEM_BASE, 4) == 3  # still the value written back at cycle 30


@pytest.mark.parametrize("geometry", GEOMETRIES)
def test_dirty_victim_is_written_back_before_the_fill(geometry):
    bus = make_bus(geometry=geometry)
    cache = bus.caches[0]
    stride = cache.num_sets * cache.line_size  # same set, different tag
    for way in range(cache.assoc):
        serve(bus, 0, DMEM_BASE + way * stride, "write", cycle=100 * way, value=way + 1)
    request, _ = serve(bus, 0, DMEM_BASE + cache.assoc * stride, "read", cycle=1000)
    assert request.write_back
    assert request.ready_cycle == 1000 + DMEM_LATENCY + DMEM_LATENCY
    assert bus.memory.read(DMEM_BASE, 4) == 1  # the LRU victim was the first line


def test_clean_victim_is_dropped_without_a_write_back():
    bus = make_bus(geometry=(64, 16, 1))
    serve(bus, 0, DMEM_BASE, "read", cycle=0)
    request, _ = serve(bus, 0, DMEM_BASE + 64, "read", cycle=100)
    assert not request.write_back and request.ready_cycle == 100 + DMEM_LATENCY


# ---- Queue and round-robin (§3.5) ------------------------------------------


def queue_all(bus, harts, cycle_address=DMEM_BASE):
    for hart in harts:
        address = cycle_address + 256 * hart  # different lines, no snoop effects
        bus.caches[hart].access(address, "read", 4)
        bus.enqueue(hart, address, "read")


def test_round_robin_starts_at_hart_0_and_continues_after_the_last_one():
    bus = make_bus(cores=4)
    queue_all(bus, [3, 1, 2])
    order = []
    cycle = 0
    while (request := bus.select(cycle)) is not None:
        order.append(request.hart_id)
        cycle = request.ready_cycle
        bus.complete(cycle)
        if request.hart_id == 2:
            queue_all(bus, [0, 1], cycle_address=DMEM_BASE + 1024)
    assert order == [1, 2, 3, 0, 1]


def test_a_hart_has_at_most_one_request():
    bus = make_bus()
    bus.enqueue(0, DMEM_BASE, "read")
    with pytest.raises(RuntimeError, match="already has a bus request"):
        bus.enqueue(0, DMEM_BASE + 64, "read")


def test_cancelled_request_is_dropped():
    bus = make_bus()
    bus.enqueue(0, DMEM_BASE, "read").cancelled = True
    assert bus.select(0) is None and bus.queue == [None, None]


def test_transaction_is_decided_when_selected_not_when_queued():
    bus = make_bus()
    serve(bus, 0, DMEM_BASE, "read", cycle=0)
    serve(bus, 1, DMEM_BASE, "read", cycle=30)
    for hart in (0, 1):  # both write their S copy: both would send BusUpgr
        assert bus.caches[hart].access(DMEM_BASE, "write", 4, hart).bus_tx == "BusUpgr"
        bus.enqueue(hart, DMEM_BASE, "write")
    first = bus.select(60)
    bus.complete(first.ready_cycle)
    second = bus.select(first.ready_cycle)
    assert (first.bus_tx, second.bus_tx) == ("BusUpgr", "BusRdX")  # §3.5 table
    assert second.supplier == 0


def test_request_that_became_a_hit_while_waiting_is_an_error():
    bus = make_bus()
    serve(bus, 0, DMEM_BASE, "read", cycle=0)
    bus.enqueue(0, DMEM_BASE, "read")  # cannot happen: the line already hits
    with pytest.raises(RuntimeError, match="became a hit"):
        bus.select(30)


# ---- Snoop replies must follow §3.6 ------------------------------------------


class EveryoneSupplies:
    """Broken MSI: S also supplies data, so two caches may answer at once."""

    INVALID = "I"

    def on_cpu(self, state, op):
        return MSI().on_cpu(state, op)

    def on_fill(self, bus_tx, shared):
        return MSI().on_fill(bus_tx, shared)

    def on_snoop(self, state, bus_tx):
        if state == "I":
            return "I", False, False
        return ("S" if bus_tx == "BusRd" else "I"), True, False

    def on_evict(self, state):
        return state == "M"


class WritesBackSilently:
    """Broken MSI: S asks for a write-back without supplying data."""

    INVALID = "I"

    def on_cpu(self, state, op):
        return MSI().on_cpu(state, op)

    def on_fill(self, bus_tx, shared):
        return MSI().on_fill(bus_tx, shared)

    def on_snoop(self, state, bus_tx):
        if state == "S" and bus_tx == "BusRd":
            return "S", False, True
        return MSI().on_snoop(state, bus_tx)

    def on_evict(self, state):
        return state == "M"


def test_two_suppliers_are_an_error():
    bus = make_bus(cores=3, protocol=EveryoneSupplies())
    for hart in (0, 1):
        bus.caches[hart].fill(DMEM_BASE, 0, "S", bytes(16))
    bus.enqueue(2, DMEM_BASE, "read")
    with pytest.raises(RuntimeError, match="more than one cache supplied"):
        bus.select(0)


def test_supplying_data_for_busupgr_is_an_error():
    bus = make_bus(protocol=EveryoneSupplies())
    for hart in (0, 1):
        bus.caches[hart].fill(DMEM_BASE, 0, "S", bytes(16))
    bus.enqueue(0, DMEM_BASE, "write")
    with pytest.raises(RuntimeError, match="supplied data for BusUpgr"):
        bus.select(0)


def test_write_back_without_supplying_is_an_error():
    bus = make_bus(protocol=WritesBackSilently())
    bus.caches[0].fill(DMEM_BASE, 0, "S", bytes(16))
    bus.enqueue(1, DMEM_BASE, "read")
    with pytest.raises(RuntimeError, match="write back without supplying"):
        bus.select(0)


# ---- Latency jitter (D043) ---------------------------------------------------


def busy_cycles(jitter, seed, count=30):
    bus = make_bus(jitter=jitter, seed=seed, geometry=(64, 16, 1))
    cycles = []
    for n in range(count):
        request, _ = serve(bus, 0, DMEM_BASE + 64 * n, "read", cycle=1000 * n)
        cycles.append(request.ready_cycle - request.selected_cycle)
    return cycles


def test_no_jitter_means_exact_latency():
    assert set(busy_cycles(0, seed=1)) == {DMEM_LATENCY}


@pytest.mark.parametrize("jitter", [1, 5, 20])
def test_jitter_adds_one_draw_per_selection(jitter):
    cycles = busy_cycles(jitter, seed=2)
    assert all(DMEM_LATENCY <= c <= DMEM_LATENCY + jitter for c in cycles)
    assert len(set(cycles)) > 1
    assert cycles == busy_cycles(jitter, seed=2)


def test_other_seeds_give_other_delays():
    assert busy_cycles(10, seed=7) != busy_cycles(10, seed=8)


def test_zero_jitter_never_draws_from_the_generator():
    bus = make_bus(jitter=0, seed=123)
    state = bus.jitter_source.getstate()
    serve(bus, 0, DMEM_BASE, "read", cycle=1)
    assert bus.jitter_source.getstate() == state


def test_jitter_generator_is_private():
    import random

    random.seed(0)
    first = busy_cycles(10, seed=3)
    random.seed(999)
    assert busy_cycles(10, seed=3) == first


# ---- Debug read (platform.md PF-8) -------------------------------------------


def test_debug_read_prefers_own_l1_then_dirty_copy_then_dmem():
    bus = make_bus(cores=3)
    bus.memory.write(DMEM_BASE, 0x11, 4)
    serve(bus, 0, DMEM_BASE, "write", cycle=0, value=0x22)  # hart 0 holds M
    assert bus.debug_read_bytes(1, DMEM_BASE, 4) == (0x22).to_bytes(4, "little")
    assert bus.debug_read_bytes(None, DMEM_BASE, 1) == b"\x22"
    assert bus.debug_read_bytes(2, DMEM_BASE + 64, 2) == b"\0\0"  # nobody holds it: DMEM


def test_debug_read_changes_nothing():
    bus = make_bus()
    serve(bus, 0, DMEM_BASE, "write", cycle=0, value=0x33)
    before = (copy.deepcopy([c.sets for c in bus.caches]), copy.deepcopy(bus.caches[0].lru))
    bus.debug_read_bytes(1, DMEM_BASE, 16)
    after = (copy.deepcopy([c.sets for c in bus.caches]), copy.deepcopy(bus.caches[0].lru))
    assert before == after and bus.queue == [None, None] and bus.active is None


def test_debug_read_outside_dmem_is_rejected():
    bus = make_bus()
    with pytest.raises(IndexError):
        bus.debug_read_bytes(0, DMEM_BASE + 4096 - 2, 4)
