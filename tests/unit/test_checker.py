"""Check the invariant checker: shadow-memory values and per-cycle states.

Value tests play the Hart: they call record_store() / check_load() as the
hit path will in M4.1. State tests put lines straight into real caches with
allocate() + fill(), including illegal combinations a correct bus would
never produce, and expect the checker to catch them.

OwnedProtocol is a MOESI-shaped test double with unusual state names. It
has a dirty state that is not writable (like O), so passing tests also show
that checker.py derives "writable" and "dirty" from the protocol instead of
hard-coding state names.
"""

import copy

import pytest

from rvcoh.cache import Cache
from rvcoh.checker import Checker, CoherenceViolation
from rvcoh.config import CacheConfig
from rvcoh.memory import DMEM_BASE, DataMemory
from rvcoh.protocols.msi import MSI

GEOMETRIES = [  # (size, line_size, assoc)
    (64, 16, 1),
    (64, 16, 4),  # fully associative: one set
    (256, 16, 2),
    (1024, 16, 2),  # project default
    (1024, 32, 4),
    (2048, 64, 8),
]
DMEM_SIZE = 4096


class OwnedProtocol:
    """MOESI-shaped states: mine (writable, dirty), owned (dirty only), copy, none."""

    INVALID = "none"

    def on_cpu(self, state, op):
        if state == "mine" or (state in ("owned", "copy") and op == "read"):
            return state, None
        if state in ("owned", "copy"):
            return None, "BusUpgr"
        return None, "BusRd" if op == "read" else "BusRdX"

    def on_fill(self, bus_tx, shared):
        return "copy" if bus_tx == "BusRd" else "mine"

    def on_snoop(self, state, bus_tx):
        raise AssertionError("the checker must not snoop")

    def on_evict(self, state):
        return state in ("mine", "owned")


def make_system(protocol=None, cores=2, geometry=(1024, 16, 2)):
    """Build `cores` caches, a DMEM and a checker that watches them."""
    protocol = protocol or MSI()
    size, line_size, assoc = geometry
    config = CacheConfig(size=size, line_size=line_size, assoc=assoc)
    caches = [Cache(config, protocol) for _ in range(cores)]
    dmem = DataMemory(DMEM_SIZE)
    return caches, dmem, Checker(protocol, caches, dmem)


def put(cache, address, state):
    """Place a line in a cache in the given state, as a fill would."""
    way, _ = cache.allocate(address)
    cache.fill(address, way, state, bytes(cache.line_size))


def snapshot(caches, dmem):
    """Everything the checker must leave untouched."""
    sets = [copy.deepcopy(cache.sets) for cache in caches]
    lru = [copy.deepcopy(cache.lru) for cache in caches]
    return sets, lru, dmem.read_bytes(DMEM_BASE, DMEM_SIZE)


# ---- Data value: shadow memory -------------------------------------------


def test_shadow_starts_as_a_copy_of_loaded_dmem():
    dmem = DataMemory(DMEM_SIZE)
    dmem.write(DMEM_BASE + 8, 0x1234_5678, 4)
    checker = Checker(MSI(), [], dmem)
    checker.check_load(0, 0x100, DMEM_BASE + 8, 4, 0x1234_5678)
    checker.check_load(0, 0x100, DMEM_BASE + 12, 4, 0)

    dmem.write(DMEM_BASE + 8, 0, 4)  # later DMEM writes do not reach the shadow
    checker.check_load(0, 0x100, DMEM_BASE + 8, 4, 0x1234_5678)


def test_load_must_return_the_last_store():
    _, _, checker = make_system()
    checker.record_store(DMEM_BASE + 4, 4, 7)
    checker.check_load(1, 0x200, DMEM_BASE + 4, 4, 7)
    checker.record_store(DMEM_BASE + 4, 4, 9)
    with pytest.raises(CoherenceViolation, match="last write was 0x00000009"):
        checker.check_load(1, 0x200, DMEM_BASE + 4, 4, 7)


def test_load_error_names_hart_pc_address_and_values():
    _, _, checker = make_system()
    with pytest.raises(CoherenceViolation) as error:
        checker.check_load(3, 0x0000_0040, DMEM_BASE + 0x20, 2, 0xBEEF)
    message = str(error.value)
    for part in ("hart 3", "pc=0x00000040", "0x80000020", "0xbeef", "0x0000"):
        assert part in message


def test_shadow_works_byte_by_byte():
    _, _, checker = make_system()
    checker.record_store(DMEM_BASE, 4, 0x1122_3344)
    checker.record_store(DMEM_BASE + 1, 1, 0xAA)  # SB into the middle of the word
    checker.record_store(DMEM_BASE + 2, 2, 0xBBCC)  # SH over the upper half
    checker.check_load(0, 0, DMEM_BASE, 4, 0xBBCC_AA44)
    checker.check_load(0, 0, DMEM_BASE + 1, 1, 0xAA)


def test_store_keeps_only_the_low_bytes():
    _, _, checker = make_system()
    checker.record_store(DMEM_BASE, 1, 0x1FF)
    checker.record_store(DMEM_BASE + 4, 4, -1)
    checker.check_load(0, 0, DMEM_BASE, 2, 0x00FF)
    checker.check_load(0, 0, DMEM_BASE + 4, 4, 0xFFFF_FFFF)


@pytest.mark.parametrize("address", [DMEM_BASE - 1, DMEM_BASE + DMEM_SIZE - 2])
def test_access_outside_dmem_is_rejected(address):
    _, _, checker = make_system()
    with pytest.raises(IndexError):
        checker.record_store(address, 4, 0)
    with pytest.raises(IndexError):
        checker.check_load(0, 0, address, 4, 0)


# ---- Coherence state: legal combinations ---------------------------------


