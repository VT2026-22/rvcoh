"""The shared snooping bus that keeps the private L1 data caches coherent.

Every L1 watches ("snoops") this one bus. A Hart whose L1 misses, or needs
write permission it does not have, puts one request in its slot of the queue
and stalls. The bus serves one request at a time (docs/cache_and_bus.md §3):

- select(): when the bus is idle, pick the next waiting Hart in round-robin
  order, starting after the Hart picked last time (§3.5). The whole
  transaction takes effect in that cycle (§3.2, in the order of §3.7):
  decide the transaction, evict a victim, snoop the other caches, fill the
  line. Then the bus stays busy for the transaction's latency (§3.4).
- complete(): when the latency is over, the request is marked done and the
  Hart accesses its L1 again; this time it hits (§3.3).

Which states exist, and what they do, is decided only by the protocol.
"""

import random
from dataclasses import dataclass

from rvcoh.cache import Cache, SnoopReply
from rvcoh.config import BusConfig
from rvcoh.memory import DataMemory
from rvcoh.miss_classifier import MissClassifier
from rvcoh.stats import Stats


@dataclass(eq=False)
class BusRequest:
    """One Hart's waiting or running request. The transaction is chosen when selected."""

    hart_id: int
    address: int
    op: str  # "read" or "write": what the Hart wanted to do
    bus_tx: str | None = None  # BusRd / BusRdX / BusUpgr, decided when selected
    write_back: bool = False  # a dirty victim was written back first
    supplier: int | None = None  # hart id of the cache that supplied the data
    selected_cycle: int | None = None
    ready_cycle: int | None = None  # cycle in which the Hart may continue
    done: bool = False
    cancelled: bool = False  # set by Hart.reset(); the bus then drops the request


