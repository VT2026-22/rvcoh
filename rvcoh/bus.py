"""The direct bus of the golden model: Harts reach DMEM with no cache.

The golden model (System(use_cache=False), PLAN §7) runs every Hart one whole
instruction at a time with Hart.step(). This bus only forwards each load and
store to DMEM at once: no queue, no latency, no jitter. The final memory it
leaves is the reference for the cached runs.
"""

from rvcoh.memory import DataMemory


class Bus:
    """Forward functional reads and writes straight to DMEM."""

    def __init__(self, memory: DataMemory):
        self.memory = memory

    def read(self, address: int, size: int) -> int:
        """Read DMEM at once."""
        return self.memory.read(address, size)

    def write(self, address: int, value: int, size: int) -> None:
        """Write DMEM at once."""
        self.memory.write(address, value, size)

    def debug_read_bytes(self, hart_id: int, address: int, size: int) -> bytes:
        """Read DMEM for an observer (ECALL write); there is no cache to look in."""
        return self.memory.read_bytes(address, size)
