"""A shared, unlimited-outstanding data bus with optional latency jitter.

With latency_jitter = 0 the bus adds no delay of its own. With a positive
jitter, every transfer waits 0..latency_jitter extra cycles, drawn from a
random generator seeded by system.seed: the same seed always gives the same
delays, so runs stay reproducible while different seeds change how Harts
interleave.
"""

import random
from collections.abc import Generator
from dataclasses import dataclass, field

from rvcoh.memory import DataMemory, MemoryRequest


@dataclass(eq=False)
class BusTransfer:
    """Expose the source and shared request state of one forwarded transaction."""

    hart_id: int  # 發出交易的 Hart
    request: MemoryRequest  # 與 DMEM 共用的完成狀態，不重複保存資料
    _execution: Generator[None, None, None] = field(repr=False)  # 等待交易完成的位置


class Bus:
    """Forward every request immediately; retain issue order without arbitration."""

    def __init__(self, memory: DataMemory, latency_jitter: int = 0, seed: int = 0):
        if latency_jitter < 0:
            raise ValueError("latency_jitter must not be negative")
        self.memory = memory
        self.pending: list[BusTransfer] = []  # 可同時等待多筆，不設 outstanding 上限
        self.latency_jitter = latency_jitter  # max extra cycles added to one transfer
        self.jitter_source = random.Random(seed)  # private generator, never the global one

    def read(self, address: int, size: int) -> int:
        """Forward a functional read without modeled latency."""
        return self.memory.read(address, size)

    def write(self, address: int, value: int, size: int) -> None:
        """Forward a functional write without modeled latency."""
        self.memory.write(address, value, size)

    def debug_read_bytes(self, hart_id: int, address: int, size: int) -> bytes:
        """Read DMEM for an observer (ECALL write) without timing; there is no cache."""
        return self.memory.read_bytes(address, size)

    def request(
        self, hart_id: int, address: int, size: int, cycle: int, value: int | None = None
    ) -> MemoryRequest:
        """Forward once in the issuing cycle, even with other transfers in flight."""
        request = self.memory.request(address, size, cycle, value, self._draw_jitter())
        self.pending.append(BusTransfer(hart_id, request, self._wait(request)))
        return request

    def _draw_jitter(self) -> int:
        """Pick this transfer's extra delay; draw nothing when jitter is off."""
        if self.latency_jitter == 0:
            return 0
        return self.jitter_source.randint(0, self.latency_jitter)

    def _wait(self, request: MemoryRequest) -> Generator[None, None, None]:
        """Yield while DMEM owns the delay; the bus adds no second countdown."""
        while not request.done:
            yield

    def tick(self, cycle: int) -> None:
        """Resume transfers after Memory.tick and before any Hart.tick."""
        waiting = []
        for transfer in self.pending:
            if transfer.request.cancelled:
                transfer._execution.close()
                continue
            try:
                next(transfer._execution)
            except StopIteration:
                continue
            waiting.append(transfer)
        self.pending = waiting
