"""Assemble shared memories and Harts, then advance functional instruction rounds."""

from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage
from rvcoh.hart import Hart
from rvcoh.memory import DataMemory, InstructionMemory


class System:
    """Own emulator components without reading files, printing or modeling cycles."""

    def __init__(self, config: Config, image: ELFImage):
        self.config = config
        self.image = image
        self.imem = InstructionMemory(config.imem.size)
        self.dmem = DataMemory(config.dmem.size)
        stack_bytes = config.system.num_cores * config.dmem.stack_size
        image.load_into(self.imem, self.dmem, stack_bytes=stack_bytes)
        self.harts = []
        for hart_id in range(config.system.num_cores):
            hart = Hart(hart_id, self.imem, self.dmem)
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
        """Advance each active Hart by one instruction in Hart ID order, not one cycle."""
        for hart in self.harts:
            if not hart.exited and not hart.stalled:
                hart.step()

    def run(self, steps: int) -> int:
        """Run at most this many additional rounds and return the completed round count."""
        if steps < 0:
            raise ValueError("steps must be non-negative")
        rounds = 0
        while rounds < steps and not self.finished:
            self.step()
            rounds += 1
        return rounds
