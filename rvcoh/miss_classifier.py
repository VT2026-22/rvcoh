"""Sort each L1 miss into coherence / cold / capacity / conflict.

This is NOT hardware. A real cache does not know why it missed; this class
is a measuring tool, like the reference models and coverage monitors used
when verifying a chip. It never changes a cache, the bus or the timing
(docs/cache_and_bus.md §3.9, §3.10).

Each Hart's L1 gets one classifier. It is told about three events:

- record_access(): the Hart's FIRST access of an instruction to its L1
  (hit, miss or upgrade; the re-access after a miss is not reported);
- record_fill(): a line was filled into this L1;
- record_invalidate(): a snoop turned one of this L1's lines INVALID
  (an eviction is not an invalidation).

A miss is classified by the first rule that holds:

1. coherence: another core invalidated the line since this L1 last held it;
2. cold:      this L1 has never held the line;
3. capacity:  a fully associative LRU cache of the same size would also miss;
4. conflict:  otherwise; only the set mapping caused the miss.
"""

from rvcoh.config import CacheConfig

COHERENCE = "coherence"
COLD = "cold"
CAPACITY = "capacity"
CONFLICT = "conflict"


class ShadowCache:
    """A fully associative, true-LRU cache that stores line addresses only."""

    def __init__(self, num_lines: int):
        self.num_lines = num_lines
        self.lines: list[int] = []  # line addresses, least to most recently used

    def contains(self, line: int) -> bool:
        """Report whether the line is present, without changing LRU order."""
        return line in self.lines

    def access(self, line: int) -> None:
        """Make the line MRU, inserting it and dropping the LRU line if full."""
        if line in self.lines:
            self.lines.remove(line)
        elif len(self.lines) == self.num_lines:
            self.lines.pop(0)
        self.lines.append(line)


class MissClassifier:
    """Per-core 3C + coherence miss classification (measurement only)."""

    def __init__(self, config: CacheConfig):
        self.line_size = config.line_size
        self.shadow = ShadowCache(config.size // config.line_size)
        self.ever_filled: set[int] = set()  # lines this L1 has ever held
        self.invalidated: set[int] = set()  # lines a snoop took away, not yet refilled

    def line_of(self, address: int) -> int:
        """Return the first byte address of the line holding `address`."""
        return address - address % self.line_size

    def record_access(self, address: int, is_miss: bool) -> str | None:
        """Report the Hart's first L1 access; return the miss type on a miss.

        The miss is classified before the shadow cache sees this access, so
        "capacity" means the shadow cache would have missed too. Hits and
        upgrades also update the shadow cache, but return None.
        """
        line = self.line_of(address)
        kind = self._classify(line) if is_miss else None
        self.shadow.access(line)
        return kind

    def record_fill(self, address: int) -> None:
        """A line arrived in this L1."""
        line = self.line_of(address)
        self.ever_filled.add(line)
        self.invalidated.discard(line)

    def record_invalidate(self, address: int) -> None:
        """A snoop turned this L1's line INVALID (the shadow cache keeps it)."""
        self.invalidated.add(self.line_of(address))

    def _classify(self, line: int) -> str:
        if line in self.invalidated:
            return COHERENCE
        if line not in self.ever_filled:
            return COLD
        if not self.shadow.contains(line):
            return CAPACITY
        return CONFLICT
