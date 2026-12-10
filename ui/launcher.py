"""The launcher: choose a program and a config, compile, then open the demo (M2.7).

`python -m ui` with no arguments opens this window. The user picks a scenario
(its main.c and config.yaml), or any C file or ready-made ELF, and adjusts the
config. "Compile" runs the xPack GCC (ui/toolchain.py) and shows its messages;
"Run" also loads the ELF and opens the pygame window. The launcher hides
while the simulation runs and comes back when that window is closed, with
every choice kept, so the user can change one setting and run again.

The GCC path, the last program and the form's config values are remembered
in build/launcher.json (build/ is ignored by git).
"""

from __future__ import annotations

import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from yaml import YAMLError

from rvcoh.config import Config, load_config
from rvcoh.elf_loader import ELFLoader
from ui.app import App, run_window
from ui.config_form import ConfigForm, config_to_mapping, save_yaml
from ui.toolchain import CompileResult, compile_c, find_gcc

ROOT = Path(__file__).resolve().parents[1]
SCENARIO_DIR = "programs/scenarios"
SETTINGS_FILE = "build/launcher.json"
NO_SCENARIO = "(none)"
LOAD_ERRORS = (OSError, ValueError, TypeError, IndexError, YAMLError)
NO_GCC = (
    "error: GCC not found. Fill in the path to riscv-none-elf-gcc.exe, "
    "or add its folder to PATH (README §3).\n"
)


def find_scenarios(root: Path) -> list[str]:
    """Names of the scenario folders that have a main.c."""
    folder = root / SCENARIO_DIR
    if not folder.is_dir():
        return []
    return sorted(path.parent.name for path in folder.glob("*/main.c"))


