"""One private L1 data cache with pluggable replacement and write-back storage.

Each Hart owns one Cache. An address is cut into tag | index | offset
(docs/cache_and_bus.md §2); the index picks a set, and the tag is compared
against every way of that set. Each way holds one CacheLine: a tag, a
coherence state and line_size bytes of data.

The cache never interprets a coherence state by name. It only knows the
protocol's INVALID constant and asks the protocol object (MSI / MESI / MOESI,
docs/protocols/) through on_cpu, on_snoop and on_evict:

- the Hart calls access() for loads and stores (hit / upgrade / miss);
- the bus calls allocate(), fill() and snoop() while it runs a transaction.

The cache never touches DMEM itself: write-backs and fill data are handed
to and from the bus.
"""

from dataclasses import dataclass

from rvcoh.config import CacheConfig
from rvcoh.replacement import LRU, ReplacementPolicy

HIT = "hit"  # line present and the protocol allows the access without the bus
UPGRADE = "upgrade"  # line present, but the protocol needs a bus transaction
MISS = "miss"  # line not present (tag differs or the state is INVALID)


@dataclass
class CacheLine:
    """One way of one set: which line it holds, its state and its bytes."""

    tag: int
    state: str
    data: bytearray
    pending_insert: bool = False  # insertion already counted the first successful access


@dataclass(frozen=True)
class AccessResult:
    """What happened when the Hart accessed the cache."""

    kind: str  # HIT, UPGRADE or MISS
    bus_tx: str | None = None  # transaction to queue on the bus; None on a hit
    value: int | None = None  # loaded value on a read hit


@dataclass(frozen=True)
class Eviction:
    """A victim line that left the cache to make room for a new one."""

    address: int  # first byte address of the victim line
    data: bytes  # victim bytes, written to DMEM when write_back is True
    write_back: bool  # True for dirty lines (the protocol's on_evict)


@dataclass(frozen=True)
class SnoopReply:
    """This cache's answer to another cache's bus transaction."""

    supply_data: bool  # this cache provides the line's data
    write_back: bool  # this cache's dirty data must also go to DMEM
    data: bytes | None  # line bytes when supplying, otherwise None


