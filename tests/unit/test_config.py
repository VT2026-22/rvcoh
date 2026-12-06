"""Check the bus config fields: seeded latency jitter and transfer latencies."""

import dataclasses

import pytest

from rvcoh.config import Config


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
