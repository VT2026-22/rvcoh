"""Check address splitting, hits, fills, LRU victims, write-back and snoops.

The real protocols arrive in M4/M5, so these tests use ToyProtocol: an
MSI-shaped test double whose state names ("gone", "clean", "dirty") differ
from any real protocol. Passing tests therefore also show that cache.py
does not hard-code state names.
"""

import random

import pytest

from rvcoh.cache import HIT, MISS, UPGRADE, Cache
from rvcoh.config import CacheConfig, Config
from rvcoh.memory import DMEM_BASE

GEOMETRIES = [  # (size, line_size, assoc)
    (64, 16, 1),
    (64, 16, 4),  # fully associative: one set
    (256, 16, 2),
    (1024, 16, 2),  # project default
    (1024, 32, 4),
    (2048, 64, 8),
    (128, 4, 2),
]


class ToyProtocol:
    """MSI-shaped protocol with unusual state names, for tests only."""

    INVALID = "gone"

    def on_cpu(self, state, op):
        if state == "dirty" or (state == "clean" and op == "read"):
            return state, None
        if state == "clean":
            return None, "BusUpgr"
        return None, "BusRd" if op == "read" else "BusRdX"

    def on_fill(self, bus_tx, shared):
        return "clean" if bus_tx == "BusRd" else "dirty"

    def on_snoop(self, state, bus_tx):
        if state == "dirty":
            return ("clean" if bus_tx == "BusRd" else "gone"), True, bus_tx == "BusRd"
        if state == "clean" and bus_tx != "BusRd":
            return "gone", False, False
        return state, False, False

    def on_evict(self, state):
        return state == "dirty"


def make_cache(size=1024, line_size=16, assoc=2, *, replacement_policy=None):
    config = CacheConfig(size=size, line_size=line_size, assoc=assoc)
    return Cache(config, ToyProtocol(), replacement_policy=replacement_policy)


def bring_in(cache, address, op, data=None):
    """Complete a miss or upgrade without changing filled bytes."""
    bus_tx = cache.access(address, op, 4, 0).bus_tx
    way, eviction = cache.allocate(address)
    if bus_tx != "BusUpgr" and data is None:
        data = bytes(cache.line_size)
    cache.fill(address, way, cache.protocol.on_fill(bus_tx, False), data)
    value = int.from_bytes(cache.line_data(address)[:4], "little")
    assert cache.access(address, op, 4, value).kind == HIT
    return eviction


def same_set_addresses(cache, count, index=0):
    """Addresses of `count` different lines that all map to the same set."""
    stride = cache.num_sets * cache.line_size
    return [DMEM_BASE + index * cache.line_size + n * stride for n in range(count)]


class FIFO:
    """A student-style policy that records insertion order and hook timing."""

    def __init__(self):
        self.order = {}
        self.events = []

    def choose_victim(self, index, cycle):
        self.events.append(("choose", index, cycle))
        return self.order[index][0]

    def on_insert(self, index, way, cycle):
        self.events.append(("insert", index, way, cycle))
        self.order.setdefault(index, []).append(way)

    def on_access(self, index, way, cycle):
        self.events.append(("access", index, way, cycle))

    def on_remove(self, index, way, cycle):
        self.events.append(("remove", index, way, cycle))
        self.order[index].remove(way)


def test_fifo_hooks_follow_allocation_and_access_cycles():
    policy = FIFO()
    cache = make_cache(size=64, replacement_policy=policy)
    first, second, third = same_set_addresses(cache, 3, index=1)

    assert cache.access(first, "write", 4, 99, cycle=10).kind == MISS
    assert policy.events == []
    assert cache.allocate(first, cycle=12) == (0, None)
    cache.fill(first, 0, "dirty", bytes(16), cycle=12)
    assert cache.access(first, "write", 4, 99, cycle=32).kind == HIT
    assert cache.allocate(second, cycle=36) == (1, None)
    cache.fill(second, 1, "clean", bytes(16), cycle=36)
    assert cache.access(first, "read", 4, cycle=40).value == 99
    assert cache.debug_read(first, 4) == 99

    way, eviction = cache.allocate(third, cycle=43)
    assert way == 0  # FIFO still evicts first even after its recent hit.
    assert eviction.address == first and eviction.write_back
    assert eviction.data[:4] == b"\x63\x00\x00\x00"
    cache.fill(third, way, "clean", bytes(16), cycle=43)
    assert policy.events == [
        ("insert", 1, 0, 12),
        ("insert", 1, 1, 36),
        ("access", 1, 0, 40),
        ("choose", 1, 43),
        ("remove", 1, 0, 43),
        ("insert", 1, 0, 43),
    ]