def load_settings(root: Path) -> dict:
    """The remembered choices, or an empty dict the first time (or if the file is broken)."""
    try:
        settings = json.loads((root / SETTINGS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return settings if isinstance(settings, dict) else {}


def save_settings(root: Path, settings: dict) -> None:
    """Remember the choices for next time."""
    path = root / SETTINGS_FILE
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def build_program(program: Path, gcc_setting: str, root: Path) -> CompileResult:
    """An ELF for the chosen file: compile a .c, use an .elf as it is."""
    if program.suffix == ".elf":
        if not program.is_file():
            return CompileResult(False, None, f"error: ELF not found: {program}\n")
        return CompileResult(True, program, f"Using ELF {program} (no compile)\n")
    if program.suffix != ".c":
        return CompileResult(False, None, "error: choose a .c or .elf file\n")
    if not program.is_file():
        return CompileResult(False, None, f"error: C file not found: {program}\n")
    gcc = find_gcc(gcc_setting)
    if gcc is None:
        return CompileResult(False, None, NO_GCC)
    return compile_c(program, gcc, root)


class Launcher:
    """The launcher window: program row, GCC row, config form, messages, buttons."""

    def __init__(self, window: tk.Tk | tk.Toplevel, root: Path = ROOT):
        self.window = window
        self.root = root
        settings = load_settings(root)
        self.scenario = tk.StringVar(window, NO_SCENARIO)
        self.program = tk.StringVar(window, settings.get("program", ""))
        self.gcc = tk.StringVar(window, settings.get("gcc", ""))
        window.title("rvcoh launcher")
        self.form = ConfigForm(window)
        self._build_rows()
        self._show_remembered_config(settings.get("config", {}))

    def _build_rows(self) -> None:
        """Lay out the window from top to bottom."""
        top = ttk.Frame(self.window, padding=8)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(1, weight=1)
        ttk.Label(top, text="Scenario").grid(row=0, column=0, sticky="w")
        names = [NO_SCENARIO, *find_scenarios(self.root)]
        choose = ttk.Combobox(top, textvariable=self.scenario, values=names, state="readonly")
        choose.grid(row=0, column=1, sticky="w")
        choose.bind("<<ComboboxSelected>>", lambda _: self.pick_scenario())
        self._path_row(top, 1, "Program (.c / .elf)", self.program, self.browse_program)
        self._path_row(top, 2, "GCC (empty: use PATH)", self.gcc, self.browse_gcc)
        self.form.frame.grid(row=1, column=0, sticky="ew", padx=8)
        files = ttk.Frame(self.window, padding=(8, 4))
        files.grid(row=2, column=0, sticky="w")
        ttk.Button(files, text="Load YAML...", command=self.load_yaml).pack(side="left")
        ttk.Button(files, text="Save YAML...", command=self.save_yaml).pack(side="left", padx=4)
        ttk.Button(files, text="Defaults", command=lambda: self.form.show(Config())).pack(
            side="left"
        )
        self.log = tk.Text(self.window, height=12, width=100, wrap="word", state="disabled")
        self.log.grid(row=3, column=0, sticky="nsew", padx=8)
        self.log.tag_configure("error", foreground="#c00000")
        self.log.tag_configure("warning", foreground="#b06000")
        self.window.rowconfigure(3, weight=1)
        self.window.columnconfigure(0, weight=1)
        buttons = ttk.Frame(self.window, padding=8)
        buttons.grid(row=4, column=0, sticky="e")
        ttk.Button(buttons, text="Compile", command=self.compile).pack(side="left", padx=4)
        ttk.Button(buttons, text="Compile and run", command=self.run).pack(side="left")

    def _path_row(self, parent, row: int, label: str, variable: tk.StringVar, browse) -> None:
        """A label, a path entry and a Browse button."""
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, sticky="ew", padx=4)
        ttk.Button(parent, text="Browse...", command=browse).grid(row=row, column=2)

    def _show_remembered_config(self, values: object) -> None:
        """Fill the form with the values used last time, if they are still valid."""
        try:
            self.form.show(Config.from_mapping(values))
        except (ValueError, TypeError, AttributeError):
            self.form.show(Config())

    def write_log(self, text: str) -> None:
        """Replace the message box; error and warning lines are coloured, not the command."""
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        for line in text.splitlines(keepends=True):
            tag = ""
            if not line.startswith("$ "):  # the gcc command line may contain any path
                tag = "error" if "error:" in line else "warning" if "warning:" in line else ""
            self.log.insert("end", line, tag)
        self.log.configure(state="disabled")

    def pick_scenario(self) -> None:
        """Use the scenario's main.c and its config.yaml."""
        name = self.scenario.get()
        if name == NO_SCENARIO:
            return
        folder = self.root / SCENARIO_DIR / name
        self.program.set(str(folder / "main.c"))
        config = folder / "config.yaml"
        if config.is_file():
            self.read_config(config)
        else:
            self.form.show(Config())
            self.write_log(f"{name} has no config.yaml; using the defaults\n")

    def browse_program(self) -> None:
        """Ask for a C file or an ELF."""
        path = filedialog.askopenfilename(
            parent=self.window,
            initialdir=self.root / SCENARIO_DIR,
            filetypes=[("C or ELF", "*.c *.elf"), ("All files", "*.*")],
        )
        if path:
            self.program.set(path)
            self.scenario.set(NO_SCENARIO)

    def browse_gcc(self) -> None:
        """Ask for the gcc executable."""
        path = filedialog.askopenfilename(
            parent=self.window, filetypes=[("Programs", "*.exe"), ("All files", "*.*")]
        )
        if path:
            self.gcc.set(path)

    def read_config(self, path: Path) -> None:
        """Show a YAML file in the form; missing fields get the defaults (CFG-2)."""
        try:
            self.form.show(load_config(path))
        except LOAD_ERRORS as error:
            self.write_log(f"error: cannot load {path}: {error}\n")
            return
        self.write_log(f"Loaded config {path}\n")

    def load_yaml(self) -> None:
        """Ask for a YAML file and show it in the form."""
        path = filedialog.askopenfilename(
            parent=self.window, filetypes=[("YAML", "*.yaml *.yml"), ("All files", "*.*")]
        )
        if path:
            self.read_config(Path(path))

    def save_yaml(self) -> None:
        """Check the form, then write every field to a YAML file."""
        try:
            config = self.form.read()
        except (ValueError, TypeError) as error:
            self.write_log(f"error: config: {error}\n")
            return
        path = filedialog.asksaveasfilename(
            parent=self.window, defaultextension=".yaml", filetypes=[("YAML", "*.yaml")]
        )
        if path:
            try:
                save_yaml(config, Path(path))
            except OSError as error:
                self.write_log(f"error: cannot save {path}: {error}\n")
                return
            self.write_log(f"Saved config {path}\n")

    def compile(self) -> CompileResult:
        """Build the ELF and show what GCC said."""
        result = build_program(Path(self.program.get().strip()), self.gcc.get().strip(), self.root)
        self.write_log(result.log)
        return result

    def run(self) -> None:
        """Compile, check the config, load the ELF, then run the demo window."""
        try:
            config = self.form.read()
        except (ValueError, TypeError) as error:
            self.write_log(f"error: config: {error}\n")
            return
        result = self.compile()
        log = result.log
        try:
            self._remember(config)
        except OSError as error:
            log += f"warning: cannot save launcher settings: {error}\n"
            self.write_log(log)
        if not result.ok:
            return
        try:
            app = App(config, ELFLoader.from_file(result.elf.resolve()).parse(), self.root)
        except LOAD_ERRORS as error:
            self.write_log(log + f"error: cannot start the simulation: {error}\n")
            return
        self.window.withdraw()
        try:
            run_window(app, f"rvcoh - {result.elf.name}")
        finally:
            self.window.deiconify()

    def _remember(self, config: Config) -> None:
        """Save the GCC path, program and config values for the next start."""
        settings = {"gcc": self.gcc.get(), "program": self.program.get()}
        settings["config"] = config_to_mapping(config)
        save_settings(self.root, settings)


def main() -> None:
    """Open the launcher and wait until it is closed."""
    window = tk.Tk()
    Launcher(window)
    window.mainloop()
