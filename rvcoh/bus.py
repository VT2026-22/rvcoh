"""A shared, unlimited-outstanding data bus with no added transfer latency."""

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

    def __init__(self, memory: DataMemory):
        self.memory = memory
        self.pending: list[BusTransfer] = []  # 可同時等待多筆，不設 outstanding 上限

    def read(self, address: int, size: int) -> int:
        """Forward a functional read without modeled latency."""
        return self.memory.read(address, size)

    def write(self, address: int, value: int, size: int) -> None:
        """Forward a functional write without modeled latency."""
        self.memory.write(address, value, size)

    def request(
        self, hart_id: int, address: int, size: int, cycle: int, value: int | None = None
    ) -> MemoryRequest:
        """Forward once in the issuing cycle, even with other transfers in flight."""
        request = self.memory.request(address, size, cycle, value)
        self.pending.append(BusTransfer(hart_id, request, self._wait(request)))
        return request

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
