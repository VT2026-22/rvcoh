"""Check config.py: size strings, defaults, YAML merging, validation, bus fields."""

import dataclasses

import pytest

from rvcoh.config import Config, load_config, parse_size


def test_seed_and_jitter_default_to_reproducible_and_off():
    config = Config()
    assert config.system.seed == 0
    assert config.bus.latency_jitter == 0


def test_yaml_mapping_overrides_seed_and_jitter():
    config = Config.from_mapping({"system": {"seed": 42}, "bus": {"latency_jitter": 8}})
    assert config.system.seed == 42
    assert config.bus.latency_jitter == 8
    assert config.dmem.latency == Config().dmem.latency


def test_experiments_can_replace_seed():
    config = Config.from_mapping({"bus": {"latency_jitter": 4}})
    system = dataclasses.replace(config.system, seed=9)
    changed = dataclasses.replace(config, system=system)
    changed.validate()
    assert changed.system.seed == 9 and changed.bus.latency_jitter == 4


@pytest.mark.parametrize(
    ("values", "error"),
    [
        ({"system": {"seed": -1}}, ValueError),
        ({"system": {"seed": "7"}}, TypeError),
        ({"system": {"seed": True}}, TypeError),
        ({"bus": {"latency_jitter": -1}}, ValueError),
        ({"bus": {"latency_jitter": 2.5}}, TypeError),
        ({"bus": {"jitter": 3}}, ValueError),
        ({"bus": 3}, TypeError),
    ],
)
def test_bad_seed_or_jitter_is_rejected(values, error):
    with pytest.raises(error):
        Config.from_mapping(values)


def test_bus_latencies_default_to_spec_values():
    bus = Config().bus
    assert bus.c2c_latency == 5
    assert bus.upgrade_latency == 1


@pytest.mark.parametrize(("c2c", "upgrade"), [(1, 1), (5, 1), (3, 2), (40, 10)])
def test_yaml_mapping_overrides_bus_latencies(c2c, upgrade):
    config = Config.from_mapping({"bus": {"c2c_latency": c2c, "upgrade_latency": upgrade}})
    assert config.bus.c2c_latency == c2c
    assert config.bus.upgrade_latency == upgrade
    assert config.bus.latency_jitter == 0


def test_bus_section_may_set_only_one_latency():
    config = Config.from_mapping({"bus": {"upgrade_latency": 3}})
    assert config.bus.upgrade_latency == 3
    assert config.bus.c2c_latency == Config().bus.c2c_latency


@pytest.mark.parametrize(
    ("values", "error"),
    [
        ({"bus": {"c2c_latency": 0}}, ValueError),
        ({"bus": {"c2c_latency": "5"}}, TypeError),
        ({"bus": {"upgrade_latency": 0}}, ValueError),
        ({"bus": {"upgrade_latency": 1.5}}, TypeError),
        ({"bus": {"upgrade_latency": False}}, TypeError),
    ],
)
def test_bad_bus_latency_is_rejected(values, error):
    with pytest.raises(error):
        Config.from_mapping(values)


def test_c2c_latency_is_no_longer_an_l1d_field():
    with pytest.raises(ValueError, match="unknown field in l1d: c2c_latency"):
        Config.from_mapping({"l1d": {"c2c_latency": 5}})


@pytest.mark.parametrize(
    ("text", "size"),
    [("1KiB", 1024), ("16KiB", 16384), ("2MiB", 2 * 1024 * 1024), ("2^4", 16), ("2^0", 1)],
)
def test_parse_size_accepts_units_and_powers_of_two(text, size):
    assert parse_size(text) == size


@pytest.mark.parametrize("text", ["16", "16kib", "0KiB", "1.5KiB", "2^", "16 KiB", ""])
def test_parse_size_rejects_other_strings(text):
    with pytest.raises(ValueError, match="invalid size"):
        parse_size(text)


def test_parse_size_rejects_numbers():
    with pytest.raises(TypeError, match="strings"):
        parse_size(1024)


