"""Coherence invariant checker: a reference model that watches the caches.

This is NOT hardware. A real chip has no shadow memory. When engineers
verify a cache design, the test bench runs a reference model (a
"scoreboard") next to the design and compares their answers; this class
plays that role. It never changes a cache, the bus or the timing, so turning
system.check_invariants on or off gives exactly the same simulation
(docs/cache_and_bus.md §3.10).

It checks three kinds of invariant:

1. Data value, on the Hart's hit path, where data is really read or written
   (this includes the re-access after a miss):
   - record_store(): the bytes a store wrote into its L1 are also written
     into a shadow copy of DMEM;
   - check_load(): the bytes a load read from its L1 must equal the shadow
     copy. So every load returns the last value written: sequential
     consistency.
   A debug read is neither checked nor recorded. An AMO (M5) calls
   check_load() first and then record_store().
   The load check only sees bytes that a load really reads; stale bytes
   that nobody reads are caught by the line-contents check below.

2. Coherence state, once per cycle in step 4 of System.step(), by
   check_states(), over every line of every cache:
   - Single-Writer: if one cache may write a line without the bus, every
     other cache holds that line INVALID;
   - single owner: at most one cache holds the line dirty.

3. Line contents, in the same per-cycle pass: every valid line in every
   cache holds exactly the shadow bytes of its address. Every copy of a line
   must be the latest data, whether or not a load ever reads it (D080).

No state name appears in this file. "May write without the bus" means the
protocol's on_cpu(state, "write") is a hit; "dirty" means on_evict(state) is
True. For MSI / MESI / MOESI this is the familiar rule "at most one M or E
(MOESI: also at most one O), and then every other cache is I".
"""

from rvcoh.cache import Cache
from rvcoh.memory import DataMemory


class CoherenceViolation(RuntimeError):
    """An invariant failed: the cache, the bus or the protocol has a bug."""


class Checker:
    """Shadow memory plus per-cycle state checks (verification only)."""

    def __init__(self, protocol, caches: list[Cache], dmem: DataMemory):
        self.protocol = protocol  # MSI / MESI / MOESI object shared by all caches
        self.caches = caches  # caches[n] is the L1 of hart n
        self.base_address = dmem.base_address
        # Copy of DMEM right after the ELF is loaded (.data loaded, .bss and stacks zero).
        self.shadow = bytearray(dmem.read_bytes(dmem.base_address, dmem.size))

    # ---- Data value: called on the Hart's hit path ----------------------

    def record_store(self, address: int, size: int, value: int) -> None:
        """A store hit wrote `size` bytes of `value` into its L1."""
        offset = self._offset(address, size)
        mask = (1 << (size * 8)) - 1
        self.shadow[offset : offset + size] = (value & mask).to_bytes(size, "little")

    def check_load(self, hart_id: int, pc: int, address: int, size: int, value: int) -> None:
        """A load hit read `value` from its L1 (before sign extension)."""
        offset = self._offset(address, size)
        expected = int.from_bytes(self.shadow[offset : offset + size], "little")
        if value != expected:
            digits = size * 2
            raise CoherenceViolation(
                f"hart {hart_id} pc=0x{pc:08x}: {size}-byte load at 0x{address:08x} "
                f"read 0x{value:0{digits}x}, but the last write was 0x{expected:0{digits}x}"
            )

    # ---- Coherence state: called once per cycle -------------------------

    def check_states(self, cycle: int) -> None:
        """Check Single-Writer, single owner and line contents for every valid line."""
        for line_address, holders in self._holders().items():
            writers = [hart for hart, state in holders if self._is_writable(state)]
            owners = [hart for hart, state in holders if self._is_dirty(state)]
            if writers and len(holders) > 1:
                raise CoherenceViolation(
                    self._describe("Single-Writer", cycle, line_address, holders)
                )
            if len(owners) > 1:
                raise CoherenceViolation(
                    self._describe("single owner", cycle, line_address, holders)
                )
        self._check_line_contents(cycle)

    def _holders(self) -> dict[int, list[tuple[int, str]]]:
        """Map each line address to the (hart id, state) of every cache holding it."""
        holders: dict[int, list[tuple[int, str]]] = {}
        for hart_id, cache in enumerate(self.caches):
            for index, cache_set in enumerate(cache.sets):
                for line in cache_set:
                    if line.state == self.protocol.INVALID:
                        continue
                    line_address = cache.line_address(line.tag, index)
                    holders.setdefault(line_address, []).append((hart_id, line.state))
        return holders

    def _check_line_contents(self, cycle: int) -> None:
        """Every valid copy of a line must equal the shadow bytes (the latest data)."""
        for hart_id, cache in enumerate(self.caches):
            for index, cache_set in enumerate(cache.sets):
                for line in cache_set:
                    if line.state == self.protocol.INVALID:
                        continue
                    line_address = cache.line_address(line.tag, index)
                    offset = self._offset(line_address, cache.line_size)
                    latest = self.shadow[offset : offset + cache.line_size]
                    if line.data != latest:
                        raise CoherenceViolation(
                            self._describe_stale(cycle, hart_id, line_address, line, latest)
                        )

    def _describe_stale(self, cycle, hart_id, line_address, line, latest) -> str:
        byte = next(i for i, (a, b) in enumerate(zip(line.data, latest, strict=True)) if a != b)
        return (
            f"cycle {cycle}: line contents violated: hart {hart_id} holds line "
            f"0x{line_address:08x} in state {line.state} with byte {byte} = "
            f"0x{line.data[byte]:02x}, but the last write was 0x{latest[byte]:02x}"
        )

    def _is_writable(self, state: str) -> bool:
        """A write in this state is a hit: no bus transaction is needed."""
        _, bus_tx = self.protocol.on_cpu(state, "write")
        return bus_tx is None

    def _is_dirty(self, state: str) -> bool:
        """Evicting this state needs a write-back: DMEM is stale."""
        return self.protocol.on_evict(state)

    def _describe(
        self, rule: str, cycle: int, line_address: int, holders: list[tuple[int, str]]
    ) -> str:
        states = ", ".join(f"hart {hart}={state}" for hart, state in holders)
        return f"cycle {cycle}: {rule} violated for line 0x{line_address:08x} ({states})"

    def _offset(self, address: int, size: int) -> int:
        offset = address - self.base_address
        if offset < 0 or offset + size > len(self.shadow):
            raise IndexError(f"checked access out of DMEM: 0x{address:08x}")
        return offset
