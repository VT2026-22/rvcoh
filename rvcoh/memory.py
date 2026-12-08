"""Byte-addressable instruction and data memories for the simulator.

IMEM and DMEM are physically separate memories in rvcoh. They share the same
read and write implementation but occupy different ranges in the 32-bit address
space. Alignment rules are enforced by the Hart, not by raw memory access.
"""

from rvcoh.config import DEFAULT_DMEM_LATENCY

IMEM_BASE = 0x0000_0000
DMEM_BASE = 0x8000_0000


class Memory:
    """A fixed-size, byte-addressable, little-endian memory."""

    def __init__(self, base_address: int, size: int):
        self.base_address = base_address
        self.size = size
        self._data = bytearray(size)

    @property
    def end_address(self) -> int:
        """Return the first address after this memory."""
        return self.base_address + self.size

    def _offset(self, address: int, size: int) -> int:
        """Translate an address and verify that the complete access fits."""
        if size < 1:
            raise ValueError("memory access size must be positive")

        offset = address - self.base_address
        if offset < 0 or offset + size > self.size:
            raise IndexError(f"memory access out of range: 0x{address:08x}")
        return offset

    def read(self, address: int, size: int) -> int:
        """Read an unsigned little-endian integer."""
        return int.from_bytes(self.read_bytes(address, size), byteorder="little")

    def write(self, address: int, value: int, size: int) -> None:
        """Write the low-order bytes of an integer in little-endian order."""
        mask = (1 << (size * 8)) - 1
        data = (value & mask).to_bytes(size, byteorder="little")
        self.write_bytes(address, data)

    def read_bytes(self, address: int, size: int) -> bytes:
        """Read a block of bytes."""
        offset = self._offset(address, size)
        return bytes(self._data[offset : offset + size])

    def write_bytes(self, address: int, data: bytes) -> None:
        """Write a block of bytes."""
        offset = self._offset(address, len(data))
        self._data[offset : offset + len(data)] = data


class InstructionMemory(Memory):
    """Memory used by Harts to fetch instructions."""

    def __init__(self, size: int):
        super().__init__(IMEM_BASE, size)


class DataMemory(Memory):
    """Main memory used by load, store, and atomic instructions.

    latency is the cycles one line transfer to or from DMEM takes; the
    snooping bus adds it to a transaction (docs/cache_and_bus.md §3.4).
    """

    def __init__(self, size: int, latency: int = DEFAULT_DMEM_LATENCY):
        super().__init__(DMEM_BASE, size)
        if latency < 1:
            raise ValueError("DMEM latency must be positive")
        self.latency = latency
