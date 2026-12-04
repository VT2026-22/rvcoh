"""Student extension point for per-cache replacement metadata."""

from typing import Protocol


class ReplacementPolicy(Protocol):
    """Implement these hooks on a fresh policy instance for each cache.

    The cache passes set and way numbers. The cycle comes from the caller
    and can be None for untimed use. Calls in the same cycle run in order.
    """

    def choose_victim(self, index: int, cycle: int | None) -> int:
        """Return a way in this full set."""
        ...

    def on_insert(self, index: int, way: int, cycle: int | None) -> None:
        """Record a newly installed line."""
        ...

    def on_access(self, index: int, way: int, cycle: int | None) -> None:
        """Record a successful CPU access to a resident line."""
        ...

    def on_remove(self, index: int, way: int, cycle: int | None) -> None:
        """Forget a line removed by replacement or invalidation."""
        ...


class LRU:
    """Order ways in each set from least to most recently used."""

    def __init__(self, num_sets: int, assoc: int):
        self.order = [list(range(assoc)) for _ in range(num_sets)]

    def choose_victim(self, index: int, cycle: int | None) -> int:
        return self.order[index][0]

    def on_insert(self, index: int, way: int, cycle: int | None) -> None:
        self.on_access(index, way, cycle)

    def on_access(self, index: int, way: int, cycle: int | None) -> None:
        order = self.order[index]
        order.remove(way)
        order.append(way)

    def on_remove(self, index: int, way: int, cycle: int | None) -> None:
        """Keep the way in the list. Insertion will reset its position."""
