"""Connect Harts, their L1 data caches and the shared bus under one cycle clock.

With caches (the normal mode), each cycle follows docs/cache_and_bus.md §3.1:

1. the bus finishes its transaction when the latency is over;
2. Harts 0..N-1 run in order; a load or store hits its L1 or queues a request;
3. the bus, if idle, selects the next request and carries it out.
4. the optional checker verifies coherence; statistics reflect this cycle.

Without caches (use_cache=False, the golden model of PLAN §7), each cycle
every Hart runs one whole instruction with Hart.step(), loads and stores go
straight to DMEM, and nothing takes time: a "cycle" there is only a round.
"""

from rvcoh.bus import Bus
from rvcoh.cache import Cache
from rvcoh.checker import Checker
from rvcoh.config import Config
from rvcoh.console import Console
from rvcoh.elf_loader import ELFImage
from rvcoh.hart import MEMORY_WIDTHS, Hart
from rvcoh.memory import DataMemory, InstructionMemory
from rvcoh.miss_classifier import MissClassifier
from rvcoh.protocols.mesi import MESI
from rvcoh.protocols.moesi import MOESI
from rvcoh.protocols.msi import MSI
from rvcoh.snoop_bus import SnoopBus
from rvcoh.stats import Stats


def make_protocol(name: str):
    """Return the protocol object named in system.protocol."""
    if name == "MSI":
        return MSI()
    if name == "MESI":
        return MESI()
    if name == "MOESI":
        return MOESI()
    raise ValueError(f"unknown protocol {name!r}")


class System:
    """Advance all timed components one global cycle at a time."""

    def __init__(self, config: Config, image: ELFImage, *, use_cache: bool = True):
        self.config = config
        self.image = image
        self.use_cache = use_cache  # False only for the golden model
        self.cycle = 0  # global time; loading and reset take no cycles
        self.imem = InstructionMemory(config.imem.size)
        self.dmem = DataMemory(config.dmem.size, config.dmem.latency)
        self.console = Console()
        num_cores = config.system.num_cores
        image.load_into(self.imem, self.dmem, stack_bytes=num_cores * config.dmem.stack_size)
        self._connect_memory()
        self.harts = []
        for hart_id in range(num_cores):
            l1 = self.caches[hart_id] if use_cache else None
            classifier = self.classifiers[hart_id] if use_cache else None
            hart = Hart(
                hart_id,
                self.imem,
                self.bus,
                self.console,
                l1,
                stats=self.stats,
                classifier=classifier,
                checker=self.checker,
            )
            stack_pointer = self.dmem.end_address - hart_id * config.dmem.stack_size
            hart.reset(image.entry_point, stack_pointer, num_cores)
            self.harts.append(hart)

    def _connect_memory(self) -> None:
        """Wire caches and their observers; keep the uncached reference path unchanged."""
        config = self.config
        num_cores = config.system.num_cores
        self.checker = None
        self.stats = None
        self.classifiers = []
        if self.use_cache:
            self.protocol = make_protocol(config.system.protocol)
            self.caches = [Cache(config.l1d, self.protocol) for _ in range(num_cores)]
            self.stats = Stats(num_cores)
            self.classifiers = [MissClassifier(config.l1d) for _ in range(num_cores)]
            self.bus = SnoopBus(
                self.caches,
                self.dmem,
                self.protocol,
                config.bus,
                config.system.seed,
                stats=self.stats,
                classifiers=self.classifiers,
            )
            if config.system.check_invariants:
                self.checker = Checker(self.protocol, self.caches, self.dmem)
        else:
            self.protocol = None
            self.caches = []
            self.bus = Bus(self.dmem)

    @property
    def finished(self) -> bool:
        """Report whether every Hart has exited."""
        return all(hart.exited for hart in self.harts)

    @property
    def failed(self) -> bool:
        """Report a nonzero exit code even if other Harts have not finished yet."""
        return any(hart.exited and hart.exit_code != 0 for hart in self.harts)

    def step(self) -> None:
        """Advance one cycle; at system.max_cycles nothing more runs (D061)."""
        if self._at_cycle_limit():
            return  # every Hart exited by the limit: stay at this cycle
        self.cycle += 1
        try:
            if self.use_cache:
                self.bus.complete(self.cycle)
                self._tick_harts()
                self.bus.select(self.cycle)
                if self.checker is not None:
                    self.checker.check_states(self.cycle)
            else:
                self._tick_harts()
        finally:
            if self.stats is not None:
                self.stats.record_stop(self.cycle)
        self._at_cycle_limit()  # raises right away if this was the last cycle and work is left

    def _at_cycle_limit(self) -> bool:
        """Return True at the configured limit; raise TimeoutError if a Hart still runs."""
        limit = self.config.system.max_cycles
        if limit is None or self.cycle < limit:
            return False
        if not self.finished:
            pending = ", ".join(
                f"Hart {h.hart_id} PC=0x{h.pc:08x}" for h in self.harts if not h.exited
            )
            raise TimeoutError(
                f"cycle {self.cycle}: system.max_cycles={limit} reached; unfinished: {pending}"
            )
        return True

    def _tick_harts(self) -> None:
        """Retire at most one instruction per Hart and count only successful write-backs."""
        for hart in self.harts:
            if hart.exited:
                continue
            if self.use_cache:
                instruction = hart.tick(self.cycle)
            else:
                instruction = hart.step()  # golden model: one whole instruction, no timing
            if instruction is not None and self.stats is not None:
                kind = "other"
                if instruction.op in MEMORY_WIDTHS:
                    kind = "load" if instruction.rs2 is None else "store"
                self.stats.record_retire(hart.hart_id, kind)
                if hart.exited:
                    self.stats.record_exit(hart.hart_id, self.cycle, hart.exit_code)

    def run(self, steps: int) -> int:
        """Run a bounded number of additional cycles, stopping when all Harts exit."""
        if steps < 0:
            raise ValueError("steps must be non-negative")
        cycles = 0
        while cycles < steps and not self.finished:
            self.step()
            cycles += 1
        return cycles

    def run_to_end(self) -> None:
        """Run until every Hart exits, or stop quietly at system.max_cycles.

        Used by headless runs and experiments: a run that hits the limit is
        kept as an unfinished result (finished = false, metrics.md MET-9)
        instead of raising TimeoutError. Without max_cycles a program that
        never exits runs forever, so experiments always set the limit.
        """
        try:
            while not self.finished:
                self.step()
        except TimeoutError:
            pass

    def debug_read(self, address: int, size: int) -> int:
        """Read DMEM as a program would see it now: a dirty L1 copy wins over DMEM.

        Changes nothing (no bus traffic, no cache state); for the UI, tests
        and the golden-model comparison.
        """
        if not self.use_cache:
            return self.dmem.read(address, size)
        data = self.bus.debug_read_bytes(None, address, size)
        return int.from_bytes(data, "little")


def run_headless(config: Config, image: ELFImage) -> System:
    """Build a System with L1 caches, run it to the end and return it (no UI).

    Shared by pytest and experiments/: read results from system.stats
    (metrics.md) or memory with system.debug_read().
    """
    system = System(config, image)
    system.run_to_end()
    return system
