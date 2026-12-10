"""The launcher's config form: one widget per field of docs/config.md §1.

The form never checks values itself. It turns the widgets into the same
mapping a YAML file would hold and lets rvcoh.config validate it, so the form,
YAML files and headless runs all follow one set of rules and error messages.

Sizes are shown as "16 B" / "1 KiB" for people and written to YAML in the
CFG-1 form ("2^4", "1KiB"), because the loader only accepts that form.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

import yaml

from rvcoh.config import Config
from ui.layout import MAX_UI_HARTS

KIB = 1024
MIB = 1024 * 1024

# Kinds of field: how the widget looks and how its text becomes a YAML value.
COUNT = "count"  # pick a whole number from a list
SIZE = "size"  # pick a size in bytes from a list
NAME = "name"  # pick a word from a list
FLAG = "flag"  # check box
NUMBER = "number"  # type a whole number
LIMIT = "limit"  # type a whole number, or leave empty for "no limit"


def powers_of_two(low: int, high: int) -> list[int]:
    """low, 2*low, ... up to high (both powers of two)."""
    values = [low]
    while values[-1] < high:
        values.append(values[-1] * 2)
    return values


# (section, key, kind, choices) in the order of docs/config.md §1.
FIELDS = [
    ("system", "num_cores", COUNT, list(range(1, MAX_UI_HARTS + 1))),
    ("system", "protocol", NAME, ["MSI", "MESI", "MOESI"]),
    ("system", "check_invariants", FLAG, None),
    ("system", "seed", NUMBER, None),
    ("system", "max_cycles", LIMIT, None),
    ("imem", "size", SIZE, powers_of_two(4 * KIB, 256 * KIB)),
    ("dmem", "size", SIZE, powers_of_two(4 * KIB, MIB)),
    ("dmem", "latency", NUMBER, None),
    ("dmem", "stack_size", SIZE, powers_of_two(64, 16 * KIB)),
    ("l1d", "size", SIZE, powers_of_two(64, 64 * KIB)),
    ("l1d", "line_size", SIZE, powers_of_two(4, 256)),
    ("l1d", "assoc", COUNT, powers_of_two(1, 16)),
    ("bus", "c2c_latency", NUMBER, None),
    ("bus", "upgrade_latency", NUMBER, None),
    ("bus", "latency_jitter", NUMBER, None),
]
SECTIONS = ["system", "imem", "dmem", "l1d", "bus"]


def size_label(size: int) -> str:
    """How the form shows a size: 16 B, 1 KiB, 2 MiB."""
    if size % MIB == 0:
        return f"{size // MIB} MiB"
    if size % KIB == 0:
        return f"{size // KIB} KiB"
    return f"{size} B"


def label_size(label: str) -> int:
    """The number of bytes in a size_label() text."""
    number, unit = label.split()
    scale = {"B": 1, "KiB": KIB, "MiB": MIB}[unit]
    return int(number) * scale


def size_text(size: int) -> str:
    """A size the way YAML must write it (CFG-1): 1KiB, 2MiB, or 2^x below 1 KiB."""
    if size % MIB == 0:
        return f"{size // MIB}MiB"
    if size % KIB == 0:
        return f"{size // KIB}KiB"
    if size > 0 and size & (size - 1) == 0:
        return f"2^{size.bit_length() - 1}"
    raise ValueError(f"{size} bytes cannot be written in a config file")


def config_to_mapping(config: Config) -> dict:
    """Every field of the config as a YAML-ready mapping (all fields, not only changes)."""
    mapping = {section: {} for section in SECTIONS}
    for section, key, kind, _ in FIELDS:
        value = getattr(getattr(config, section), key)
        mapping[section][key] = size_text(value) if kind == SIZE else value
    return mapping


def save_yaml(config: Config, path: Path) -> None:
    """Write the whole config so the file alone reproduces the run."""
    text = yaml.safe_dump(config_to_mapping(config), sort_keys=False)
    path.write_text(text, encoding="utf-8")


def whole_number(name: str, text: str) -> int:
    """The int typed into a field, or a clear error naming the field."""
    try:
        return int(text.strip())
    except ValueError:
        raise ValueError(f"{name} must be a whole number, not {text!r}") from None


class ConfigForm:
    """A frame of labelled widgets, one per config field, grouped by section."""

    def __init__(self, parent: tk.Misc):
        self.frame = ttk.Frame(parent)
        self.variables: dict[str, tk.Variable] = {}
        boxes = {}
        for column, section in enumerate(SECTIONS):
            boxes[section] = ttk.LabelFrame(self.frame, text=section, padding=6)
            boxes[section].grid(row=0, column=column, sticky="nsew", padx=3)
        rows = {section: 0 for section in SECTIONS}
        for section, key, kind, choices in FIELDS:
            box = boxes[section]
            ttk.Label(box, text=key).grid(row=rows[section], column=0, sticky="w")
            widget = self._make_widget(box, f"{section}.{key}", kind, choices)
            widget.grid(row=rows[section], column=1, sticky="ew", padx=(4, 0), pady=1)
            rows[section] += 1
        self.show(Config())

    def _make_widget(self, box: ttk.LabelFrame, name: str, kind: str, choices) -> tk.Widget:
        """The widget for one field; its value lives in self.variables[name]."""
        if kind == FLAG:
            self.variables[name] = tk.BooleanVar(box)
            return ttk.Checkbutton(box, variable=self.variables[name])
        self.variables[name] = tk.StringVar(box)
        if kind in (NUMBER, LIMIT):
            return ttk.Entry(box, textvariable=self.variables[name], width=10)
        texts = [size_label(value) if kind == SIZE else str(value) for value in choices]
        return ttk.Combobox(
            box, textvariable=self.variables[name], values=texts, width=8, state="readonly"
        )

    def show(self, config: Config) -> None:
        """Put every value of `config` into the widgets."""
        for section, key, kind, _ in FIELDS:
            value = getattr(getattr(config, section), key)
            variable = self.variables[f"{section}.{key}"]
            if kind == FLAG:
                variable.set(value)
            elif kind == SIZE:
                variable.set(size_label(value))
            elif kind == LIMIT and value is None:
                variable.set("")
            else:
                variable.set(str(value))

    def read(self) -> Config:
        """A validated Config from the widgets; raises ValueError / TypeError if invalid."""
        mapping = {section: {} for section in SECTIONS}
        for section, key, kind, _ in FIELDS:
            name = f"{section}.{key}"
            text = self.variables[name].get()
            if kind == FLAG:
                value = bool(text)
            elif kind == SIZE:
                value = size_text(label_size(text))
            elif kind == NAME:
                value = text
            elif kind == LIMIT and not text.strip():
                value = None
            else:
                value = whole_number(name, text)
            mapping[section][key] = value
        return Config.from_mapping(mapping)
