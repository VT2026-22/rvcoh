"""Connect Harts, their L1 data caches and the shared bus under one cycle clock.

With caches (the normal mode), each cycle follows docs/cache_and_bus.md §3.1:

1. the bus finishes its transaction when the latency is over;
2. Harts 0..N-1 run in order; a load or store hits its L1 or queues a request;
3. the bus, if idle, selects the next request and carries it out.

Without caches (use_cache=False, the golden model of PLAN §7), loads and
stores go through the direct Bus to DMEM with the timing of D029-D032.
"""

from rvcoh.bus import Bus
from rvcoh.cache import Cache
from rvcoh.config import Config
from rvcoh.console import Console
from rvcoh.elf_loader import ELFImage
from rvcoh.hart import Hart
from rvcoh.memory import DataMemory, InstructionMemory
from rvcoh.protocols.mesi import MESI
from rvcoh.protocols.msi import MSI
from rvcoh.snoop_bus import SnoopBus


def make_protocol(name: str):
    """Return the protocol object named in system.protocol."""
    if name == "MSI":
        return MSI()
    if name == "MESI":
        return MESI()
    if name == "MOESI":
        raise ValueError("protocol MOESI is not implemented yet (M5.4); use MSI or MESI")
    raise ValueError(f"unknown protocol {name!r}")


class System:
    """Advance all timed components one global cycle at a time."""

    def __init__(self, config: Config, image: ELFImage, *, use_cache: bool = True):
        self.config = config
        self.image = image
        self.use_cache = use_cache  # False only for the golden model
        self.cycle = 0  # 全域模擬時間，載入與 reset 不耗 cycle
        self.imem = InstructionMemory(config.imem.size)
        self.dmem = DataMemory(config.dmem.size, config.dmem.latency)
        self.console = Console()
        num_cores = config.system.num_cores
        image.load_into(self.imem, self.dmem, stack_bytes=num_cores * config.dmem.stack_size)
        if use_cache:
            self.protocol = make_protocol(config.system.protocol)
            self.caches = [Cache(config.l1d, self.protocol) for _ in range(num_cores)]
            self.bus = SnoopBus(
                self.caches, self.dmem, self.protocol, config.bus, config.system.seed
            )
        else:
            self.protocol = None
            self.caches = []
            self.bus = Bus(self.dmem, config.bus.latency_jitter, config.system.seed)
        self.harts = []
        for hart_id in range(num_cores):
            l1 = self.caches[hart_id] if use_cache else None
            hart = Hart(hart_id, self.imem, self.bus, self.console, l1)
            stack_pointer = self.dmem.end_address - hart_id * config.dmem.stack_size
            hart.reset(image.entry_point, stack_pointer, num_cores)
            self.harts.append(hart)

    @property
    def finished(self) -> bool:
        """Report whether every Hart has exited."""
        return all(hart.exited for hart in self.harts)

    @property
    def failed(self) -> bool:
        """Report a nonzero exit code even if other Harts have not finished yet."""
        return any(hart.exited and hart.exit_code != 0 for hart in self.harts)

    def step(self) -> None:
        """Advance one cycle."""
        self.cycle += 1
        if self.use_cache:
            self.bus.complete(self.cycle)
            self._tick_harts()
            self.bus.select(self.cycle)
        else:
            self.dmem.tick(self.cycle)
            self.bus.tick(self.cycle)
            self._tick_harts()

    def _tick_harts(self) -> None:
        for hart in self.harts:
            if not hart.exited and (not hart.stalled or hart.pending_request is not None):
                hart.tick(self.cycle)

    def run(self, steps: int) -> int:
        """Run a bounded number of additional cycles, stopping when all Harts exit."""
        if steps < 0:
            raise ValueError("steps must be non-negative")
        cycles = 0
        while cycles < steps and not self.finished:
            self.step()
            cycles += 1
        return cycles

    def debug_read(self, address: int, size: int) -> int:
        """Read DMEM as a program would see it now: a dirty L1 copy wins over DMEM.

        Changes nothing (no bus traffic, no cache state); for the UI, tests
        and the golden-model comparison.
        """
        if not self.use_cache:
            return self.dmem.read(address, size)
        data = self.bus.debug_read_bytes(None, address, size)
        return int.from_bytes(data, "little")
