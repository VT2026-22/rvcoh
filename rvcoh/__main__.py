"""Load a RISC-V ELF and optionally step Harts without a timed System."""

import argparse
from pathlib import Path

from yaml import YAMLError

from rvcoh.config import Config, load_config
from rvcoh.elf_loader import ELFImage, ELFLoader
from rvcoh.hart import Hart
from rvcoh.memory import DataMemory, InstructionMemory

DEFAULT_STEPS = 0  # 預設只載入與 reset；指定 --steps 才執行指令


def load_program(elf_path: Path, config: Config) -> tuple[ELFImage, list[Hart]]:
    """Load shared memories once, then initialize each Hart's PC and registers."""
    image = ELFLoader.from_file(elf_path).parse()
    imem = InstructionMemory(config.imem.size)
    dmem = DataMemory(config.dmem.size)
    stack_bytes = config.system.num_cores * config.dmem.stack_size
    image.load_into(imem, dmem, stack_bytes=stack_bytes)
    harts = []
    for hart_id in range(config.system.num_cores):
        hart = Hart(hart_id, imem, dmem)
        stack_pointer = dmem.end_address - hart_id * config.dmem.stack_size
        hart.reset(image.entry_point, stack_pointer, config.system.num_cores)
        harts.append(hart)
    return image, harts


def run(elf_path: Path, config: Config, steps: int = DEFAULT_STEPS) -> list[Hart]:
    """Run a bounded number of instructions per Hart; this is not a cycle loop."""
    image, harts = load_program(elf_path, config)
    print(f"ELF path: {elf_path}")
    print(f"Loaded {len(image.segments)} segments; entry=0x{image.entry_point:08x}")
    for _ in range(steps):
        for hart in harts:
            hart.step()
        if all(hart.exited for hart in harts):
            break
    for hart in harts:
        print(f"Hart {hart.hart_id}: PC=0x{hart.pc:08x}, a0=0x{hart.read_reg(10):08x}")
        if hart.exited:
            print(f"Hart {hart.hart_id}: exited, exit_code={hart.exit_code}")
    if all(hart.exited for hart in harts):
        print("Program exited: all Harts finished.")
    else:
        print(f"Paused after {steps} rounds (not program exit; no cycle model).")
    return harts


def main() -> None:
    """Resolve CLI paths, read explicit config overrides and report input errors."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run", help="Load an ELF and optionally step each Hart")
    run_parser.add_argument("elf", type=Path, help="Path to the ELF program")
    run_parser.add_argument("--config", type=Path, help="YAML config (otherwise use defaults)")
    run_parser.add_argument(
        "--steps", type=int, default=DEFAULT_STEPS, help="Instructions per Hart"
    )
    args = parser.parse_args()
    if args.steps < 0:
        parser.error("--steps must be non-negative")
    try:
        config = load_config(args.config) if args.config else Config()
        harts = run(args.elf.resolve(), config, args.steps)
    except (OSError, ValueError, TypeError, IndexError, YAMLError) as error:
        parser.exit(1, f"error: {error}\n")
    if any(hart.exited and hart.exit_code != 0 for hart in harts):
        parser.exit(1, "error: a Hart exited with a non-zero code\n")


if __name__ == "__main__":
    main()
