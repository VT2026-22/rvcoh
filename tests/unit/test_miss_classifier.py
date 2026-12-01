"""Hand-built access sequences with known miss types (PLAN §7 item 7).

The tests play the L1 and the bus: they decide whether each access misses
(from the cache geometry written in each test) and report fills and
invalidations, exactly as the bus will in M4.1.
"""

import pytest

from rvcoh.config import CacheConfig
from rvcoh.memory import DMEM_BASE
from rvcoh.miss_classifier import (
    CAPACITY,
    COHERENCE,
    COLD,
    CONFLICT,
    MissClassifier,
    ShadowCache,
)

GEOMETRIES = [(64, 16, 1), (256, 16, 2), (1024, 16, 2), (1024, 32, 4), (2048, 64, 8)]


def make(size=1024, line_size=16, assoc=2):
    return MissClassifier(CacheConfig(size=size, line_size=line_size, assoc=assoc))


def miss(classifier, address):
    """A first access that misses, followed by the fill that resolves it."""
    kind = classifier.record_access(address, is_miss=True)
    classifier.record_fill(address)
    return kind


def lines(classifier, count, stride=None):
    stride = stride or classifier.line_size
    return [DMEM_BASE + n * stride for n in range(count)]


# ---- Shadow cache -------------------------------------------------------


def test_shadow_cache_is_fully_associative_lru():
    shadow = ShadowCache(2)
    shadow.access(10)
    shadow.access(20)
    shadow.access(10)  # 20 is now LRU
    shadow.access(30)
    assert shadow.lines == [10, 30]
    assert shadow.contains(10) and not shadow.contains(20)


@pytest.mark.parametrize(("size", "line_size", "assoc"), GEOMETRIES)
def test_shadow_cache_has_same_capacity_as_l1(size, line_size, assoc):
    classifier = make(size, line_size, assoc)
    assert classifier.shadow.num_lines == size // line_size


# ---- The four kinds -----------------------------------------------------


@pytest.mark.parametrize(("size", "line_size", "assoc"), GEOMETRIES)
def test_first_touch_of_every_line_is_cold(size, line_size, assoc):
    classifier = make(size, line_size, assoc)
    for address in lines(classifier, 3 * size // line_size):
        assert miss(classifier, address) == COLD


@pytest.mark.parametrize(("size", "line_size", "assoc"), GEOMETRIES)
def test_same_line_different_offsets_share_one_line(size, line_size, assoc):
    classifier = make(size, line_size, assoc)
    assert miss(classifier, DMEM_BASE) == COLD
    assert classifier.record_access(DMEM_BASE + line_size - 1, is_miss=False) is None
    assert classifier.shadow.lines == [DMEM_BASE]


@pytest.mark.parametrize("size", [64, 256, 1024])
def test_direct_mapped_ping_pong_is_conflict(size):
    """Two lines with the same index evict each other in a 1-way cache,
    but a fully associative cache of the same size holds both."""
    classifier = make(size, 16, 1)
    first, second = lines(classifier, 2, stride=size)
    assert [miss(classifier, first), miss(classifier, second)] == [COLD, COLD]
    for _ in range(3):
        assert miss(classifier, first) == CONFLICT
        assert miss(classifier, second) == CONFLICT


@pytest.mark.parametrize(("size", "line_size", "assoc"), GEOMETRIES)
def test_looping_over_more_lines_than_fit_is_capacity(size, line_size, assoc):
    """Cycling through capacity + 1 lines misses every time, even fully associative."""
    classifier = make(size, line_size, assoc)
    loop = lines(classifier, size // line_size + 1)
    assert {miss(classifier, address) for address in loop} == {COLD}
    assert {miss(classifier, address) for address in loop} == {CAPACITY}


def test_invalidated_line_misses_as_coherence():
    classifier = make()
    miss(classifier, DMEM_BASE)
    classifier.record_invalidate(DMEM_BASE + 4)  # any byte of the line
    assert miss(classifier, DMEM_BASE) == COHERENCE


def test_coherence_wins_over_capacity():
    """§3.9: an invalidated line later squeezed out is still coherence."""
    classifier = make(size=64, line_size=16, assoc=4)
    target, *others = lines(classifier, 5)
    miss(classifier, target)
    classifier.record_invalidate(target)
    for address in others:  # four more lines push target out of the shadow cache
        miss(classifier, address)
    assert not classifier.shadow.contains(target)
    assert miss(classifier, target) == COHERENCE


def test_refill_clears_the_invalidated_mark():
    classifier = make(size=64, line_size=16, assoc=4)
    target, *others = lines(classifier, 5)
    miss(classifier, target)
    classifier.record_invalidate(target)
    assert miss(classifier, target) == COHERENCE  # refilled here
    for address in others:
        miss(classifier, address)
    assert miss(classifier, target) == CAPACITY


def test_mark_stays_when_another_line_takes_the_way():
    """Only a refill of the same line removes it from the invalidated set."""
    classifier = make(size=64, line_size=16, assoc=1)
    target, rival = lines(classifier, 2, stride=64)
    miss(classifier, target)
    classifier.record_invalidate(target)
    miss(classifier, rival)  # rival fills the way target used to have
    assert miss(classifier, target) == COHERENCE


# ---- Hits and upgrades --------------------------------------------------


def test_hits_and_upgrades_return_none_but_refresh_the_shadow_cache():
    """A hit keeps a line MRU in the shadow cache, turning capacity into conflict.

    L1: 32 bytes, 16-byte lines, direct-mapped -> 2 sets; a and c share set 0,
    d is in set 1. The shadow cache holds 2 lines.
    """
    classifier = make(size=32, line_size=16, assoc=1)
    a, d, c = DMEM_BASE, DMEM_BASE + 16, DMEM_BASE + 32
    miss(classifier, a)
    miss(classifier, d)  # shadow: [a, d]
    assert classifier.record_access(a, is_miss=False) is None  # shadow: [d, a]
    miss(classifier, c)  # L1 evicts a (set 0); shadow drops d -> [a, c]
    assert miss(classifier, a) == CONFLICT  # without the hit's refresh: capacity
    assert miss(classifier, d) == CAPACITY


def test_invalidation_does_not_touch_the_shadow_cache():
    classifier = make()
    miss(classifier, DMEM_BASE)
    before = list(classifier.shadow.lines)
    classifier.record_invalidate(DMEM_BASE)
    assert classifier.shadow.lines == before


def test_kinds_add_up_to_misses():
    classifier = make(size=64, line_size=16, assoc=1)
    sequence = [(0, True), (64, True), (0, True), (0, False), (128, True), (64, True)]
    kinds = [classifier.record_access(DMEM_BASE + offset, m) for offset, m in sequence]
    for (offset, is_miss), kind in zip(sequence, kinds, strict=True):
        assert (kind is not None) == is_miss
        if is_miss:
            classifier.record_fill(DMEM_BASE + offset)
    assert sum(kind is not None for kind in kinds) == sum(m for _, m in sequence)