@pytest.mark.parametrize("grant", ["upgrade", "resident-rdx", "invalidated-rdx"])
def test_upgrade_and_snoop_policy_events(grant):
    policy = FIFO()
    cache = make_cache(size=32, replacement_policy=policy)
    first, second, third = same_set_addresses(cache, 3)
    bring_in(cache, first, "read")
    bring_in(cache, second, "read")
    assert cache.access(first, "write", 4, 7, cycle=4).kind == UPGRADE
    replacement_events = [("access", 0, 0, 8)]
    if grant == "invalidated-rdx":
        cache.snoop(first, "BusRdX", cycle=5)
        replacement_events = [("remove", 0, 0, 5), ("insert", 0, 0, 6)]
    assert cache.allocate(first, cycle=6) == (0, None)
    data = None if grant == "upgrade" else bytes(16)
    cache.fill(first, 0, "dirty", data, cycle=6)
    assert cache.access(first, "write", 4, 7, cycle=8).kind == HIT
    assert cache.access(first, "read", 4, cycle=9).value == 7
    cache.snoop(first, "BusRd", cycle=9)
    cache.snoop(first, "BusRdX", cycle=10)
    cache.snoop(first, "BusRdX", cycle=11)
    assert cache.allocate(third, cycle=12) == (0, None)
    cache.fill(third, 0, "clean", bytes(16), cycle=12)
    assert policy.events == [
        ("insert", 0, 0, None),
        ("insert", 0, 1, None),
        *replacement_events,
        ("access", 0, 0, 9),
        ("remove", 0, 0, 10),
        ("insert", 0, 0, 12),
    ]


def test_invalid_policy_victim_leaves_resident_lines_in_place():
    policy = FIFO()
    cache = make_cache(size=32, replacement_policy=policy)
    first, second, third = same_set_addresses(cache, 3)
    bring_in(cache, first, "read")
    bring_in(cache, second, "read")
    policy.order[0][0] = -1
    with pytest.raises(ValueError, match="invalid way"):
        cache.allocate(third)
    assert cache.find_way(first) == 0
    assert cache.find_way(second) == 1


# ---- Address fields -----------------------------------------------------


def test_spec_example_address_split():
    cache = make_cache()
    assert (cache.num_sets, cache.offset_bits, cache.index_bits) == (32, 4, 5)
    assert cache.split(0x8000_0014) == (0x40_0000, 1, 0x4)


@pytest.mark.parametrize(("size", "line_size", "assoc"), GEOMETRIES)
def test_split_and_rebuild_are_inverse(size, line_size, assoc):
    cache = make_cache(size, line_size, assoc)
    assert cache.num_sets * line_size * assoc == size
    for address in range(DMEM_BASE, DMEM_BASE + 4 * size, 4):
        tag, index, offset = cache.split(address)
        assert 0 <= index < cache.num_sets and 0 <= offset < line_size
        assert cache.line_address(tag, index) + offset == address


def test_size_that_is_not_whole_sets_is_rejected():
    with pytest.raises(ValueError):
        make_cache(size=96, line_size=16, assoc=2)


@pytest.mark.parametrize("exponent", [0, 1])
def test_line_smaller_than_a_word_is_rejected(exponent):
    with pytest.raises(ValueError, match="line_size must be at least 4"):
        Config.from_mapping({"l1d": {"line_size": f"2^{exponent}"}})
    with pytest.raises(ValueError, match="line_size must be at least 4"):
        make_cache(line_size=2**exponent)