class SnoopBus:
    """An atomic bus: one transaction at a time, round-robin between Harts."""

    def __init__(
        self,
        caches: list[Cache],
        memory: DataMemory,
        protocol,
        config: BusConfig,
        seed: int = 0,
        *,
        stats: Stats | None = None,
        classifiers: list[MissClassifier] | None = None,
    ):
        config.validate()
        self.caches = caches  # caches[n] is the L1 of hart n
        self.memory = memory  # DMEM
        self.protocol = protocol
        self.stats = stats
        self.classifiers = classifiers
        self.c2c_latency = config.c2c_latency
        self.upgrade_latency = config.upgrade_latency
        self.latency_jitter = config.latency_jitter
        self.jitter_source = random.Random(seed)  # private generator, never the global one
        self.queue: list[BusRequest | None] = [None] * len(caches)  # one slot per hart
        self.active: BusRequest | None = None  # the transaction keeping the bus busy
        self.last_selected = len(caches) - 1  # so the first search starts at hart 0

    # ---- Hart side --------------------------------------------------------

    def enqueue(self, hart_id: int, address: int, op: str) -> BusRequest:
        """Queue a miss or upgrade. A Hart has at most one request (blocking cache)."""
        if self.queue[hart_id] is not None:
            raise RuntimeError(f"hart {hart_id} already has a bus request waiting")
        request = BusRequest(hart_id, address, op)
        self.queue[hart_id] = request
        return request

    # ---- System side: steps 1 and 3 of a cycle ----------------------------

    def complete(self, cycle: int) -> BusRequest | None:
        """Step 1: finish the running transaction when its latency is over."""
        request = self.active
        if request is None or cycle < request.ready_cycle:
            return None
        request.done = True
        self.active = None
        if self.stats is not None:
            self.stats.record_completed(request.hart_id, cycle)
        return request

    def select(self, cycle: int) -> BusRequest | None:
        """Step 3: if the bus is idle, pick the next request and carry it out."""
        if self.active is not None:
            return None
        count = len(self.queue)
        for step in range(1, count + 1):
            hart_id = (self.last_selected + step) % count
            request = self.queue[hart_id]
            if request is None:
                continue
            self.queue[hart_id] = None
            if request.cancelled:
                continue
            self.last_selected = hart_id
            self._carry_out(request, cycle)
            self.active = request
            if self.stats is not None:
                self.stats.record_selected(hart_id, cycle)
                if request.write_back:
                    self.stats.record_transaction(hart_id, "WriteBack")
                self.stats.record_transaction(hart_id, request.bus_tx)
            return request
        return None

    # ---- One transaction (§3.7) -------------------------------------------

    def _carry_out(self, request: BusRequest, cycle: int) -> None:
        """Do everything a selected transaction does, in the order of §3.7."""
        cache = self.caches[request.hart_id]
        line_address = self._line_address(cache, request.address)
        # 1. Decide the transaction from the line's state NOW (it may have been snooped).
        _, bus_tx = self.protocol.on_cpu(cache.state_of(request.address), request.op)
        if bus_tx is None:
            raise RuntimeError(
                f"hart {request.hart_id}'s request at 0x{request.address:08x} became a hit "
                "while waiting: a snoop must never upgrade a state"
            )
        # 2. Make room: a dirty victim is written back to DMEM first.
        way, eviction = cache.allocate(request.address, cycle=cycle)
        busy = 0
        if eviction is not None and eviction.write_back:
            self.memory.write_bytes(eviction.address, eviction.data)
            request.write_back = True
            busy += self.memory.latency
        # 3. Was the line in any other cache before the snoop?
        others = [hart for hart in range(len(self.caches)) if hart != request.hart_id]
        shared = any(
            self.caches[hart].state_of(line_address) != self.protocol.INVALID for hart in others
        )
        # 4.-5. Snoop the other caches in hart order and check their replies.
        replies = {hart: self._snoop(hart, line_address, bus_tx, cycle) for hart in others}
        request.supplier = self._check_replies(request, bus_tx, replies)
        # 6.-7. Fill the line (BusUpgr carries no data) and set its new state.
        data = self._fill_data(line_address, cache.line_size, bus_tx, replies, request.supplier)
        new_state = self.protocol.on_fill(bus_tx, shared)
        cache.fill(request.address, way, new_state, data, cycle=cycle)
        if self.classifiers is not None:
            self.classifiers[request.hart_id].record_fill(request.address)
        # 8. The bus stays busy until the Hart may continue.
        busy += self._latency(bus_tx, request.supplier) + self._draw_jitter()
        request.bus_tx = bus_tx
        request.selected_cycle = cycle
        request.ready_cycle = cycle + busy

    def _snoop(self, hart: int, address: int, bus_tx: str, cycle: int) -> SnoopReply:
        """Observe invalidations and replies without interpreting protocol state names."""
        cache = self.caches[hart]
        was_valid = cache.state_of(address) != self.protocol.INVALID
        reply = cache.snoop(address, bus_tx, cycle=cycle)
        invalidated = was_valid and cache.state_of(address) == self.protocol.INVALID
        if invalidated and self.classifiers is not None:
            self.classifiers[hart].record_invalidate(address)
        if self.stats is not None:
            self.stats.record_snoop(hart, invalidated, reply.supply_data, reply.write_back)
        return reply

    def _check_replies(
        self, request: BusRequest, bus_tx: str, replies: dict[int, SnoopReply]
    ) -> int | None:
        """Apply §3.6: at most one supplier, never for BusUpgr, write-back only when supplying."""
        suppliers = [hart for hart, reply in replies.items() if reply.supply_data]
        problem = None
        if len(suppliers) > 1:
            problem = "more than one cache supplied data"
        elif suppliers and bus_tx == "BusUpgr":
            problem = "a cache supplied data for BusUpgr"
        elif any(reply.write_back and not reply.supply_data for reply in replies.values()):
            problem = "a cache asked to write back without supplying data"
        if problem is not None:
            answers = ", ".join(
                f"hart {hart}: supply={reply.supply_data} write_back={reply.write_back}"
                for hart, reply in replies.items()
            )
            raise RuntimeError(
                f"{bus_tx} at 0x{request.address:08x} from hart {request.hart_id}: "
                f"{problem} ({answers})"
            )
        return suppliers[0] if suppliers else None

    def _fill_data(
        self,
        line_address: int,
        line_size: int,
        bus_tx: str,
        replies: dict[int, SnoopReply],
        supplier: int | None,
    ) -> bytes | None:
        """Data for the requester: from the supplying cache, else from DMEM."""
        if supplier is not None:
            data = replies[supplier].data
            if replies[supplier].write_back:
                self.memory.write_bytes(line_address, data)  # no extra time (§3.4)
            if bus_tx == "BusUpgr":
                return None
            return data
        if bus_tx == "BusUpgr":
            return None
        return self.memory.read_bytes(line_address, line_size)

    def _latency(self, bus_tx: str, supplier: int | None) -> int:
        """Bus-busy cycles of the transaction itself (§3.4), without write-back or jitter."""
        if bus_tx == "BusUpgr":
            return self.upgrade_latency
        if supplier is not None:
            return self.c2c_latency
        return self.memory.latency

    def _draw_jitter(self) -> int:
        """One draw per selected transaction; draw nothing when jitter is off (D043)."""
        if self.latency_jitter == 0:
            return 0
        return self.jitter_source.randint(0, self.latency_jitter)

    @staticmethod
    def _line_address(cache: Cache, address: int) -> int:
        return address - address % cache.line_size

    # ---- Debug read (platform.md PF-8) ------------------------------------

    def debug_read_bytes(self, hart_id: int | None, address: int, size: int) -> bytes:
        """Read bytes the way an observer sees them, changing nothing.

        For each byte: this hart's own L1 if it holds the line, else a dirty
        copy in any L1, else DMEM. No bus traffic, no state, LRU or
        statistics change, and no cycles pass.
        """
        self.memory.read_bytes(address, size)  # raises IndexError when out of DMEM
        return bytes(self._debug_read_byte(hart_id, address + n) for n in range(size))

    def _debug_read_byte(self, hart_id: int | None, address: int) -> int:
        if hart_id is not None:
            value = self.caches[hart_id].debug_read(address, 1)
            if value is not None:
                return value
        for cache in self.caches:
            if self.protocol.on_evict(cache.state_of(address)):
                return cache.debug_read(address, 1)
        return self.memory.read(address, 1)
