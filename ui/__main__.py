"""Start the demo.

python -m ui                                      open the launcher (M2.7)
python -m ui <program.elf> [--config scenario.yaml]  open the pygame window directly
"""

import argparse
from pathlib import Path

from yaml import YAMLError

from rvcoh.config import Config, load_config
from rvcoh.elf_loader import ELFLoader
from ui.app import App, run_window
from ui.launcher import main as open_launcher


def main() -> None:
    """Open the launcher, or load the given config and ELF and open the window."""
    parser = argparse.ArgumentParser(description="rvcoh pygame demo")
    parser.add_argument("elf", type=Path, nargs="?", help="ELF program (omit: open the launcher)")
    parser.add_argument("--config", type=Path, help="YAML config (otherwise use defaults)")
    args = parser.parse_args()
    if args.elf is None:
        if args.config:
            parser.error("--config needs an ELF; without one, choose the config in the launcher")
        open_launcher()
        return
    try:
        config = load_config(args.config) if args.config else Config()
        image = ELFLoader.from_file(args.elf.resolve()).parse()
        app = App(config, image)
    except (OSError, ValueError, TypeError, IndexError, YAMLError) as error:
        parser.exit(1, f"error: {error}\n")
    run_window(app, f"rvcoh - {args.elf.name}")


if __name__ == "__main__":
    main()
