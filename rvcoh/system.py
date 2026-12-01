"""Connect Harts through a shared data bus under one global cycle clock."""

from rvcoh.bus import Bus
from rvcoh.config import Config
from rvcoh.console import Console
from rvcoh.elf_loader import ELFImage
from rvcoh.hart import Hart
from rvcoh.memory import DataMemory, InstructionMemory


class System:
    """Advance timed components without file I/O, cache or bus arbitration."""

    def __init__(self, config: Config, image: ELFImage):
        self.config = config
        self.image = image
        self.cycle = 0  # 全域模擬時間，載入與 reset 不耗 cycle
        self.imem = InstructionMemory(config.imem.size)
        self.dmem = DataMemory(config.dmem.size, config.dmem.latency)
        self.bus = Bus(self.dmem, config.bus.latency_jitter, config.system.seed)
        self.console = Console()
        stack_bytes = config.system.num_cores * config.dmem.stack_size
        image.load_into(self.imem, self.dmem, stack_bytes=stack_bytes)
        self.harts = []
        for hart_id in range(config.system.num_cores):
            hart = Hart(hart_id, self.imem, self.bus, self.console)
            stack_pointer = self.dmem.end_address - hart_id * config.dmem.stack_size
            hart.reset(image.entry_point, stack_pointer, config.system.num_cores)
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
        """Advance one cycle: memory, bus, then Harts in ID order."""
        self.cycle += 1
        self.dmem.tick(self.cycle)
        self.bus.tick(self.cycle)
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