def test_minimum_line_size_supports_word_accesses():
    config = Config.from_mapping({"l1d": {"line_size": "2^2"}})
    cache = Cache(config.l1d, ToyProtocol())
    bring_in(cache, DMEM_BASE, "write")
    assert cache.access(DMEM_BASE, "write", 4, 0x12345678).kind == HIT
    assert cache.access(DMEM_BASE, "read", 4).value == 0x12345678


# ---- Hart side ----------------------------------------------------------


@pytest.mark.parametrize(("size", "line_size", "assoc"), GEOMETRIES)
def test_empty_cache_misses_without_changing_anything(size, line_size, assoc):
    cache = make_cache(size, line_size, assoc)
    lru_before = [list(order) for order in cache.lru]
    assert cache.access(DMEM_BASE, "read", 4).kind == MISS
    assert cache.access(DMEM_BASE, "read", 4).bus_tx == "BusRd"
    assert cache.access(DMEM_BASE, "write", 4, 7).bus_tx == "BusRdX"
    assert cache.lru == lru_before
    assert all(line.state == "gone" for ways in cache.sets for line in ways)


@pytest.mark.parametrize(("size", "line_size", "assoc"), GEOMETRIES)
def test_filled_line_hits_and_returns_its_bytes(size, line_size, assoc):
    cache = make_cache(size, line_size, assoc)
    data = bytes(range(1, line_size + 1))
    bring_in(cache, DMEM_BASE, "read", data)
    result = cache.access(DMEM_BASE, "read", 4)
    assert result.kind == HIT and result.bus_tx is None
    assert result.value == int.from_bytes(data[:4], "little")
    assert cache.state_of(DMEM_BASE) == "clean"


@pytest.mark.parametrize(("size", "value"), [(1, 0x1AB), (2, 0x1ABCD), (4, 0x1_2345_6789)])
def test_write_hit_stores_little_endian_and_truncates(size, value):
    cache = make_cache()
    bring_in(cache, DMEM_BASE, "write")
    assert cache.access(DMEM_BASE + 4, "write", size, value).kind == HIT
    expected = value & ((1 << (size * 8)) - 1)
    assert cache.access(DMEM_BASE + 4, "read", size).value == expected
    assert cache.line_data(DMEM_BASE)[4 : 4 + size] == expected.to_bytes(size, "little")


def test_write_to_clean_line_is_an_upgrade_and_keeps_data():
    cache = make_cache()
    data = bytes(range(16))
    bring_in(cache, DMEM_BASE, "read", data)
    result = cache.access(DMEM_BASE, "write", 4, 99)
    assert result.kind == UPGRADE and result.bus_tx == "BusUpgr"
    assert cache.line_data(DMEM_BASE) == data  # an upgrade changes nothing yet
    bring_in(cache, DMEM_BASE, "write")  # BusUpgr: no data, same way
    assert cache.state_of(DMEM_BASE) == "dirty"
    assert cache.line_data(DMEM_BASE) == data
    assert cache.access(DMEM_BASE, "write", 4, 99).kind == HIT


def test_access_crossing_a_line_is_rejected():
    cache = make_cache(size=128, line_size=4, assoc=2)
    with pytest.raises(ValueError, match="crosses"):
        cache.access(DMEM_BASE + 2, "read", 4)


@pytest.mark.parametrize(
    ("op", "size", "value", "error"),
    [
        ("write", 4, None, TypeError),
        ("write", 4, "1", TypeError),
        ("read", 0, None, ValueError),
        ("read", -1, None, ValueError),
        ("invalid", 4, 1, ValueError),
    ],
)
def test_rejected_access_preserves_line_and_lru_victim(op, size, value, error):
    cache = make_cache()
    first, second, incoming = same_set_addresses(cache, 3)
    data = bytes(range(cache.line_size))
    bring_in(cache, first, "write", data)
    bring_in(cache, second, "read")
    state = cache.state_of(first)

    with pytest.raises(error):
        cache.access(first, op, size, value)

    assert cache.state_of(first) == state
    assert cache.line_data(first) == data
    _, eviction = cache.allocate(incoming)
    assert eviction.address == first


