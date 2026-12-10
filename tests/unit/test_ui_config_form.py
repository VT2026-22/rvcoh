"""Check that the launcher's config form and YAML files keep every config value."""

from pathlib import Path

import pytest

from rvcoh.config import Config, load_config, parse_size
from ui.config_form import (
    FIELDS,
    SIZE,
    ConfigForm,
    config_to_mapping,
    label_size,
    save_yaml,
    size_label,
    size_text,
)

ROOT = Path(__file__).resolve().parents[2]
CONFIGS = [
    {},
    {"system": {"num_cores": 2, "protocol": "MESI", "seed": 7, "max_cycles": 5000}},
    {"system": {"check_invariants": False}, "bus": {"latency_jitter": 3, "c2c_latency": 9}},
    {"imem": {"size": "4KiB"}, "dmem": {"size": "1MiB", "stack_size": "2^6", "latency": 1}},
    {"l1d": {"size": "2^6", "line_size": "2^2", "assoc": 16}, "dmem": {"stack_size": "2^6"}},
    {"l1d": {"size": "64KiB", "line_size": "2^8", "assoc": 1}, "dmem": {"stack_size": "1KiB"}},
]


@pytest.mark.parametrize(
    ("size", "text", "label"),
    [
        (4, "2^2", "4 B"),
        (64, "2^6", "64 B"),
        (1024, "1KiB", "1 KiB"),
        (3 * 1024, "3KiB", "3 KiB"),
        (1024 * 1024, "1MiB", "1 MiB"),
    ],
)
def test_size_texts(size, text, label):
    assert size_text(size) == text and parse_size(text) == size
    assert size_label(size) == label and label_size(label) == size


def test_size_that_yaml_cannot_write_is_rejected():
    with pytest.raises(ValueError):
        size_text(48)


def test_every_size_choice_survives_yaml_and_the_form():
    for _, _, kind, choices in FIELDS:
        if kind == SIZE:
            for size in choices:
                assert parse_size(size_text(size)) == size
                assert label_size(size_label(size)) == size


@pytest.mark.parametrize("values", CONFIGS)
def test_mapping_round_trip(values):
    config = Config.from_mapping(values)
    assert Config.from_mapping(config_to_mapping(config)) == config


@pytest.mark.parametrize("values", CONFIGS)
def test_saved_yaml_loads_back(values, tmp_path):
    config = Config.from_mapping(values)
    save_yaml(config, tmp_path / "saved.yaml")
    assert load_config(tmp_path / "saved.yaml") == config


@pytest.mark.parametrize("values", CONFIGS)
def test_form_shows_and_reads_back_the_same_config(window, values):
    form = ConfigForm(window)
    config = Config.from_mapping(values)
    form.show(config)
    assert form.read() == config


def test_form_starts_with_defaults_and_empty_limit(window):
    form = ConfigForm(window)
    assert form.read() == Config()
    assert form.variables["system.max_cycles"].get() == ""


def test_form_reports_text_in_a_number_field(window):
    form = ConfigForm(window)
    form.variables["system.seed"].set("abc")
    with pytest.raises(ValueError, match="system.seed must be a whole number"):
        form.read()


def test_form_uses_config_validation(window):
    form = ConfigForm(window)
    form.variables["l1d.size"].set("64 B")
    form.variables["l1d.line_size"].set("64 B")
    with pytest.raises(ValueError, match="l1d.size must hold at least one set"):
        form.read()


def test_scenario_config_fits_the_form(window):
    form = ConfigForm(window)
    config = load_config(ROOT / "programs/scenarios/two_harts/config.yaml")
    form.show(config)
    assert form.read() == config