@pytest.mark.parametrize("geometry", GEOMETRIES)
def test_legal_msi_states_pass(geometry):
    caches, _, checker = make_system(cores=4, geometry=geometry)
    shared, owned = DMEM_BASE, DMEM_BASE + geometry[1]
    for cache in caches[:3]:
        put(cache, shared, "S")  # many readers
    put(caches[3], owned, "M")  # one writer, everyone else I
    checker.check_states(cycle=0)


@pytest.mark.parametrize("geometry", GEOMETRIES)
def test_writers_of_different_lines_do_not_conflict(geometry):
    caches, _, checker = make_system(cores=2, geometry=geometry)
    line_size = geometry[1]
    put(caches[0], DMEM_BASE, "M")
    put(caches[1], DMEM_BASE + line_size, "M")  # the neighbouring line
    checker.check_states(cycle=0)


def test_empty_caches_pass():
    _, _, checker = make_system(cores=8)
    checker.check_states(cycle=0)


def test_one_dirty_owner_with_clean_copies_passes():
    caches, _, checker = make_system(OwnedProtocol(), cores=3)
    put(caches[0], DMEM_BASE, "owned")  # like MOESI O + S + S
    put(caches[1], DMEM_BASE, "copy")
    put(caches[2], DMEM_BASE, "copy")
    checker.check_states(cycle=0)


# ---- Coherence state: violations -----------------------------------------


@pytest.mark.parametrize("geometry", GEOMETRIES)
def test_writer_with_a_reader_breaks_single_writer(geometry):
    caches, _, checker = make_system(cores=3, geometry=geometry)
    put(caches[0], DMEM_BASE, "S")
    put(caches[2], DMEM_BASE, "M")
    with pytest.raises(CoherenceViolation) as error:
        checker.check_states(cycle=17)
    message = str(error.value)
    for part in ("cycle 17", "Single-Writer", "0x80000000", "hart 0=S", "hart 2=M"):
        assert part in message


def test_two_writers_break_single_writer():
    caches, _, checker = make_system(cores=2)
    put(caches[0], DMEM_BASE + 0x40, "M")
    put(caches[1], DMEM_BASE + 0x44, "M")  # same line, different word
    with pytest.raises(CoherenceViolation, match="Single-Writer.*0x80000040"):
        checker.check_states(cycle=0)


def test_writable_state_found_without_state_names():
    caches, _, checker = make_system(OwnedProtocol(), cores=2)
    put(caches[0], DMEM_BASE, "mine")
    put(caches[1], DMEM_BASE, "copy")
    with pytest.raises(CoherenceViolation, match="Single-Writer"):
        checker.check_states(cycle=0)


def test_two_dirty_owners_break_single_owner():
    caches, _, checker = make_system(OwnedProtocol(), cores=2)
    put(caches[0], DMEM_BASE, "owned")  # dirty but not writable: Single-Writer holds
    put(caches[1], DMEM_BASE, "owned")
    with pytest.raises(CoherenceViolation, match="single owner"):
        checker.check_states(cycle=5)


# ---- The checker is not hardware: it changes nothing ----------------------


def test_checker_changes_no_cache_and_no_dmem():
    caches, dmem, checker = make_system(cores=2)
    put(caches[0], DMEM_BASE, "S")
    put(caches[1], DMEM_BASE, "S")
    put(caches[1], DMEM_BASE + 0x100, "M")
    before = snapshot(caches, dmem)

    checker.check_states(cycle=0)
    checker.record_store(DMEM_BASE, 4, 0xDEAD_BEEF)
    checker.check_load(0, 0, DMEM_BASE, 4, 0xDEAD_BEEF)

    assert snapshot(caches, dmem) == before


# ---- Line contents: every valid copy is the latest data (D080) --------------


@pytest.mark.parametrize("geometry", GEOMETRIES)
def test_stale_copy_breaks_line_contents(geometry):
    """A clean S copy whose bytes are old fails even if no load ever reads them."""
    caches, _, checker = make_system(cores=2, geometry=geometry)
    put(caches[0], DMEM_BASE, "S")
    put(caches[1], DMEM_BASE, "S")
    caches[1].sets[0][caches[1].find_way(DMEM_BASE)].data[3] = 0x7F
    with pytest.raises(CoherenceViolation) as error:
        checker.check_states(cycle=12)
    message = str(error.value)
    assert "cycle 12: line contents violated: hart 1" in message
    assert "0x80000000 in state S with byte 3 = 0x7f, but the last write was 0x00" in message


def test_line_written_by_a_store_matches_the_shadow():
    caches, _, checker = make_system(cores=1)
    put(caches[0], DMEM_BASE, "M")
    caches[0].sets[0][caches[0].find_way(DMEM_BASE)].data[4:8] = (0x1234).to_bytes(4, "little")
    checker.record_store(DMEM_BASE + 4, 4, 0x1234)  # the hit path does both
    checker.check_states(cycle=0)


def test_invalid_lines_are_not_compared():
    caches, _, checker = make_system(cores=1)
    way, _ = caches[0].allocate(DMEM_BASE)  # reserved, still INVALID
    caches[0].sets[0][way].data[0] = 0xFF
    checker.check_states(cycle=0)


def test_line_contents_use_no_state_names():
    """The check is the same for a protocol with unusual state names."""
    caches, _, checker = make_system(OwnedProtocol(), cores=2)
    put(caches[0], DMEM_BASE, "owned")
    put(caches[1], DMEM_BASE, "copy")
    checker.check_states(cycle=0)
    caches[1].sets[0][caches[1].find_way(DMEM_BASE)].data[0] = 1
    with pytest.raises(CoherenceViolation, match="hart 1 holds line 0x80000000 in state copy"):
        checker.check_states(cycle=1)