class Cache:
    """A set-associative, write-back, write-allocate L1 data cache."""

    def __init__(
        self, config: CacheConfig, protocol, *, replacement_policy: ReplacementPolicy | None = None
    ):
        config.validate()
        num_sets = config.size // (config.line_size * config.assoc)
        self.protocol = protocol  # MSI / MESI / MOESI object that owns state meanings
        self.line_size = config.line_size
        self.assoc = config.assoc
        self.num_sets = num_sets
        self.offset_bits = config.line_size.bit_length() - 1
        self.index_bits = self.num_sets.bit_length() - 1
        self.sets = [
            [CacheLine(0, protocol.INVALID, bytearray(self.line_size)) for _ in range(self.assoc)]
            for _ in range(self.num_sets)
        ]
        self.replacement_policy = (
            LRU(self.num_sets, self.assoc) if replacement_policy is None else replacement_policy
        )

    @property
    def lru(self) -> list[list[int]]:
        """Expose LRU-to-MRU order. Check the policy type before reading it."""
        if not isinstance(self.replacement_policy, LRU):
            raise AttributeError("this cache does not use LRU")
        return self.replacement_policy.order

    # ---- Address fields -------------------------------------------------

    def split(self, address: int) -> tuple[int, int, int]:
        """Cut an address into (tag, index, offset)."""
        offset = address & (self.line_size - 1)
        index = (address >> self.offset_bits) & (self.num_sets - 1)
        tag = address >> (self.offset_bits + self.index_bits)
        return tag, index, offset

    def line_address(self, tag: int, index: int) -> int:
        """Rebuild the first byte address of a line from its tag and index."""
        return (tag << (self.offset_bits + self.index_bits)) | (index << self.offset_bits)

    def find_way(self, address: int) -> int | None:
        """Return the way holding this address, or None if the line is not present."""
        tag, index, _ = self.split(address)
        for way, line in enumerate(self.sets[index]):
            if line.tag == tag and line.state != self.protocol.INVALID:
                return way
        return None

    def state_of(self, address: int) -> str:
        """Return the line's state, or INVALID when the line is not present."""
        way = self.find_way(address)
        if way is None:
            return self.protocol.INVALID
        _, index, _ = self.split(address)
        return self.sets[index][way].state

    # ---- Hart side ------------------------------------------------------

    def access(
        self,
        address: int,
        op: str,
        size: int,
        value: int | None = None,
        *,
        cycle: int | None = None,
    ) -> AccessResult:
        """Load (op="read") or store (op="write") through the cache.

        A hit completes the access. The first hit after insertion uses the
        insertion as its replacement event. A miss or upgrade returns the bus
        transaction to queue.
        """
        self._check_inside_line(address, size)
        if op not in ("read", "write"):
            raise ValueError('cache operation must be "read" or "write"')
        if op == "write" and type(value) is not int:
            raise TypeError("cache write value must be an integer")
        way = self.find_way(address)
        state = self.protocol.INVALID if way is None else self._line(address, way).state
        new_state, bus_tx = self.protocol.on_cpu(state, op)
        if bus_tx is not None:
            return AccessResult(MISS if way is None else UPGRADE, bus_tx)
        if way is None:
            raise RuntimeError(f"protocol reported a hit on an absent line at 0x{address:08x}")

        line = self._line(address, way)
        line.state = new_state
        _, index, offset = self.split(address)
        result = self._read_write_line(line, offset, op, size, value)
        if line.pending_insert:
            line.pending_insert = False
        else:
            self.replacement_policy.on_access(index, way, cycle)
        return result

    def _read_write_line(
        self, line: CacheLine, offset: int, op: str, size: int, value: int | None
    ) -> AccessResult:
        """Read or write the requested bytes on a hit."""
        if op == "read":
            loaded = int.from_bytes(line.data[offset : offset + size], "little")
            return AccessResult(HIT, value=loaded)
        mask = (1 << (size * 8)) - 1
        line.data[offset : offset + size] = (value & mask).to_bytes(size, "little")
        return AccessResult(HIT)

    def debug_read(self, address: int, size: int) -> int | None:
        """Read a present line for the UI without changing metadata, state or data.

        Returns None when the line is not present; the caller then decides
        where else to look (platform.md PF-8).
        """
        self._check_inside_line(address, size)
        way = self.find_way(address)
        if way is None:
            return None
        _, _, offset = self.split(address)
        return int.from_bytes(self._line(address, way).data[offset : offset + size], "little")

    # ---- Bus side: the requesting cache ---------------------------------

    def allocate(self, address: int, *, cycle: int | None = None) -> tuple[int, Eviction | None]:
        """Pick the way that will hold this line (§3.7).

        A present line keeps its way. Otherwise the victim is the lowest
        INVALID way, or else the policy's choice; a valid victim is evicted and
        returned so the bus can write it back when needed.
        """
        way = self.find_way(address)
        if way is not None:
            return way, None
        _, index, _ = self.split(address)
        way = self._choose_victim(index, cycle)
        return way, self._evict(index, way, cycle)

    def fill(
        self, address: int, way: int, state: str, data: bytes | None, *, cycle: int | None = None
    ) -> None:
        """Install the line in a way chosen by allocate() and notify the policy.

        data is None for a transaction that carries no data (BusUpgr): the
        line keeps its bytes and only its state changes.
        """
        tag, index, _ = self.split(address)
        line = self.sets[index][way]
        was_valid = line.state != self.protocol.INVALID
        same_line = was_valid and line.tag == tag
        if was_valid and not same_line:
            raise ValueError("allocate must evict the resident line before fill")
        if data is not None:
            if len(data) != self.line_size:
                raise ValueError(f"fill data must be {self.line_size} bytes")
            line.data[:] = data
        elif not same_line:
            raise ValueError("a fill without data needs the line to be present already")
        line.tag = tag
        line.state = state
        is_valid = state != self.protocol.INVALID
        if was_valid and not is_valid:
            self._remove_from_policy(index, way, cycle)
        if is_valid and not same_line:
            line.pending_insert = True
            self.replacement_policy.on_insert(index, way, cycle)

    def line_data(self, address: int) -> bytes:
        """Return a copy of a present line's bytes."""
        way = self.find_way(address)
        if way is None:
            raise ValueError(f"line 0x{address:08x} is not present")
        return bytes(self._line(address, way).data)

    # ---- Bus side: the other caches -------------------------------------

    def snoop(self, address: int, bus_tx: str, *, cycle: int | None = None) -> SnoopReply:
        """React to another cache's transaction and report invalidations to the policy."""
        way = self.find_way(address)
        if way is None:
            return SnoopReply(False, False, None)
        line = self._line(address, way)
        new_state, supply_data, write_back = self.protocol.on_snoop(line.state, bus_tx)
        data = bytes(line.data) if supply_data else None
        line.state = new_state
        if new_state == self.protocol.INVALID:
            _, index, _ = self.split(address)
            self._remove_from_policy(index, way, cycle)
        return SnoopReply(supply_data, write_back, data)

    # ---- Internal helpers -----------------------------------------------

    def _line(self, address: int, way: int) -> CacheLine:
        _, index, _ = self.split(address)
        return self.sets[index][way]

    def _check_inside_line(self, address: int, size: int) -> None:
        if type(size) is not int:
            raise TypeError("cache access size must be an integer")
        if size <= 0:
            raise ValueError("cache access size must be positive")
        _, _, offset = self.split(address)
        if offset + size > self.line_size:
            raise ValueError(
                f"{size}-byte access at 0x{address:08x} crosses a {self.line_size}-byte line"
            )

    def _choose_victim(self, index: int, cycle: int | None) -> int:
        for way, line in enumerate(self.sets[index]):
            if line.state == self.protocol.INVALID:
                return way
        way = self.replacement_policy.choose_victim(index, cycle)
        if type(way) is not int or not 0 <= way < self.assoc:
            raise ValueError(f"replacement policy returned an invalid way: {way!r}")
        return way

    def _evict(self, index: int, way: int, cycle: int | None) -> Eviction | None:
        line = self.sets[index][way]
        if line.state == self.protocol.INVALID:
            return None
        eviction = Eviction(
            self.line_address(line.tag, index),
            bytes(line.data),
            self.protocol.on_evict(line.state),
        )
        line.state = self.protocol.INVALID
        self._remove_from_policy(index, way, cycle)
        return eviction

    def _remove_from_policy(self, index: int, way: int, cycle: int | None) -> None:
        """Clear the removed line's metadata before the way can be reused."""
        self.sets[index][way].pending_insert = False
        self.replacement_policy.on_remove(index, way, cycle)