@pytest.mark.parametrize("size", [0, -1])
def test_debug_read_rejects_nonpositive_size(size):
    cache = make_cache()
    bring_in(cache, DMEM_BASE, "read")
    with pytest.raises(ValueError, match="size must be positive"):
        cache.debug_read(DMEM_BASE, size)


def test_protocol_claiming_hit_on_absent_line_is_an_error():
    cache = make_cache()
    cache.protocol.on_cpu = lambda state, op: (state, None)
    with pytest.raises(RuntimeError):
        cache.access(DMEM_BASE, "read", 4)


# ---- Victims, LRU and write-back ----------------------------------------


@pytest.mark.parametrize("assoc", [1, 2, 4, 8])
def test_invalid_ways_are_used_lowest_first(assoc):
    cache = make_cache(size=16 * assoc * 4, line_size=16, assoc=assoc)
    for expected_way, address in enumerate(same_set_addresses(cache, assoc)):
        way, eviction = cache.allocate(address)
        assert (way, eviction) == (expected_way, None)
        cache.fill(address, way, "clean", bytes(16))


@pytest.mark.parametrize("assoc", [2, 4, 8])
def test_full_set_evicts_least_recently_used(assoc):
    cache = make_cache(size=16 * assoc * 4, line_size=16, assoc=assoc)
    addresses = same_set_addresses(cache, assoc + 1)
    for address in addresses[:assoc]:
        bring_in(cache, address, "read")
    cache.access(addresses[0], "read", 4)  # way 0 becomes MRU; way 1 is now LRU
    eviction = bring_in(cache, addresses[assoc], "read")
    assert eviction.address == addresses[1]
    assert cache.find_way(addresses[1]) is None
    assert cache.find_way(addresses[0]) == 0


def test_direct_mapped_lines_with_same_index_evict_each_other():
    cache = make_cache(size=64, line_size=16, assoc=1)
    first, second = same_set_addresses(cache, 2)
    bring_in(cache, first, "read")
    assert bring_in(cache, second, "read").address == first
    assert cache.access(first, "read", 4).kind == MISS


def test_dirty_victim_is_written_back_and_clean_victim_is_dropped():
    cache = make_cache(size=64, line_size=16, assoc=1)
    first, second, third = same_set_addresses(cache, 3)
    bring_in(cache, first, "write")
    cache.access(first + 8, "write", 4, 0xCAFE)
    dirty = bring_in(cache, second, "read")
    assert dirty.write_back and dirty.address == first
    assert dirty.data[8:12] == (0xCAFE).to_bytes(4, "little")
    clean = bring_in(cache, third, "read")
    assert clean.address == second and not clean.write_back


def test_invalidated_way_is_reused_before_lru_victim():
    cache = make_cache(size=128, line_size=16, assoc=2)
    first, second, third = same_set_addresses(cache, 3)
    bring_in(cache, first, "read")
    bring_in(cache, second, "read")  # way 1 is MRU, way 0 is LRU
    cache.snoop(second, "BusRdX")  # way 1 becomes INVALID
    assert cache.allocate(third) == (1, None)


def test_fill_rules():
    cache = make_cache()
    way, _ = cache.allocate(DMEM_BASE)
    with pytest.raises(ValueError):
        cache.fill(DMEM_BASE, way, "clean", bytes(8))
    with pytest.raises(ValueError):
        cache.fill(DMEM_BASE, way, "dirty", None)  # no data and not present


def test_fill_rejects_overwriting_a_dirty_victim():
    policy = FIFO()
    cache = make_cache(size=16, assoc=1, replacement_policy=policy)
    resident, incoming = same_set_addresses(cache, 2)
    data = bytes(range(16))
    bring_in(cache, resident, "write", data)

    with pytest.raises(ValueError, match="allocate must evict"):
        cache.fill(incoming, 0, "clean", bytes(16))

    assert policy.events == [("insert", 0, 0, None)]
    assert cache.find_way(incoming) is None
    _, eviction = cache.allocate(incoming)
    assert eviction.address == resident and eviction.write_back and eviction.data == data


