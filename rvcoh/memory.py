"""Byte-addressable instruction and data memories for the simulator.

IMEM and DMEM are physically separate memories in rvcoh. They share the same
read and write implementation but occupy different ranges in the 32-bit address
space. Alignment rules are enforced by the Hart, not by raw memory access.
"""

from collections.abc import Generator
from dataclasses import dataclass, field

from rvcoh.config import DEFAULT_DMEM_LATENCY

IMEM_BASE = 0x0000_0000
DMEM_BASE = 0x8000_0000


@dataclass(eq=False)
class MemoryRequest:
    """One direct-memory transaction scheduled on the System clock."""

    address: int  # 存取的絕對位址
    size: int  # 存取 byte 數
    ready_cycle: int  # 預定完成的全域 cycle
    value: int | None = None  # None 為 read，否則為 write 資料
    result: int | None = None  # read 完成後的 unsigned 資料
    done: bool = False  # 交易是否完成
    cancelled: bool = False  # Hart reset 後取消尚未完成的交易
    _execution: Generator[None, int, None] | None = field(
        default=None, init=False, repr=False
    )  # 交易的暫停位置，外部觀察使用上方狀態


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
    """Main memory used by load, store, and atomic instructions."""

    def __init__(self, size: int, latency: int = DEFAULT_DMEM_LATENCY):
        super().__init__(DMEM_BASE, size)
        if latency < 1:
            raise ValueError("DMEM latency must be positive")
        self.latency = latency
        self.pending: list[MemoryRequest] = []  # 依送出順序保留尚未完成的交易

    def request(
        self,
        address: int,
        size: int,
        cycle: int,
        value: int | None = None,
        extra_latency: int = 0,
    ) -> MemoryRequest:
        """Validate and enqueue a read or write without accessing the data yet.

        extra_latency adds cycles on top of the configured latency; the bus
        uses it for random jitter.
        """
        if extra_latency < 0:
            raise ValueError("extra_latency must not be negative")
        self._offset(address, size)
        ready_cycle = cycle + self.latency + extra_latency
        request = MemoryRequest(address, size, ready_cycle, value)
        request._execution = self._run_request(request, cycle)
        next(request._execution)  # 停在第一次等待，不提前讀寫或額外推進 cycle
        self.pending.append(request)
        return request

    def _run_request(self, request: MemoryRequest, cycle: int) -> Generator[None, int, None]:
        """Yield until the transaction's due cycle, then perform the access once."""
        while cycle < request.ready_cycle:
            cycle = yield
        if request.value is None:
            request.result = self.read(request.address, request.size)
        else:
            self.write(request.address, request.value, request.size)
        request.done = True

    def tick(self, cycle: int) -> None:
        """Resume every pending transaction once in issue order."""
        waiting = []
        for request in self.pending:
            if request.cancelled:
                request._execution.close()
                request._execution = None
                continue
            try:
                request._execution.send(cycle)
            except StopIteration:
                request._execution = None
            else:
                waiting.append(request)
        self.pending = waiting