def test_empty_mapping_gives_the_documented_defaults():
    config = Config.from_mapping({})
    assert config == Config()
    assert (config.system.num_cores, config.system.protocol) == (1, "MSI")
    assert (config.imem.size, config.dmem.size, config.dmem.stack_size) == (16384, 65536, 1024)
    assert (config.l1d.size, config.l1d.line_size, config.l1d.assoc) == (1024, 16, 2)


@pytest.mark.parametrize(
    ("section", "field_name"),
    [
        ("config", "cache"),
        ("system", "cores"),
        ("imem", "latency"),
        ("dmem", "line"),
        ("l1d", "c2c_latency"),
        ("bus", "latency"),
    ],
)
def test_unknown_fields_are_rejected(section, field_name):
    values = {field_name: 1} if section == "config" else {section: {field_name: 1}}
    with pytest.raises(ValueError, match=f"unknown field in {section}: {field_name}"):
        Config.from_mapping(values)


@pytest.mark.parametrize(
    ("values", "error", "message"),
    [
        ({"system": {"num_cores": 0}}, ValueError, "between 1 and 256"),
        ({"system": {"num_cores": 257}}, ValueError, "between 1 and 256"),
        ({"system": {"num_cores": "2"}}, TypeError, "num_cores must be an integer"),
        ({"system": {"protocol": "MOSI"}}, ValueError, "MSI, MESI, or MOESI"),
        ({"system": {"check_invariants": 1}}, TypeError, "boolean"),
        ({"system": {"max_cycles": 0}}, ValueError, "max_cycles must be at least 1"),
        ({"imem": {"size": "3KiB"}}, ValueError, "imem.size must be a power of two"),
        ({"dmem": {"size": "48KiB"}}, ValueError, "dmem.size must be a power of two"),
        ({"dmem": {"latency": 0}}, ValueError, "dmem.latency must be at least 1"),
        ({"l1d": {"line_size": "2^1"}}, ValueError, "line_size must be at least 4"),
        ({"l1d": {"assoc": 3}}, ValueError, "assoc must be a power of two"),
        ({"l1d": {"size": "2^6", "line_size": "2^6"}}, ValueError, "at least one set"),
        ({"dmem": {"stack_size": "2^3"}}, ValueError, "multiple of l1d.line_size"),
        ({"bus": []}, TypeError, "bus must be a mapping"),
    ],
)
def test_bad_values_are_rejected(values, error, message):
    with pytest.raises(error, match=message):
        Config.from_mapping(values)


@pytest.mark.parametrize(
    ("size", "line_size", "assoc"),
    [("2^6", "2^4", 4), ("2^8", "2^4", 2), ("1KiB", "2^5", 1), ("8KiB", "2^6", 8)],
)
def test_valid_cache_shapes_are_accepted(size, line_size, assoc):
    l1d = {"size": size, "line_size": line_size, "assoc": assoc}
    config = Config.from_mapping({"l1d": l1d, "dmem": {"stack_size": "1KiB"}})
    assert (config.l1d.size, config.l1d.line_size) == (parse_size(size), parse_size(line_size))
    assert config.l1d.size % (config.l1d.line_size * config.l1d.assoc) == 0


def test_load_config_reads_a_yaml_file(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("system:\n  num_cores: 2\nl1d:\n  size: 2KiB\n", encoding="utf-8")
    config = load_config(path)
    assert (config.system.num_cores, config.l1d.size, config.l1d.assoc) == (2, 2048, 2)


@pytest.mark.parametrize("text", ["", "# only a comment\n"])
def test_empty_yaml_file_gives_the_defaults(tmp_path, text):
    path = tmp_path / "config.yaml"
    path.write_text(text, encoding="utf-8")
    assert load_config(path) == Config()


def test_yaml_root_must_be_a_mapping(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("- 1\n- 2\n", encoding="utf-8")
    with pytest.raises(TypeError, match="root must be a mapping"):
        load_config(path)