# ---- Snoop and debug read -----------------------------------------------


def test_snoop_on_absent_line_does_nothing():
    reply = make_cache().snoop(DMEM_BASE, "BusRdX")
    assert (reply.supply_data, reply.write_back, reply.data) == (False, False, None)


def test_snoop_on_dirty_line_supplies_data_and_keeps_lru():
    cache = make_cache(size=128, line_size=16, assoc=2)
    first, second = same_set_addresses(cache, 2)
    bring_in(cache, first, "write")
    cache.access(first, "write", 4, 1234)
    bring_in(cache, second, "read")
    lru_before = list(cache.lru[0])
    reply = cache.snoop(first, "BusRd")
    assert reply.supply_data and reply.write_back
    assert reply.data[:4] == (1234).to_bytes(4, "little")
    assert cache.state_of(first) == "clean"
    assert cache.lru[0] == lru_before
    assert cache.snoop(first, "BusRdX").supply_data is False
    assert cache.state_of(first) == "gone" and cache.find_way(first) is None


def test_debug_read_has_no_side_effects():
    cache = make_cache(size=128, line_size=16, assoc=2)
    first, second = same_set_addresses(cache, 2)
    bring_in(cache, first, "read", bytes(range(16)))
    bring_in(cache, second, "read")
    lru_before, state_before = list(cache.lru[0]), cache.state_of(first)
    assert cache.debug_read(first + 4, 4) == int.from_bytes(bytes(range(4, 8)), "little")
    assert cache.lru[0] == lru_before and cache.state_of(first) == state_before
    assert cache.debug_read(DMEM_BASE + 4096, 4) is None


# ---- Whole-cache check against a flat memory ----------------------------


@pytest.mark.parametrize(("size", "line_size", "assoc"), GEOMETRIES)
def test_random_accesses_match_a_flat_memory(size, line_size, assoc):
    """Run one Hart's loads/stores through the cache and a plain bytearray.

    The test plays the bus: on a miss it writes back the victim and fills
    from `dmem`. Every load must match the reference, and after flushing,
    DMEM must equal the reference too.
    """
    cache = make_cache(size, line_size, assoc)
    span = 4 * size  # four times the cache, so lines are evicted often
    dmem, reference = bytearray(span), bytearray(span)
    rng = random.Random(size * 31 + line_size * 7 + assoc)
    for _ in range(3000):
        access_size = rng.choice([s for s in (1, 2, 4) if s <= line_size])
        offset = rng.randrange(0, span, access_size)
        op = rng.choice(["read", "write"])
        value = rng.getrandbits(32)
        address = DMEM_BASE + offset
        result = cache.access(address, op, access_size, value)
        if result.kind != HIT:
            way, eviction = cache.allocate(address)
            if eviction and eviction.write_back:
                start = eviction.address - DMEM_BASE
                dmem[start : start + line_size] = eviction.data
            start = cache.line_address(*cache.split(address)[:2]) - DMEM_BASE
            data = None if result.bus_tx == "BusUpgr" else bytes(dmem[start : start + line_size])
            cache.fill(address, way, cache.protocol.on_fill(result.bus_tx, False), data)
            result = cache.access(address, op, access_size, value)
            assert result.kind == HIT
        if op == "write":
            mask = (1 << (access_size * 8)) - 1
            reference[offset : offset + access_size] = (value & mask).to_bytes(
                access_size, "little"
            )
        else:
            expected = int.from_bytes(reference[offset : offset + access_size], "little")
            assert result.value == expected
    for index, ways in enumerate(cache.sets):
        for line in ways:
            if cache.protocol.on_evict(line.state):
                start = cache.line_address(line.tag, index) - DMEM_BASE
                dmem[start : start + line_size] = line.data
    assert dmem == reference
