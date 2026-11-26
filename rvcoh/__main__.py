"""Emulator CLI stub; ELF loading and Hart execution are not implemented yet."""

import argparse
from pathlib import Path


def run(elf_path: Path) -> None:
    """Receive an ELF path without loading or executing the program."""
    print(f"[stub] ELF path: {elf_path}")
    print("[stub] ELF loading and Hart execution are not implemented.")


def main() -> None:
    """Parse the run command and pass the ELF path to the emulator stub."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run", help="Pass an ELF path to the emulator stub")
    run_parser.add_argument("elf", type=Path, help="Path to the ELF program")
    args = parser.parse_args()
    run(args.elf.resolve())


if __name__ == "__main__":
    main()
