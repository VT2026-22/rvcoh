"""Start the pygame demo: python -m ui <program.elf> [--config scenario.yaml]."""

import argparse
from pathlib import Path

from yaml import YAMLError

from rvcoh.config import Config, load_config
from rvcoh.elf_loader import ELFLoader
from ui.app import App, run_window


def main() -> None:
    """Load the config and ELF, then open the window."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elf", type=Path, help="Path to the ELF program")
    parser.add_argument("--config", type=Path, help="YAML config (otherwise use defaults)")
    args = parser.parse_args()
    try:
        config = load_config(args.config) if args.config else Config()
        image = ELFLoader.from_file(args.elf.resolve()).parse()
        app = App(config, image)
    except (OSError, ValueError, TypeError, IndexError, YAMLError) as error:
        parser.exit(1, f"error: {error}\n")
    run_window(app, f"rvcoh - {args.elf.name}")


if __name__ == "__main__":
    main()
