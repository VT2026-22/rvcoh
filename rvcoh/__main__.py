"""Read CLI inputs and display results from the cycle-stepped emulator System."""

import argparse
from pathlib import Path

from yaml import YAMLError

from rvcoh.config import Config, load_config
from rvcoh.decoder import decode, disassemble
from rvcoh.elf_loader import PF_X, ELFImage, ELFLoader
from rvcoh.system import System

DEFAULT_STEPS = 0  # load and reset only; --steps sets a cycle limit
INSTRUCTION_BYTES = 4  # only 32-bit instructions are disassembled


def print_disassembly(image: ELFImage) -> None:
    """List file-backed executable bytes without loading memory or running Harts."""
    for segment in image.segments:
        if not segment.flags & PF_X:
            continue
        offset = 0
        while offset < len(segment.data):
            address = segment.address + offset
            chunk = segment.data[offset : offset + INSTRUCTION_BYTES]
            if address % INSTRUCTION_BYTES or len(chunk) < INSTRUCTION_BYTES:
                print(f"0x{address:08x}: {chunk[0]:02x}        .byte 0x{chunk[0]:02x}")
                offset += 1
                continue
            word = int.from_bytes(chunk, "little")
            try:
                assembly = disassemble(decode(word))
            except ValueError:
                assembly = f".word 0x{word:08x} # unsupported or invalid instruction"
            print(f"0x{address:08x}: {word:08x}  {assembly}")
            offset += INSTRUCTION_BYTES


def print_run_result(system: System, cycles: int) -> None:
    """Present System state without controlling component initialization or execution."""
    for hart in system.harts:
        print(f"Hart {hart.hart_id}: PC=0x{hart.pc:08x}, a0=0x{hart.read_reg(10):08x}")
        if hart.exited:
            print(f"Hart {hart.hart_id}: exited, exit_code={hart.exit_code}")
    print(f"Cycle: {system.cycle}")
    if system.finished:
        print("Program exited: all Harts finished.")
    else:
        print(f"Paused after {cycles} cycles (not program exit).")


def run_and_print_output(system: System, steps: int) -> int:
    """Display completed guest lines even if a later instruction fails."""
    try:
        return system.run(steps)
    finally:
        for hart_id, data in system.console.drain_lines():
            print(f"[hart {hart_id}] {data.decode('utf-8', errors='replace')}")


def main() -> None:
    """Resolve CLI paths, read explicit config overrides and report input errors."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run", help="Load an ELF and optionally step each Hart")
    run_parser.add_argument("elf", type=Path, help="Path to the ELF program")
    run_parser.add_argument("--config", type=Path, help="YAML config (otherwise use defaults)")
    run_parser.add_argument(
        "--steps", type=int, default=DEFAULT_STEPS, help="Maximum additional System cycles"
    )
    disasm_parser = commands.add_parser("disasm", help="Disassemble ELF code without executing")
    disasm_parser.add_argument("elf", type=Path, help="Path to the ELF program")
    args = parser.parse_args()
    if args.command == "run" and args.steps < 0:
        parser.error("--steps must be non-negative")
    try:
        if args.command == "disasm":
            print_disassembly(ELFLoader.from_file(args.elf.resolve()).parse())
            return
        config = load_config(args.config) if args.config else Config()
        elf_path = args.elf.resolve()
        image = ELFLoader.from_file(elf_path).parse()
        system = System(config, image)
        print(f"ELF path: {elf_path}")
        print(f"Loaded {len(image.segments)} segments; entry=0x{image.entry_point:08x}")
        cycles = run_and_print_output(system, args.steps)
        print_run_result(system, cycles)
    except (OSError, ValueError, TypeError, IndexError, YAMLError) as error:
        parser.exit(1, f"error: {error}\n")
    if system.failed:
        parser.exit(1, "error: a Hart exited with a non-zero code\n")


if __name__ == "__main__":
    main()
